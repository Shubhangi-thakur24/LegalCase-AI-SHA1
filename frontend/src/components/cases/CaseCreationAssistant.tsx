import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { ArrowLeft, ExternalLink, LoaderCircle, Search, Send } from "lucide-react";
import { casesApi, type AICaseDraft } from "@/api/cases";
import { legalSourcesApi, type LegalSourceResult, type LegalSourceSearchResponse } from "@/api/legalSources";
import { describeError, documentUploadAvailable, type UserFacingError } from "@/api/client";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { ErrorState, InlineNotice } from "@/components/ui/States";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";
import { isSafeHttpUrl, nextUnaskedMissingField, normalizeMissingField, buildCaseDraftSource, getCaseDraftSuggestions, type ConversationTurn, type DraftFormField } from "@/utils/caseConversation";

type Message = ConversationTurn & { id: number; kind: "guide" | "draft" };

const FIELD_LABELS: Record<DraftFormField, string> = {
  title: "Case title",
  description: "Description",
  caseType: "Case type",
  court: "Court or forum",
  caseNumber: "Case number",
  partiesText: "Parties",
  facts: "Facts",
  legalIssues: "Legal issues",
  filingDate: "Filing date",
  incidentDate: "Incident date",
};

function LegalSourceResultCard({ result }: { result: LegalSourceResult }) {
  const href = isSafeHttpUrl(result.sourceUrl);
  return (
    <article className="border border-line bg-paper p-4">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
        <span>{result.providerClass.replace(/_/g, " ")}</span>
        <span aria-hidden>·</span>
        <span>{result.sourceType.replace(/_/g, " ")}</span>
        <span aria-hidden>·</span>
        <span>{(result.legalStatus ?? "").replace(/_/g, " ")}</span>
      </div>
      <h3 className="mt-2 font-serif text-[15px] leading-snug text-ink">{result.title}</h3>
      {(result.courtOrAuthority || result.upstreamAuthority || result.documentDate) && (
        <p className="mt-2 text-[11.5px] leading-relaxed text-muted">
          {[result.courtOrAuthority, result.upstreamAuthority, result.documentDate].filter(Boolean).join(" · ")}
        </p>
      )}
      {result.excerpt && <p className="mt-2 whitespace-pre-wrap text-[12px] leading-relaxed text-ink/85">{result.excerpt}</p>}
      <p className="mt-2 text-[10.5px] leading-relaxed text-muted">{result.attribution}</p>
      {result.legalStatusNote && <p className="mt-1 text-[10.5px] leading-relaxed text-muted">{result.legalStatusNote}</p>}
      {href && (
        <a href={href} target="_blank" rel="noopener noreferrer" className="link-brass mt-3 inline-flex min-h-10 items-center gap-1.5">
          Open source <ExternalLink className="h-3.5 w-3.5" aria-hidden />
          <span className="sr-only">(opens in a new tab)</span>
        </a>
      )}
      {!href && <p className="mt-2 text-[10.5px] text-muted">No safe source URL was returned.</p>}
    </article>
  );
}

