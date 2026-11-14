import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowLeft, LockKeyhole, Sparkles } from "lucide-react";
import { ArrowLeft, Globe, Lock, LockKeyhole, Sparkles, Users } from "lucide-react";
import { cn } from "@/utils/cn";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { describeError, documentUploadAvailable, type UserFacingError } from "@/api/client";
import type { CaseDocument } from "@/api/types";
import { CaseIntakeFiles, type CaseIntakeFile } from "@/components/cases/CaseIntakeFiles";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { FormSection, TextareaField } from "@/components/ui/Fields";
import { ErrorState, InlineNotice } from "@/components/ui/States";
import { FormField } from "@/components/auth/FormField";
import { PrivacyBadge } from "@/components/legal/Badges";
import { formatBytes } from "@/utils/format";
import { acceptCaseSuggestion, canRequestCaseDraft, canSaveCaseWithSuggestions } from "@/utils/caseDraft";
import type { AICaseDraft } from "@/api/cases";

const schema = z.object({
  title: z.string().max(255, "Keep the case title under 255 characters."),
  description: z.string().min(1, "Please describe what happened.").max(10000, "Keep the description under 10,000 characters."),
  caseNumber: z.string().max(100).optional().or(z.literal("")),
  court: z.string().max(255).optional().or(z.literal("")),
  caseType: z.string().max(50).optional().or(z.literal("")),
  petitioner: z.string().max(500).optional().or(z.literal("")),
  respondent: z.string().max(500).optional().or(z.literal("")),
  partiesText: z.string().max(10000).optional().or(z.literal("")),
  facts: z.string().max(20000).optional().or(z.literal("")),
  legalIssues: z.string().max(10000).optional().or(z.literal("")),
  filingDate: z.string().optional().or(z.literal("")),
  incidentDate: z.string().optional().or(z.literal("")),
});
type Values = z.infer<typeof schema>;

type FileResult = { name: string; status: string; detail?: string };
const AI_FIELDS = [
  ["title", "Case title"],
  ["description", "Description"],
  ["caseType", "Case type"],
  ["court", "Court or forum"],
  ["caseNumber", "Case number"],
  ["partiesText", "Parties"],
  ["facts", "Facts"],
  ["legalIssues", "Legal issues"],
  ["filingDate", "Filing date"],
  ["incidentDate", "Incident date"],
] as const;
type AIField = (typeof AI_FIELDS)[number][0];

