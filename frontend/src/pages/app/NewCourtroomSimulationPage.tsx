import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, Check, FileUp, Gavel, Search } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { courtroomApi } from "@/api/courtroom";
import type { CaseSummary } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { describeError, type UserFacingError } from "@/api/client";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { EmptyState, ErrorState, InlineNotice, LoadingState, ResourceBoundary } from "@/components/ui/States";
import { formatDate } from "@/utils/format";

const STEPS = ["Select case", "Choose role", "Review"] as const;
type WizardStep = 0 | 1 | 2;
type Position = "petitioner" | "respondent";

function CaseChoice({ item, selected, onSelect }: { item: CaseSummary; selected: boolean; onSelect: () => void }) {
  const metadata = [item.caseNumber, item.caseType, item.courtName ?? item.court, item.updatedAt ? `Updated ${formatDate(item.updatedAt)}` : undefined]
    .filter((value): value is string => Boolean(value));
  return (
    <label className={`block cursor-pointer rounded-[4px] border bg-paper p-4 transition-colors focus-within:ring-2 focus-within:ring-brass/50 ${selected ? "border-brass bg-ivory" : "border-line hover:border-brass/60"}`}>
      <input type="radio" name="courtroom-case" value={item.id} checked={selected} onChange={onSelect} className="sr-only" />
      <span className="flex items-start gap-3">
        <span className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full border ${selected ? "border-walnut bg-walnut text-paper" : "border-line bg-paper"}`} aria-hidden>
          {selected && <Check className="h-3 w-3" />}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-serif text-[17px] leading-snug text-ink">{item.title || "Untitled case"}</span>
          {metadata.length > 0 && <span className="mt-1 block text-[12px] leading-relaxed text-muted">{metadata.join(" · ")}</span>}
        </span>
      </span>
    </label>
  );
}

export default function NewCourtroomSimulationPage() {
  const navigate = useNavigate();
  const { activeCaseId, setActiveMatter } = useActiveMatter();
  const cases = useResource((signal) => casesApi.listAll({ signal }), [], { subject: "your cases" });
  const [step, setStep] = useState<WizardStep>(0);
  const [caseId, setCaseId] = useState(activeCaseId || "");
  const [position, setPosition] = useState<Position | "">("");
  const [search, setSearch] = useState("");
  const [createError, setCreateError] = useState<UserFacingError | null>(null);
  const [creating, setCreating] = useState(false);
  const [creationUncertain, setCreationUncertain] = useState(false);
  const [entryMode, setEntryMode] = useState<"existing" | "manual">("existing");
  const [manualTitle, setManualTitle] = useState("");
  const [manualType, setManualType] = useState("Criminal / Writ");
  const [manualCourt, setManualCourt] = useState("High Court of Judicature");
  const [manualPetitioner, setManualPetitioner] = useState("");
  const [manualRespondent, setManualRespondent] = useState("");
  const [manualSummary, setManualSummary] = useState("");
  const [manualIssues, setManualIssues] = useState("");
  const [manualProvisions, setManualProvisions] = useState("");
  const [manualLanguage, setManualLanguage] = useState<"en" | "hi" | "mixed">("en");
  const [manualFile, setManualFile] = useState<File | null>(null);
  const [courtTier, setCourtTier] = useState<"district" | "high_court" | "supreme_court" | "custom">("high_court");
  const [roundMinutes, setRoundMinutes] = useState<number>(3);
  const [micCheck, setMicCheck] = useState<"idle" | "granted" | "denied">("idle");
  const [camCheck, setCamCheck] = useState<"idle" | "granted" | "denied">("idle");
  const [agentsConfig, setAgentsConfig] = useState({
    judge: true,
    petitioner: true,
    respondent: true,
    witness: true,
    clerk: true,
  });

  const testMicrophone = async () => {
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: true });
      s.getTracks().forEach((t) => t.stop());
      setMicCheck("granted");
    } catch {
      setMicCheck("denied");
    }
  };

  const testCamera = async () => {
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: true });
      s.getTracks().forEach((t) => t.stop());
      setCamCheck("granted");
    } catch {
      setCamCheck("denied");
    }
  };
  const submissionLocked = useRef(false);

  const availableCases = cases.data ?? [];
  useEffect(() => setCaseId(activeCaseId || ""), [activeCaseId]);
  const selectedCase = availableCases.find((item) => item.id === caseId);
  const filteredCases = availableCases.filter((item) => `${item.title} ${item.caseNumber ?? ""} ${item.caseType ?? ""} ${item.courtName ?? item.court ?? ""}`.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()));

  const createManualSession = async () => {
    if (!manualTitle.trim() || !manualSummary.trim() || !position || submissionLocked.current) return;
    submissionLocked.current = true;
    setCreating(true);
    setCreateError(null);
    try {
      const createdCase = await casesApi.create({
        title: manualTitle.trim(),
        caseType: manualType.trim() || "General",
        court: manualCourt.trim() || "High Court of Judicature",
        description: manualSummary.trim(),
        facts: [manualSummary.trim(), manualProvisions.trim() ? `Applicable Provisions: ${manualProvisions.trim()}` : ""].filter(Boolean).join("\n\n"),
        legalIssues: manualIssues.trim() || undefined,
        language: manualLanguage,
        parties: [
          ...(manualPetitioner.trim() ? [{ role: "Petitioner", name: manualPetitioner.trim() }] : []),
          ...(manualRespondent.trim() ? [{ role: "Respondent", name: manualRespondent.trim() }] : []),
        ],
      });
      if (manualFile) {
        await documentsApi.upload(createdCase.id, manualFile).catch(() => {});
      }
      setActiveMatter(createdCase.id);
      const session = await courtroomApi.createSession(createdCase.id, { position });
      navigate(`/cases/${encodeURIComponent(session.caseId)}/courtroom?sessionId=${encodeURIComponent(session.id)}`);
    } catch (error) {
      setCreateError(describeError(error, "the manual courtroom case"));
      submissionLocked.current = false;
      setCreating(false);
    }
  };

  const createSession = async () => {
    if (!selectedCase || !position || submissionLocked.current || creationUncertain) return;
    setActiveMatter(selectedCase.id);
    submissionLocked.current = true;
    setCreating(true);
    setCreateError(null);
    try {
      const session = await courtroomApi.createSession(selectedCase.id, { position });
      navigate(`/cases/${encodeURIComponent(session.caseId)}/courtroom?sessionId=${encodeURIComponent(session.id)}`);
    } catch (error) {
      const failure = describeError(error, "the courtroom session");
      const uncertain = failure.kind === "timeout" || failure.kind === "network";
      setCreationUncertain(uncertain);
      setCreateError(uncertain ? {
        ...failure,
        retryable: false,
        detail: "We could not confirm whether the session was saved. Check the courtroom dashboard before starting another session.",
      } : failure);
      submissionLocked.current = false;
      setCreating(false);
    }
  };

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Courtroom simulation"
        title="New simulation"
        description="Choose a case and your side before entering the educational hearing."
        backTo={{ to: "/courtroom", label: "Courtroom dashboard" }}
      />

      <div className="mt-6 flex flex-wrap gap-2" role="tablist" aria-label="Case entry workflow">
        <button
          type="button"
          role="tab"
          aria-selected={entryMode === "existing"}
          onClick={() => { setEntryMode("existing"); setCreateError(null); }}
          className={`rounded-[4px] border px-4 py-2 text-xs font-semibold transition ${entryMode === "existing" ? "border-brass bg-navy text-ivory" : "border-line bg-paper text-ink hover:border-brass"}`}
        >
          Start from existing case
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={entryMode === "manual"}
          onClick={() => { setEntryMode("manual"); if (!position) setPosition("petitioner"); setCreateError(null); }}
          className={`rounded-[4px] border px-4 py-2 text-xs font-semibold transition ${entryMode === "manual" ? "border-brass bg-navy text-ivory" : "border-line bg-paper text-ink hover:border-brass"}`}
        >
          Create courtroom case manually
        </button>
      </div>

      {entryMode === "manual" ? (
        <section className="mt-6 rounded-[4px] border border-line bg-paper p-5 shadow-sm sm:p-6 space-y-5">
          <SectionTitle title="Manual Courtroom Case" description="Enter case details, upload supporting PDF/DOCX documents, and configure AI courtroom participants." />
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-xs font-medium text-muted">Case title *
              <input className="field-input mt-1" value={manualTitle} onChange={(e) => setManualTitle(e.target.value)} placeholder="e.g. Sharma v. State of Delhi" />
            </label>
            <label className="block text-xs font-medium text-muted">Case type
              <input className="field-input mt-1" value={manualType} onChange={(e) => setManualType(e.target.value)} placeholder="Criminal / Civil / Writ" />
            </label>
            <label className="block text-xs font-medium text-muted">Court jurisdiction
              <input className="field-input mt-1" value={manualCourt} onChange={(e) => setManualCourt(e.target.value)} placeholder="Supreme Court / High Court" />
            </label>
            <label className="block text-xs font-medium text-muted">Language preference
              <select className="field-input mt-1" value={manualLanguage} onChange={(e) => setManualLanguage(e.target.value as "en" | "hi" | "mixed")}>
                <option value="en">English</option>
                <option value="hi">Hindi (हिन्दी)</option>
                <option value="mixed">Hinglish</option>
              </select>
            </label>
            <label className="block text-xs font-medium text-muted">Petitioner / Plaintiff
              <input className="field-input mt-1" value={manualPetitioner} onChange={(e) => setManualPetitioner(e.target.value)} placeholder="Name of petitioner" />
            </label>
            <label className="block text-xs font-medium text-muted">Respondent / Defendant
              <input className="field-input mt-1" value={manualRespondent} onChange={(e) => setManualRespondent(e.target.value)} placeholder="Name of respondent" />
            </label>
          </div>
          <label className="block text-xs font-medium text-muted">Case summary &amp; facts *
            <textarea rows={4} className="field-input mt-1" value={manualSummary} onChange={(e) => setManualSummary(e.target.value)} placeholder="Summarize key facts, timeline, and dispute..." />
          </label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-xs font-medium text-muted">Main legal issues
              <input className="field-input mt-1" value={manualIssues} onChange={(e) => setManualIssues(e.target.value)} placeholder="e.g. Maintainability under Art. 226, Bail" />
            </label>
            <label className="block text-xs font-medium text-muted">Applicable legal provisions
              <input className="field-input mt-1" value={manualProvisions} onChange={(e) => setManualProvisions(e.target.value)} placeholder="e.g. BNS s.318, BNSS s.482, Art. 21" />
            </label>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="text-xs font-medium text-muted">Your role in hearing</p>
              <div className="mt-2 flex gap-2">
                {(["petitioner", "respondent"] as const).map((r) => (
                  <button key={r} type="button" onClick={() => setPosition(r)} className={`rounded border px-3 py-1.5 text-xs font-semibold capitalize ${position === r ? "border-brass bg-ivory text-walnut" : "border-line bg-paper text-muted"}`}>
                    {r}
                  </button>
                ))}
              </div>
            </div>
            <label className="block text-xs font-medium text-muted">Supporting document (PDF / DOCX)
              <span className="mt-1 flex items-center gap-2">
                <FileUp className="h-4 w-4 text-brass" aria-hidden />
                <input type="file" accept=".pdf,.docx,.txt" onChange={(e) => setManualFile(e.target.files?.[0] ?? null)} className="text-xs text-ink" />
              </span>
            </label>
          </div>
          <div>
            <p className="text-xs font-medium text-muted">AI Courtroom Participants</p>
            <div className="mt-2 flex flex-wrap gap-3 text-xs">
              {([
                ["judge", "AI Judge (Nyaya)"],
                ["petitioner", "Petitioner Counsel"],
                ["respondent", "Defence Counsel (Vakil)"],
                ["witness", "AI Witness (Sakshi)"],
                ["clerk", "AI Court Clerk"],
              ] as const).map(([key, label]) => (
                <label key={key} className="inline-flex items-center gap-1.5 rounded border border-line bg-ivory px-2.5 py-1.5">
                  <input
                    type="checkbox"
                    checked={agentsConfig[key]}
                    disabled={key === "judge"}
                    onChange={(e) => setAgentsConfig((prev) => ({ ...prev, [key]: e.target.checked }))}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 rounded border border-line bg-ivory p-3.5 text-xs">
            <label className="block font-medium text-muted">Courtroom tier
              <select className="field-input mt-1" value={courtTier} onChange={(e) => setCourtTier(e.target.value as typeof courtTier)}>
                <option value="district">District Court</option>
                <option value="high_court">High Court</option>
                <option value="supreme_court">Supreme Court</option>
                <option value="custom">Custom Educational Courtroom</option>
              </select>
            </label>
            <label className="block font-medium text-muted">Round duration
              <select className="field-input mt-1" value={roundMinutes} onChange={(e) => setRoundMinutes(Number(e.target.value))}>
                <option value={2}>2 minutes / round</option>
                <option value={3}>3 minutes / round (Default)</option>
                <option value={5}>5 minutes / round</option>
                <option value={10}>10 minutes / round</option>
                <option value={15}>15 minutes / round</option>
              </select>
            </label>
            <div className="sm:col-span-2 flex flex-wrap items-center gap-3 pt-1">
              <Button type="button" size="sm" variant="secondary" onClick={() => void testMicrophone()}>
                {micCheck === "granted" ? "Microphone Ready ✓" : micCheck === "denied" ? "Mic Denied (Text Mode OK)" : "Enable & Test Microphone"}
              </Button>
              <Button type="button" size="sm" variant="ghost" onClick={() => void testCamera()}>
                {camCheck === "granted" ? "Camera Ready ✓" : camCheck === "denied" ? "Camera Denied (Audio-Only)" : "Enable Optional Camera"}
              </Button>
            </div>
          </div>
          {createError && <ErrorState error={createError} compact />}
          <div className="flex justify-end border-t border-line pt-4">
            <Button size="sm" onClick={() => void createManualSession()} disabled={!manualTitle.trim() || !manualSummary.trim() || !position || creating} loading={creating} leadingIcon={!creating ? <Gavel className="h-3.5 w-3.5" aria-hidden /> : undefined}>
              Launch Courtroom Hearing
            </Button>
          </div>
        </section>
      ) : (
      <>
      <nav className="mt-6" aria-label="Simulation setup steps">
        <ol className="grid grid-cols-3 border-y border-line">
          {STEPS.map((label, index) => {
            const current = index === step;
            const complete = index < step;
            return <li key={label} aria-current={current ? "step" : undefined} className={`flex items-center gap-2 border-b-2 px-2 py-3 text-[11px] sm:gap-3 sm:px-4 sm:text-[12px] ${current ? "border-brass font-semibold text-ink" : complete ? "border-success/70 font-medium text-muted" : "border-transparent text-muted"}`}>
              <span className={`grid h-6 w-6 shrink-0 place-items-center rounded-full border text-[10px] ${current ? "border-brass bg-ivory text-walnut" : complete ? "border-success/60 bg-success/10 text-success" : "border-line bg-paper"}`} aria-hidden>{complete ? <Check className="h-3 w-3" /> : index + 1}</span>
              <span>{label}</span>
            </li>;
          })}
        </ol>
      </nav>

      <section className="mt-7 rounded-[4px] border border-line bg-paper p-4 shadow-[0_12px_28px_-24px_rgba(47,32,24,.5)] sm:p-6" aria-live="polite">
        {step === 0 && <>
          <SectionTitle title="Select a case" description="Only cases available to your account are listed." />
          <ResourceBoundary
            resource={cases}
            loading={<LoadingState label="Loading your cases" />}
            isEmpty={(items) => items.length === 0}
            empty={<EmptyState className="mt-5" title="No accessible cases" description="Create a case or ask its owner to share one with your account before starting a simulation." action={<ButtonLink to="/cases" size="sm" variant="secondary">Go to cases</ButtonLink>} />}
          >
            {() => <>
              <label className="relative mt-5 block max-w-lg">
                <span className="sr-only">Search cases</span>
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
                <input className="field-input min-h-11 pl-9" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search by case title, number, type, or court" />
              </label>
              {filteredCases.length ? <div className="mt-4 grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Cases available for a simulation">
                {filteredCases.map((item) => <CaseChoice key={item.id} item={item} selected={caseId === item.id} onSelect={() => {
                  setCaseId(item.id);
                  setActiveMatter(item.id);
                }} />)}
              </div> : <EmptyState className="mt-4" compact title="No matching cases" description="Try a different search, or clear the search to see your accessible cases." action={<Button size="sm" variant="secondary" onClick={() => setSearch("")}>Clear search</Button>} />}
            </>}
          </ResourceBoundary>
        </>}

        {step === 1 && <>
          <SectionTitle title="Choose your role" description="Select the side you will argue during this simulation." />
          {selectedCase && <div className="mt-4 border-l-2 border-brass/60 pl-4"><p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">Selected case</p><p className="mt-1 font-serif text-[17px] text-ink">{selectedCase.title}</p></div>}
          <div className="mt-5 grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Courtroom role">
            {([
              ["petitioner", "Petitioner", "Present and support the petitioner's position."],
              ["respondent", "Respondent", "Answer and challenge the petitioner's position."],
            ] as const).map(([value, label, detail]) => <label key={value} className={`flex cursor-pointer gap-3 rounded-[4px] border p-4 transition-colors focus-within:ring-2 focus-within:ring-brass/50 ${position === value ? "border-brass bg-ivory" : "border-line hover:border-brass/60"}`}>
              <input type="radio" name="courtroom-position" value={value} checked={position === value} onChange={() => setPosition(value)} className="sr-only" />
              <span className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full border ${position === value ? "border-walnut bg-walnut text-paper" : "border-line bg-paper"}`} aria-hidden>{position === value && <Check className="h-3 w-3" />}</span>
              <span><span className="block font-serif text-[17px] text-ink">{label}</span><span className="mt-1 block text-[12.5px] leading-relaxed text-muted">{detail}</span></span>
            </label>)}
          </div>
          <InlineNotice className="mt-5">This setup supports role selection only. Language, simulation mode, and preparation instructions are not configurable in the current courtroom contract.</InlineNotice>
        </>}

        {step === 2 && <>
          <SectionTitle title="Review your simulation" description="Check the setup before creating the persistent session." />
          <dl className="mt-5 divide-y divide-line-soft border-y border-line-soft">
            <div className="grid gap-1 py-4 sm:grid-cols-[160px_1fr] sm:gap-5"><dt className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">Case</dt><dd className="font-serif text-[17px] text-ink">{selectedCase?.title ?? "Choose a case"}{selectedCase?.caseNumber && <span className="mt-0.5 block font-sans text-[12px] text-muted">{selectedCase.caseNumber}</span>}</dd></div>
            <div className="grid gap-1 py-4 sm:grid-cols-[160px_1fr] sm:gap-5"><dt className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">Your role</dt><dd className="font-serif text-[17px] text-ink">{position === "petitioner" ? "Petitioner" : position === "respondent" ? "Respondent" : "Choose a role"}</dd></div>
            <div className="grid gap-1 py-4 sm:grid-cols-[160px_1fr] sm:gap-5"><dt className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">Initial state</dt><dd className="text-[13px] text-ink">Setup · no AI agents run during creation</dd></div>
          </dl>
          <InlineNotice tone="warning" className="mt-5">Educational simulation only. It does not represent a real court proceeding, provide legal advice, or predict a case outcome.</InlineNotice>
          {createError && <ErrorState error={createError} compact className="mt-5" extra={creationUncertain ? <ButtonLink to="/courtroom" size="sm" variant="secondary">Check courtroom dashboard</ButtonLink> : undefined} />}
        </>}

        <div className="mt-7 flex flex-col-reverse justify-between gap-3 border-t border-line pt-5 sm:flex-row sm:items-center">
          <div>
            {step > 0 ? <Button variant="secondary" size="sm" onClick={() => { setStep((current) => (current - 1) as WizardStep); setCreateError(null); }} disabled={creating} leadingIcon={<ArrowLeft className="h-3.5 w-3.5" aria-hidden />}>Back</Button> : <Link to="/courtroom" className="text-[12.5px] font-semibold text-muted underline-offset-4 hover:text-ink hover:underline">Cancel</Link>}
          </div>
          {step < 2 ? <Button size="sm" onClick={() => setStep((current) => (current + 1) as WizardStep)} disabled={step === 0 ? !selectedCase : !position} leadingIcon={<ArrowRight className="h-3.5 w-3.5" aria-hidden />}>Continue</Button> : <Button size="sm" onClick={() => void createSession()} disabled={!selectedCase || !position || creating || creationUncertain} loading={creating} leadingIcon={!creating ? <Gavel className="h-3.5 w-3.5" aria-hidden /> : undefined}>Create Simulation</Button>}
        </div>
      </section>
      </>
      )}
    </ContentContainer>
  );
}