export function CaseCreationAssistant({
  onBack,
  onReviewDraft,
}: {
  onBack: () => void;
  onReviewDraft: (draft: AICaseDraft) => void;
}) {
  const [messages, setMessages] = useState<Message[]>([{
    id: 0,
    role: "assistant",
    kind: "guide",
    content: "Tell me what happened in your own words. I can send the conversation to the existing case-draft service to suggest supported case fields. This service does not answer legal questions or provide field-level citations. No case is created until you review the draft and confirm in the case form.",
  }]);
  const [composer, setComposer] = useState("");
  const [draft, setDraft] = useState<AICaseDraft | null>(null);
  const [draftLoading, setDraftLoading] = useState(false);
  const [draftError, setDraftError] = useState<UserFacingError | null>(null);
  const [draftSource, setDraftSource] = useState<Message[] | null>(null);
  const [askedFields, setAskedFields] = useState<Set<string>>(() => new Set());
  const [sourceQuery, setSourceQuery] = useState("");
  const [sourceResults, setSourceResults] = useState<LegalSourceSearchResponse | null>(null);
  const [sourceLoading, setSourceLoading] = useState(false);
  const [sourceError, setSourceError] = useState<UserFacingError | null>(null);
  const endRef = useRef<HTMLLIElement>(null);
  const messageId = useRef(1);

  const userMessages = useMemo(() => messages.filter((message) => message.role === "user"), [messages]);
  const draftSuggestions = useMemo(() => draft ? getCaseDraftSuggestions(draft) : {}, [draft]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "nearest" });
  }, [messages.length, draftLoading]);

  const extractDraft = async (conversation: Message[]) => {
    const source = buildCaseDraftSource(conversation);
    if (source.length < 20 || source.length > 20_000 || draftLoading || !documentUploadAvailable) return;
    setDraftLoading(true);
    setDraftError(null);
    setDraftSource(conversation);
    try {
      const result = await casesApi.generateDraft(source, "auto");
      setDraft(result);
      const assistantId = messageId.current++;
      const followUp = nextUnaskedMissingField(result.missingFields, askedFields);
      if (followUp) {
        setAskedFields((current) => new Set(current).add(normalizeMissingField(followUp)));
      }
      const reply = followUp
        ? `The case-draft service marked “${followUp}” as missing. If you know it, add it in your next message; otherwise, you can skip it. The draft suggestions below are not verified facts.`
        : result.missingFields.length > 0
          ? "The service still reports missing information. Review its list below and add anything you know, or continue to review the draft."
          : "The service did not report additional missing fields. Review every suggestion below; no case has been created.";
      setMessages((current) => [...current, {
        id: assistantId,
        role: "assistant",
        kind: "draft",
        content: reply,
      }]);
    } catch (error) {
      setDraftError(describeError(error, "AI case-draft extraction"));
    } finally {
      setDraftLoading(false);
    }
  };

  const sendMessage = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const content = composer.trim();
    if (!content || draftLoading) return;
    const nextMessage: Message = {
      id: messageId.current++,
      role: "user",
      kind: "guide",
      content,
    };
    const nextMessages = [...messages, nextMessage];
    const source = buildCaseDraftSource(nextMessages);
    if (source.length > 20_000) {
      setDraftError({
        kind: "validation",
        title: "Conversation is too long for case drafting",
        detail: "The existing drafting service accepts up to 20,000 characters. Shorten earlier messages before continuing.",
        retryable: false,
        fieldErrors: {},
      });
      return;
    }
    setComposer("");
    setMessages(nextMessages);
    setDraft(null);
    setDraftSource(null);
    setDraftError(null);
    setSourceQuery(content.slice(0, 500));
    if (!documentUploadAvailable) return;
    if (source.length < 20) return;
    await extractDraft(nextMessages);
  };

  const retryDraft = () => {
    if (draftSource) void extractDraft(draftSource);
  };

  const searchSources = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const query = sourceQuery.trim();
    if (!query || query.length > 500 || sourceLoading) return;
    setSourceLoading(true);
    setSourceError(null);
    setSourceResults(null);
    try {
      setSourceResults(await legalSourcesApi.search(query));
    } catch (error) {
      setSourceError(describeError(error, "available legal sources"));
    } finally {
      setSourceLoading(false);
    }
  };

  const sourceSearchRetry = () => {
    const query = sourceQuery.trim();
    if (!query || sourceLoading) return;
    setSourceLoading(true);
    setSourceError(null);
    void legalSourcesApi.search(query).then(setSourceResults).catch((error: unknown) => {
      setSourceError(describeError(error, "available legal sources"));
    }).finally(() => setSourceLoading(false));
  };

  const sourceStatus = sourceResults
    ? `${sourceResults.sourcesSearched.length} sources searched · ${Object.keys(sourceResults.sourcesSkipped).length} unavailable or skipped`
    : null;

  return (
    <ContentContainer>
      <button type="button" onClick={onBack} className="mb-4 inline-flex min-h-10 items-center gap-1.5 text-[12.5px] font-semibold text-muted transition-colors hover:text-ink">
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden />Back to creation methods
      </button>
      <PageHeader
        eyebrow="AI-assisted case intake"
        title="Build a draft from your account."
        description="Share the matter in English, हिन्दी or a mix. Suggestions remain separate from verified evidence; you review and confirm before saving."
      />
      {!documentUploadAvailable && (
        <InlineNotice tone="warning" className="mt-5">
          AI drafting and registered-source search require the connected case service. Manual local case creation is not available through this AI workflow.
        </InlineNotice>
      )}
      <InlineNotice tone="warning" className="mt-5">
        This pre-case workflow has access to the structured draft service and registered legal-source search only. Case-document RAG requires an existing case with processed documents; the current Knowledge Graph API exposes health only, not query/traversal; no pre-case conversational legal-answer service is available.
      </InlineNotice>

      <div className="mt-7 grid min-w-0 gap-8 lg:grid-cols-12 lg:gap-10">
        <section className="min-w-0 lg:col-span-7" aria-labelledby="conversation-title">
          <div className="flex items-center justify-between gap-3 border-b border-line pb-3">
            <div>
              <p className="eyebrow">Conversation</p>
              <h2 id="conversation-title" className="mt-1 font-serif text-[1.2rem] text-ink">Case details</h2>
            </div>
            <span className="text-[11px] text-muted">{userMessages.length} {userMessages.length === 1 ? "message" : "messages"}</span>
          </div>
          <ul className="mt-5 max-h-[52vh] min-h-40 space-y-4 overflow-y-auto pr-1" aria-label="Case intake conversation" aria-live="polite">
            {messages.map((message) => (
              <li key={message.id} className={message.role === "user" ? "flex justify-end" : "flex justify-start"}>
                <article className={message.role === "user"
                  ? "max-w-[92%] border border-line bg-paper px-4 py-3 sm:max-w-[82%]"
                  : "max-w-[96%] border border-indigo-ai/25 bg-paper px-4 py-3 sm:max-w-[90%]"}>
                  <p className="text-[9.5px] font-bold uppercase tracking-[0.14em] text-muted">
                    {message.role === "user" ? "You · your account" : message.kind === "draft" ? "Draft service result" : "Intake guide"}
                  </p>
                  <div className="mt-1.5 break-words text-[13px] leading-relaxed text-ink">{message.role === "assistant" ? <SafeMarkdown markdown={message.content} citations={[]} /> : message.content}</div>
                </article>
              </li>
            ))}
            {messages.length === 1 && !draftLoading && (
              <li className="pt-2">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">Try a starting prompt</p>
                <div className="flex flex-wrap gap-2">
                  {[
                    "Help me describe a civil dispute",
                    "Organize a property dispute",
                    "Summarize the events in my matter",
                    "Help me list the key dates",
                  ].map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      onClick={() => setComposer(chip)}
                      className="rounded-full border border-line bg-paper px-3 py-1.5 text-[12px] text-ink transition-colors hover:border-indigo-ai/40 hover:bg-indigo-soft/40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-ai"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              </li>
            )}
            {draftLoading && (
              <li role="status" className="flex items-center gap-2 text-[12px] text-muted">
                <LoaderCircle className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden />
                Extracting supported case fields…
              </li>
            )}
            <li aria-hidden ref={endRef} />
          </ul>

          {draftError && <ErrorState error={draftError} compact className="mt-4" onRetry={draftError.retryable ? retryDraft : undefined} />}
          {documentUploadAvailable && buildCaseDraftSource(messages).length < 20 && (
            <p className="mt-3 text-[11px] text-muted">The case-draft service accepts a conversation after it contains at least 20 characters.</p>
          )}
          {!documentUploadAvailable && (
            <p className="mt-3 text-[11px] text-muted">This workspace cannot submit messages while the case service is disconnected.</p>
          )}

          <form onSubmit={sendMessage} className="mt-5 border border-line bg-paper">
            <label htmlFor="case-assistant-composer" className="sr-only">Describe a case detail</label>
            <textarea
              id="case-assistant-composer"
              value={composer}
              onChange={(event) => setComposer(event.target.value)}
              maxLength={20_000}
              rows={3}
              disabled={draftLoading || !documentUploadAvailable}
              placeholder="Describe the matter or add information requested above…"
              className="w-full resize-y bg-transparent px-4 py-3 text-[14px] leading-relaxed text-ink outline-none placeholder:font-serif placeholder:italic placeholder:text-muted/70 disabled:cursor-not-allowed"
            />
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft px-3 py-2.5 sm:px-4">
              <p className="text-[10.5px] text-muted">Your messages are sent to the configured AI case-draft service when long enough. No stop control is shown because cancellation is not supported.</p>
              <Button type="submit" size="sm" disabled={!composer.trim() || draftLoading || !documentUploadAvailable} loading={draftLoading} leadingIcon={<Send className="h-3.5 w-3.5" aria-hidden />}>
                Send
              </Button>
            </div>
          </form>
        </section>

        <aside className="min-w-0 space-y-8 lg:col-span-5" aria-label="Case draft and legal sources">
          <section aria-labelledby="draft-panel-title">
            <SectionTitle
              title={<span id="draft-panel-title">Reviewable case draft</span>}
              description="Only fields returned by the drafting service appear here. Suggestions are not verified facts."
            />
            {!draft ? (
              <p className="mt-3 border-l-2 border-line py-1 pl-3 text-[12px] leading-relaxed text-muted">
                Send a description to request supported draft fields. Starting a conversation does not create a case.
              </p>
            ) : (
              <div className="mt-4 space-y-4">
                {Object.entries(draftSuggestions).length === 0 ? (
                  <p className="text-[12px] text-muted">The service returned no supported field suggestions. Add details or continue with a blank draft.</p>
                ) : (
                  <dl className="divide-y divide-line border-y border-line">
                    {(Object.entries(draftSuggestions) as Array<[DraftFormField, string]>).map(([field, value]) => (
                      <div key={field} className="py-3">
                        <dt className="text-[9.5px] font-bold uppercase tracking-[0.12em] text-muted">{FIELD_LABELS[field]} · AI suggestion</dt>
                        <dd className="mt-1 whitespace-pre-wrap break-words text-[12.5px] leading-relaxed text-ink">{value}</dd>
                      </div>
                    ))}
                  </dl>
                )}
                {draft.missingFields.length > 0 && (
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Not identified by the service</p>
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-[11.5px] text-muted">
                      {draft.missingFields.map((field, index) => <li key={`${field}-${index}`}>{field}</li>)}
                    </ul>
                  </div>
                )}
                {draft.warnings.length > 0 && (
                  <div role="note" className="space-y-1 text-[11.5px] leading-relaxed text-warning">
                    {draft.warnings.map((warning, index) => <p key={`${warning}-${index}`}>Review warning: {warning}</p>)}
                  </div>
                )}
                <p className="text-[10.5px] leading-relaxed text-muted">Source: your conversation. The draft API returns no field-level source citations.</p>
                <Button type="button" size="sm" onClick={() => onReviewDraft(draft)}>
                  Review &amp; edit draft
                </Button>
              </div>
            )}
          </section>

          <section aria-labelledby="legal-source-search-title" className="border-t border-line pt-6">
            <SectionTitle
              title={<span id="legal-source-search-title">Search registered legal sources</span>}
              description="Search is a separate, user-requested action. Results retain the source and access metadata returned by configured adapters."
            />
            <form onSubmit={searchSources} className="mt-3 space-y-3">
              <label htmlFor="case-source-query" className="sr-only">Search query for available legal sources</label>
              <input
                id="case-source-query"
                value={sourceQuery}
                onChange={(event) => {
                  setSourceQuery(event.target.value);
                  setSourceResults(null);
                  setSourceError(null);
                }}
                maxLength={500}
                disabled={!documentUploadAvailable || sourceLoading}
                placeholder="Search a topic, case name or provision…"
                className="field-input w-full text-[13px]"
              />
              <Button type="submit" variant="secondary" size="sm" disabled={!sourceQuery.trim() || !documentUploadAvailable || sourceLoading} loading={sourceLoading} leadingIcon={<Search className="h-3.5 w-3.5" aria-hidden />}>
                Search available sources
              </Button>
            </form>
            <p className="mt-2 text-[10.5px] leading-relaxed text-muted">
              Registered sources may include official portals or permitted partners. This is not a general web search; CAPTCHA-protected sources are not bypassed.
            </p>
            {sourceError && <ErrorState error={sourceError} compact className="mt-4" onRetry={sourceError.retryable ? sourceSearchRetry : undefined} />}
            {sourceResults && (
              <div className="mt-4 space-y-3" aria-live="polite">
                <p className="break-words text-[11px] text-muted">Results for: {sourceResults.query}</p>
                <p className="text-[10.5px] text-muted">{sourceStatus}{sourceResults.retrievedAt ? ` · retrieved ${sourceResults.retrievedAt}` : ""}</p>
                {sourceResults.sourcesSkipped && Object.entries(sourceResults.sourcesSkipped).map(([source, reason]) => (
                  <p key={source} className="break-words text-[10.5px] text-warning">{source}: {reason}</p>
                ))}
                {sourceResults.warnings.map((warning, index) => <p key={`warning-${index}`} className="text-[10.5px] text-warning">{warning}</p>)}
                {sourceResults.results.length === 0
                  ? <p className="text-[12px] text-muted">No results were returned by the available sources.</p>
                  : sourceResults.results.map((result) => <LegalSourceResultCard key={`${result.sourceId}:${result.sourceDocumentId}`} result={result} />)}
              </div>
            )}
          </section>
        </aside>
      </div>
    </ContentContainer>
  );
}