export function CaseManualCreationForm({
  onBack,
  draftPrefill,
}: {
  onBack: () => void;
  draftPrefill?: AICaseDraft | null;
}) {
  const navigate = useNavigate();
  const createdCase = useRef<{ id: string; title: string } | null>(null);
  const intakeRequestId = useRef<string | null>(null);
  const batchId = useRef<string | null>(null);
  const [caseCreated, setCaseCreated] = useState(false);
  const [files, setFiles] = useState<CaseIntakeFile[]>([]);
  const [fileResults, setFileResults] = useState<FileResult[]>([]);
  const [uploading, setUploading] = useState(false);
  const [failure, setFailure] = useState<UserFacingError | null>(null);
  const [intakeError, setIntakeError] = useState("");
  const [draftLoading, setDraftLoading] = useState(false);
  const [draftError, setDraftError] = useState<UserFacingError | null>(null);
  const [draft, setDraft] = useState<Awaited<ReturnType<typeof casesApi.generateDraft>> | null>(null);
  const [draftSource, setDraftSource] = useState("");
  const [draftNotice, setDraftNotice] = useState("");
  const [acceptedAiFields, setAcceptedAiFields] = useState<Set<AIField>>(() => new Set());
  const [confirmedAiDraft, setConfirmedAiDraft] = useState(false);
  const [confirmLeave, setConfirmLeave] = useState(false);
  const [securityLevel, setSecurityLevel] = useState<"PRIVATE" | "RESTRICTED" | "PUBLIC">("PRIVATE");

  const { register, handleSubmit, setError, clearErrors, reset, setValue, getValues, watch, formState: { errors, isSubmitting, isDirty } } = useForm<Values>({
    resolver: zodResolver(schema), mode: "onTouched",
    defaultValues: { title: "", description: "", caseNumber: "", court: "", caseType: "", petitioner: "", respondent: "", partiesText: "", facts: "", legalIssues: "", filingDate: "", incidentDate: "" },
  });
  const sourceText = watch("description") ?? "";
  const draftIsCurrent = draft !== null && sourceText === draftSource;

  useEffect(() => {
    if (!draftPrefill) return;
    const suggestions: Array<[AIField, string | null | undefined]> = [
      ["title", draftPrefill.title],
      ["description", draftPrefill.description],
      ["caseType", draftPrefill.caseType],
      ["court", draftPrefill.courtName],
      ["caseNumber", draftPrefill.caseNumber],
      ["partiesText", draftPrefill.parties],
      ["facts", draftPrefill.facts],
      ["legalIssues", draftPrefill.legalIssues],
      ["filingDate", draftPrefill.filingDate],
      ["incidentDate", draftPrefill.incidentDate],
    ];
    const applied = new Set<AIField>();
    for (const [field, suggestion] of suggestions) {
      const value = acceptCaseSuggestion(getValues(field), suggestion);
      if (!value) continue;
      setValue(field, value, { shouldDirty: true, shouldValidate: true });
      applied.add(field);
    }
    if (applied.size > 0) {
      setAcceptedAiFields((current) => new Set([...current, ...applied]));
      setConfirmedAiDraft(false);
    }
  }, [draftPrefill, getValues, setValue]);

  const generateDraft = async () => {
    const source = getValues("description")?.trim() ?? "";
    if (!canRequestCaseDraft(source, draftLoading, caseCreated)) return;
    setDraftLoading(true);
    setDraftError(null);
    setDraftNotice("");
    try {
      const result = await casesApi.generateDraft(source);
      setDraft(result);
      setDraftSource(source);
    } catch (error) {
      setDraftError(describeError(error, "AI-assisted case extraction"));
    } finally {
      setDraftLoading(false);
    }
  };

  const clearDraft = () => {
    if (draftLoading) return;
    setDraft(null);
    setDraftSource("");
    setDraftError(null);
    setDraftNotice("");
  };

  const applySuggestion = (field: AIField, suggestion: string | null | undefined) => {
    const value = acceptCaseSuggestion(getValues(field), suggestion);
    if (!value) {
      setDraftNotice("The suggestion was not applied. Empty suggestions are ignored and existing form values are kept.");
      return;
    }
    setValue(field, value, { shouldDirty: true, shouldValidate: true });
    setAcceptedAiFields((current) => new Set(current).add(field));
    setConfirmedAiDraft(false);
    setDraftNotice(`${AI_FIELDS.find(([key]) => key === field)?.[1] ?? "Suggestion"} copied to the form for your review.`);
  };
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (!isDirty || caseCreated || isSubmitting) return;
      event.preventDefault(); event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [isDirty, caseCreated, isSubmitting]);

  const uploadForCase = async (): Promise<boolean> => {
    const target = createdCase.current;
    if (!target || files.length === 0) return true;
    if (uploading) return false;
    setUploading(true); setFailure(null); setIntakeError("");
    const id = batchId.current ?? crypto.randomUUID();
    batchId.current = id;
    try {
      const batch = await documentsApi.uploadBatch(target.id, files, id);
      let processingFailed = false;
      const results: FileResult[] = batch.items.map((item) => ({
        name: item.filename,
        status: item.error ? "Upload failed" : item.document?.status ?? "Uploaded",
        detail: item.error,
      }));
      setFileResults(results);
      for (const item of batch.items) {
        if (!item.document) continue;
        const index = item.order;
        if (item.document.status === "processed" || item.document.status === "needs_review") continue;
        try {
          setFileResults((current) => current.map((entry, i) => i === index ? { ...entry, status: "Processing" } : entry));
          const processed: CaseDocument = await documentsApi.process(target.id, item.document.id);
          const status = processed.status === "processed" ? "Processed" : processed.status === "needs_review" ? "Review required" : processed.status;
          setFileResults((current) => current.map((entry, i) => i === index ? { ...entry, status } : entry));
          if (processed.status !== "processed" && processed.status !== "needs_review") processingFailed = true;
        } catch (error) {
          processingFailed = true;
          const described = describeError(error, item.filename);
          setFileResults((current) => current.map((entry, i) => i === index ? { ...entry, status: "Processing failed", detail: described.detail || described.title } : entry));
        }
      }
      if (batch.failureCount > 0) setIntakeError("Some files were not accepted. Retry the same submission to continue; accepted files will not be duplicated.");
      else if (processingFailed) setIntakeError("Some files need processing retries. Retry this submission; already processed files will be reused.");
      else setIntakeError("");
      return batch.failureCount === 0 && !processingFailed;
    } catch (error) {
      setFailure(describeError(error, "the document batch"));
      setIntakeError("Your case was saved. Retry the file submission to resume without creating another case.");
      return false;
    } finally {
      setUploading(false);
    }
  };

  const onSubmit = async (values: Values) => {
    if (createdCase.current) { await uploadForCase(); return; }
    if (!canSaveCaseWithSuggestions(acceptedAiFields.size > 0, confirmedAiDraft)) {
      setIntakeError("Review the AI-suggested fields and confirm them before saving this case.");
      return;
    }
    if (!values.description?.trim() && files.length === 0) {
      setIntakeError("Add a description or at least one document or image to start the case.");
      return;
    }
    setIntakeError(""); setFailure(null); clearErrors();
    try {
      intakeRequestId.current ??= crypto.randomUUID();
      const created = await casesApi.create({
        intakeRequestId: intakeRequestId.current,
        title: values.title.trim() || "New legal matter",
        description: values.description || undefined,
        caseNumber: values.caseNumber || undefined,
        court: values.court || undefined,
        caseType: values.caseType || undefined,
        partiesText: values.partiesText || undefined,
        facts: values.facts || undefined,
        legalIssues: values.legalIssues || undefined,
        filingDate: values.filingDate || undefined,
        incidentDate: values.incidentDate || undefined,
        privacy: securityLevel === "RESTRICTED" ? "shared" : securityLevel === "PUBLIC" ? "public" : "private",
        securityLevel,
        security_level: securityLevel,
        parties: [
          { role: "Petitioner", name: values.petitioner ?? "" },
          { role: "Respondent", name: values.respondent ?? "" },
        ],
      });
      createdCase.current = { id: created.id, title: created.title };
      setCaseCreated(true);
      reset(values);
      const filesComplete = files.length > 0 ? await uploadForCase() : true;
      if (filesComplete) navigate(`/cases/${encodeURIComponent(created.id)}`);
    } catch (error) {
      setFailure(describeError(error, "the case"));
      if (error && typeof error === "object" && "fieldErrors" in error) {
        const fields = (error as { fieldErrors: Record<string, string> }).fieldErrors;
        for (const [name, message] of Object.entries(fields)) {
          if (name === "title" || name === "description" || name === "caseNumber" || name === "court" || name === "caseType" || name === "partiesText" || name === "facts" || name === "legalIssues" || name === "filingDate" || name === "incidentDate") setError(name, { message });
        }
      }
    }
  };

  const submitRetry = async () => {
    if (await uploadForCase() && createdCase.current) {
      navigate(`/cases/${encodeURIComponent(createdCase.current.id)}`);
    }
  };
  const leave = () => {
    if (isDirty && !caseCreated) {
      setConfirmLeave(true);
      return;
    }
    navigate("/cases");
  };

  return (
    <ContentContainer>
      <button type="button" onClick={onBack} className="mb-4 inline-flex min-h-10 items-center gap-1.5 text-[12.5px] font-semibold text-muted transition-colors hover:text-ink"><ArrowLeft className="h-3.5 w-3.5" aria-hidden />Back to creation methods</button>
      <PageHeader eyebrow="Create case" title="Start with what you have." description="Describe the matter, add legal documents, capture pages, or combine these inputs. You can begin without a document." />

      <div className="mx-auto max-w-[900px]">
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-4 space-y-7">
          {draftPrefill && <InlineNotice tone="warning">AI-suggested fields from your conversation are copied only into blank fields. Review and edit them; no field-level citations are provided. Confirm the suggestions below before saving.</InlineNotice>}
          {failure && <ErrorState error={failure} onRetry={failure.retryable && !caseCreated ? () => void handleSubmit(onSubmit)() : undefined} />}
          {intakeError && <InlineNotice tone="warning">{intakeError}</InlineNotice>}

          <fieldset disabled={isSubmitting || caseCreated} className="space-y-7 disabled:opacity-90">
            <FormSection number="01" title="Describe your case" description="Use your own words in Hindi, English, or Hinglish. Keep your original wording; legal terms are not required.">
              <FormField label="Workspace title" placeholder="New legal matter" error={errors.title?.message} {...register("title")} />
              <TextareaField label="What happened or what help do you need?" placeholder="Describe the situation in your own wordsâ€¦" error={errors.description?.message} rows={7} {...register("description")} />
              <p className="text-[10px] text-muted">Up to 10,000 characters. Your description is stored as your account of events, not as independently verified evidence.</p>
              <div className="border border-line bg-paper p-4">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <p className="text-[12.5px] font-semibold text-ink">AI-assisted extraction</p>
                    <p className="mt-1 text-[11.5px] leading-relaxed text-muted">
                      Extract suggestions from your description using the existing case-draft service. Documents are not sent to this service.
                    </p>
                  </div>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={!documentUploadAvailable || !canRequestCaseDraft(sourceText, draftLoading, caseCreated) || isSubmitting}
                    loading={draftLoading}
                    onClick={() => void generateDraft()}
                    leadingIcon={<Sparkles className="h-3.5 w-3.5" aria-hidden />}
                  >
                    {draftLoading ? "Extractingâ€¦" : draft ? "Retry extraction" : "Suggest fields"}
                  </Button>
                </div>
                {!documentUploadAvailable && (
                  <p className="mt-2 text-[11px] text-muted">AI suggestions require the connected case service; they are unavailable in local-only mode.</p>
                )}
                {sourceText.trim().length < 20 && (
                  <p className="mt-2 text-[11px] text-muted">Enter at least 20 characters in your description to request suggestions.</p>
                )}
                {draftError && (
                  <ErrorState
                    error={draftError}
                    compact
                    className="mt-4"
                    onRetry={draftError.retryable ? () => void generateDraft() : undefined}
                  />
                )}
                {draft && (
                  <section aria-label="AI extraction suggestions" aria-live="polite" className="mt-4 border-t border-line pt-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <h3 className="text-[12.5px] font-semibold text-ink">Review suggestions</h3>
                        <p className="mt-1 text-[11px] text-muted">
                          Source: the description you entered. The service does not provide field-level citations.
                        </p>
                      </div>
                      <Button type="button" variant="ghost" size="sm" disabled={draftLoading} onClick={clearDraft}>Cancel review</Button>
                    </div>
                    {!draftIsCurrent && (
                      <p role="alert" className="mt-3 text-[11.5px] text-warning">
                        The description changed after extraction. These suggestions are stale; run extraction again before applying any.
                      </p>
                    )}
                    <ul className="mt-3 divide-y divide-line">
                      {AI_FIELDS.map(([field, label]) => {
                        const suggestion = field === "court" ? draft.courtName : field === "partiesText" ? draft.parties : draft[field];
                        if (!suggestion) return null;
                        const existing = getValues(field)?.trim();
                        return (
                          <li key={field} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-start sm:justify-between">
                            <div className="min-w-0">
                              <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">{label}</p>
                              <p className="mt-1 whitespace-pre-wrap break-words text-[12.5px] text-ink">{suggestion}</p>
                              <p className="mt-1 text-[10.5px] text-muted">Source: your case description Â· AI suggestion, not verified evidence</p>
                            </div>
                            <Button
                              type="button"
                              variant="secondary"
                              size="sm"
                              disabled={!draftIsCurrent || Boolean(existing) || caseCreated || isSubmitting}
                              onClick={() => applySuggestion(field, suggestion)}
                            >
                              {existing ? "Keep entered value" : "Use suggestion"}
                            </Button>
                          </li>
                        );
                      })}
                    </ul>
                    {(draft.warnings.length > 0 || draft.missingFields.length > 0) && (
                      <div className="mt-3 space-y-2 text-[11px] leading-relaxed text-muted">
                        {draft.warnings.map((warning, index) => <p key={`warning-${index}`}>Warning: {warning}</p>)}
                        {draft.missingFields.length > 0 && <p>Not found in source: {draft.missingFields.join(", ")}</p>}
                      </div>
                    )}
                    {draftNotice && <p role="status" className="mt-3 text-[11.5px] text-walnut">{draftNotice}</p>}
                  </section>
                )}
              </div>
              {acceptedAiFields.size > 0 && (
                <label className="flex items-start gap-3 border-l-2 border-brass/55 py-1 pl-4 text-[12px] leading-relaxed text-muted">
                  <input
                    type="checkbox"
                    checked={confirmedAiDraft}
                    onChange={(event) => setConfirmedAiDraft(event.target.checked)}
                    className="mt-0.5"
                  />
                  I reviewed the AI suggestions I copied into the form and confirm the current values before saving.
                </label>
              )}
            </FormSection>

            <FormSection number="02" title="Add documents or capture pages" description="Choose files, use your device camera, or combine both. Images enter the existing Hindi-English OCR and document review pipeline.">
              <CaseIntakeFiles items={files} onChange={setFiles} disabled={caseCreated || isSubmitting || !documentUploadAvailable} />
              {!documentUploadAvailable && <InlineNotice tone="warning" className="mt-3">File upload needs the connected document service. You can still create a text-only case.</InlineNotice>}
            </FormSection>

            <FormSection number="03" title="Optional case details" description="Add details you already know. You can leave these blank and continue.">
              <div className="grid gap-5 sm:grid-cols-2">
                <FormField label="Case number" optionalLabel="Optional" error={errors.caseNumber?.message} {...register("caseNumber")} />
                <FormField label="Court or forum" optionalLabel="Optional" error={errors.court?.message} {...register("court")} />
              </div>
              <FormField label="Case type" optionalLabel="Optional" error={errors.caseType?.message} {...register("caseType")} />
              <div className="grid gap-5 sm:grid-cols-2">
                <FormField label="Petitioner or applicant" optionalLabel="Optional" error={errors.petitioner?.message} {...register("petitioner")} />
                <FormField label="Respondent or opposite party" optionalLabel="Optional" error={errors.respondent?.message} {...register("respondent")} />
              </div>
              <TextareaField label="Parties as recorded" optionalLabel="Optional" error={errors.partiesText?.message} rows={3} {...register("partiesText")} />
              <div className="grid gap-5 sm:grid-cols-2">
                <FormField label="Filing date" optionalLabel="Optional" type="date" error={errors.filingDate?.message} {...register("filingDate")} />
                <FormField label="Incident date" optionalLabel="Optional" type="date" error={errors.incidentDate?.message} {...register("incidentDate")} />
              </div>
              <TextareaField label="Facts as recorded" optionalLabel="Optional" error={errors.facts?.message} rows={4} {...register("facts")} />
              <TextareaField label="Legal issues as recorded" optionalLabel="Optional" error={errors.legalIssues?.message} rows={4} {...register("legalIssues")} />
            </FormSection>

            <FormSection
              number="04"
              title="Workspace security & privacy"
                description="Select the access tier for this legal matter. Access restrictions are strictly enforced across APIs and documents."
              >
                <div className="grid gap-3 sm:grid-cols-3" role="radiogroup" aria-label="Case security level">
                  <button
                    type="button"
                    role="radio"
                    aria-checked={securityLevel === "PRIVATE"}
                    onClick={() => setSecurityLevel("PRIVATE")}
                    className={cn(
                      "flex flex-col items-start gap-2.5 rounded border p-4 text-left transition-all",
                      securityLevel === "PRIVATE"
                        ? "border-walnut bg-parchment/60 ring-1 ring-walnut"
                        : "border-line bg-paper hover:border-walnut/40"
                    )}
                  >
                    <div className="flex w-full items-center justify-between">
                      <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-walnut/10 text-walnut">
                        <Lock className="h-4 w-4" aria-hidden />
                      </span>
                      {securityLevel === "PRIVATE" && (
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-walnut">Active</span>
                      )}
                    </div>
                    <div>
                      <h3 className="font-serif text-[15px] font-bold text-ink">Private</h3>
                      <p className="mt-0.5 text-[11px] font-medium text-walnut">Solo Advocate / Chamber</p>
                    </div>
                    <p className="text-[12px] leading-relaxed text-muted">
                      Strictly confidential. Only you have access to this matter and its evidence.
                    </p>
                  </button>

                  <button
                    type="button"
                    role="radio"
                    aria-checked={securityLevel === "RESTRICTED"}
                    onClick={() => setSecurityLevel("RESTRICTED")}
                    className={cn(
                      "flex flex-col items-start gap-2.5 rounded border p-4 text-left transition-all",
                      securityLevel === "RESTRICTED"
                        ? "border-indigo-ai bg-indigo-soft/60 ring-1 ring-indigo-ai"
                        : "border-line bg-paper hover:border-indigo-ai/40"
                    )}
                  >
                    <div className="flex w-full items-center justify-between">
                      <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-indigo-ai/10 text-indigo-ai">
                        <Users className="h-4 w-4" aria-hidden />
                      </span>
                      {securityLevel === "RESTRICTED" && (
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-indigo-ai">Active</span>
                      )}
                    </div>
                    <div>
                      <h3 className="font-serif text-[15px] font-bold text-ink">Restricted</h3>
                      <p className="mt-0.5 text-[11px] font-medium text-indigo-ai">Chamber Team / Firm</p>
                    </div>
                    <p className="text-[12px] leading-relaxed text-muted">
                      Shared with your team. Access requires assigned collaborator roles.
                    </p>
                  </button>

                  <button
                    type="button"
                    role="radio"
                    aria-checked={securityLevel === "PUBLIC"}
                    onClick={() => setSecurityLevel("PUBLIC")}
                    className={cn(
                      "flex flex-col items-start gap-2.5 rounded border p-4 text-left transition-all",
                      securityLevel === "PUBLIC"
                        ? "border-success bg-success-soft/60 ring-1 ring-success"
                        : "border-line bg-paper hover:border-success/40"
                    )}
                  >
                    <div className="flex w-full items-center justify-between">
                      <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-success/10 text-success">
                        <Globe className="h-4 w-4" aria-hidden />
                      </span>
                      {securityLevel === "PUBLIC" && (
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-success">Active</span>
                      )}
                    </div>
                    <div>
                      <h3 className="font-serif text-[15px] font-bold text-ink">Public</h3>
                      <p className="mt-0.5 text-[11px] font-medium text-success">Open Legal Docket</p>
                    </div>
                    <p className="text-[12px] leading-relaxed text-muted">
                      Open docket matter. Readable by all authenticated advocates in workspace.
                    </p>
                  </button>
                </div>
              </FormSection>
              {!caseCreated && <div className="flex flex-col-reverse gap-3 border-t border-line pt-6 sm:flex-row sm:justify-end"><Button type="button" variant="ghost" onClick={leave} disabled={isSubmitting}>Cancel</Button><Button type="submit" loading={isSubmitting}>{isSubmitting ? "Creating case and processingâ€¦" : "Create case"}</Button></div>}
          </fieldset>

          {caseCreated && createdCase.current && <section className="space-y-3 rounded border border-success/40 bg-paper p-5" aria-live="polite">
            <div><h2 className="font-serif text-[1.25rem] text-ink">Case created</h2><p className="mt-1 text-[12px] text-muted">{createdCase.current.title} Â· your description and files remain associated with this case.</p></div>
            {files.length > 0 && <ol className="space-y-1.5">{files.map(({ file }, index) => { const result = fileResults[index]; return <li key={`${file.name}:${file.lastModified}:${index}`} className="flex flex-wrap justify-between gap-2 text-[11px]"><span className="break-all text-ink">{index + 1}. {file.name} Â· {formatBytes(file.size)}</span><span className={result?.status.includes("failed") ? "text-red-700" : "text-muted"}>{result?.status ?? (uploading ? "Uploadingâ€¦" : "Waiting")}{result?.detail ? ` Â· ${result.detail}` : ""}</span></li>; })}</ol>}
            <div className="flex flex-wrap gap-2">
              {files.length > 0 && (intakeError || fileResults.some((item) => item.status.toLowerCase().includes("failed"))) && <Button type="button" variant="secondary" size="sm" loading={uploading} onClick={submitRetry}>Retry incomplete files</Button>}
              <ButtonLink to={`/cases/${encodeURIComponent(createdCase.current.id)}`} size="sm">Open case workspace</ButtonLink>
            </div>
          </section>}
        </form>
      </div>

      {confirmLeave && <div className="fixed inset-0 z-[80] grid place-items-center bg-walnut-deep/45 px-5" role="presentation"><div role="alertdialog" aria-modal="true" aria-labelledby="unsaved-title" className="w-full max-w-md rounded border border-line bg-paper p-6 shadow-paper-lg"><p className="eyebrow">Unsaved case</p><h2 id="unsaved-title" className="mt-2 font-serif text-[1.55rem]">Leave without creating this case?</h2><p className="mt-2 text-[13px] text-muted">The information entered here will be discarded.</p><div className="mt-6 flex justify-end gap-3"><Button type="button" variant="secondary" onClick={() => setConfirmLeave(false)}>Keep editing</Button><Button type="button" variant="destructive" onClick={() => navigate("/cases")}>Leave page</Button></div></div></div>}
    </ContentContainer>
  );
}


