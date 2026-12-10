import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowLeft, Globe, Lock, Users } from "lucide-react";
import { cn } from "@/utils/cn";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { describeError, type UserFacingError } from "@/api/client";
import { CaseIntakeFiles, type CaseIntakeFile } from "@/components/cases/CaseIntakeFiles";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { FormSection, TextareaField } from "@/components/ui/Fields";
import { ErrorState, InlineNotice, AnimatedWorkingIcon } from "@/components/ui/States";
import { FormField } from "@/components/auth/FormField";
import { formatBytes } from "@/utils/format";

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

export function CaseManualCreationForm({
  onBack,
}: {
  onBack: () => void;
}) {
  const navigate = useNavigate();
  const createdCase = useRef<{ id: string; title: string } | null>(null);
  const [caseCreated, setCaseCreated] = useState(false);
  const [files, setFiles] = useState<CaseIntakeFile[]>([]);
  const [fileResults, setFileResults] = useState<FileResult[]>([]);
  const [uploading, setUploading] = useState(false);
  const [failure, setFailure] = useState<UserFacingError | null>(null);
  const [intakeError, setIntakeError] = useState("");
  const [confirmLeave, setConfirmLeave] = useState(false);
  const [securityLevel, setSecurityLevel] = useState<"PRIVATE" | "RESTRICTED" | "PUBLIC">("PRIVATE");

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    mode: "onTouched",
    defaultValues: {
      title: "",
      description: "",
      caseNumber: "",
      court: "",
      caseType: "",
      petitioner: "",
      respondent: "",
      partiesText: "",
      facts: "",
      legalIssues: "",
      filingDate: "",
      incidentDate: "",
    },
  });

  const onSubmit = async (values: Values) => {
    setFailure(null);
    setIntakeError("");
    try {
      const partiesText = values.partiesText || [values.petitioner, values.respondent].filter(Boolean).join(" v. ");

      const result = await casesApi.create({
        title: values.title.trim(),
        description: values.description.trim(),
        caseNumber: values.caseNumber?.trim() || undefined,
        court: values.court?.trim() || undefined,
        caseType: values.caseType?.trim() || undefined,
        parties: [values.petitioner && { role: "Petitioner", name: values.petitioner }, values.respondent && { role: "Respondent", name: values.respondent }].filter((party): party is { role: string; name: string } => Boolean(party)),
        partiesText: partiesText || undefined,
        facts: values.facts?.trim() || undefined,
        legalIssues: values.legalIssues?.trim() || undefined,
        filingDate: values.filingDate || undefined,
        incidentDate: values.incidentDate || undefined,
        securityLevel,
      });

      createdCase.current = { id: result.id, title: result.title };
      setCaseCreated(true);

      if (files.length > 0) {
        setUploading(true);
        try {
          const uploads = await documentsApi.uploadBatch(result.id, files, crypto.randomUUID());
          const results: FileResult[] = [];
          for (const item of uploads.items) {
            if (!item.document) {
              results[item.order] = { name: item.filename, status: "Failed to upload", detail: item.error };
              continue;
            }
            try {
              const document = item.document.status === "queued"
                ? await documentsApi.process(result.id, item.document.id)
                : item.document;
              results[item.order] = {
                name: item.filename,
                status: document.status === "needs_review" ? "Indexed; review needed" : "Indexed",
              };
            } catch {
              results[item.order] = { name: item.filename, status: "Uploaded; Indexing Failed" };
            }
          }
          setFileResults(results);
        } catch (uploadErr) {
          setIntakeError("One or more documents could not be attached immediately. You can upload them in the case workspace.");
        } finally {
          setUploading(false);
        }
      }
    } catch (error) {
      setFailure(describeError(error, "case creation"));
    }
  };

  const leave = () => {
    if (isDirty && !caseCreated) {
      setConfirmLeave(true);
    } else {
      onBack();
    }
  };

  return (
    <ContentContainer>
      <div className="mx-auto max-w-3xl">
        <button
          type="button"
          onClick={leave}
          className="mb-4 inline-flex items-center gap-1 text-[12.5px] font-semibold text-muted hover:text-ink"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden /> Back to cases
        </button>

        <PageHeader
          eyebrow="Case intake"
          title="Create a new case"
          description="Enter matter details and optionally attach intake files. Once created, open the case to explore AI document analysis, predict legal precedents, and inspect statutory articles."
        />

        <form onSubmit={handleSubmit(onSubmit)} className="mt-8 space-y-8">
          {failure && <ErrorState error={failure} onRetry={failure.retryable && !caseCreated ? () => void handleSubmit(onSubmit)() : undefined} />}
          {intakeError && <InlineNotice tone="warning">{intakeError}</InlineNotice>}

          <fieldset disabled={isSubmitting || caseCreated} className="space-y-7 disabled:opacity-90">
            {/* 01: Case Matter */}
            <FormSection
              number="01"
              title="Describe your case"
              description="Enter the title and description in your own words. Legal citations and sections can be added or analyzed later."
            >
              <FormField
                label="Case title / Matter name"
                placeholder="e.g. State of Maharashtra v. Rajesh Sharma or TechCorp Commercial Dispute"
                error={errors.title?.message}
                {...register("title")}
              />
              <TextareaField
                label="What happened? (Facts and background)"
                placeholder="Describe the factual background, key dispute, FIR details, or matter summary in your own words…"
                error={errors.description?.message}
                rows={6}
                {...register("description")}
              />
            </FormSection>

            {/* 02: Metadata */}
            <FormSection
              number="02"
              title="Case metadata & forum"
              description="Specify court details, case numbers, and primary parties if known."
            >
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  label="Court or Forum"
                  placeholder="e.g. High Court of Delhi, Supreme Court of India"
                  error={errors.court?.message}
                  {...register("court")}
                />
                <FormField
                  label="Case / Docket Number"
                  placeholder="e.g. CRL.A. 142/2026 or CS(COMM) 88/2025"
                  error={errors.caseNumber?.message}
                  {...register("caseNumber")}
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  label="Case Category / Type"
                  placeholder="e.g. Criminal Appeal, Writ Petition, Commercial Suit, Bail Application"
                  error={errors.caseType?.message}
                  {...register("caseType")}
                />
                <FormField
                  label="Filing / Institution Date"
                  type="date"
                  error={errors.filingDate?.message}
                  {...register("filingDate")}
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  label="Petitioner / Appellant / Plaintiff"
                  placeholder="e.g. ABC Pvt Ltd / Rajesh Sharma"
                  error={errors.petitioner?.message}
                  {...register("petitioner")}
                />
                <FormField
                  label="Respondent / Defendant / State"
                  placeholder="e.g. State of NCT of Delhi / XYZ Corp"
                  error={errors.respondent?.message}
                  {...register("respondent")}
                />
              </div>
            </FormSection>

            {/* 03: Documents */}
            <FormSection
              number="03"
              title="Intake documents"
              description="Optionally attach case pleadings, FIRs, contracts, or notices. They will be processed for AI analysis."
            >
              <CaseIntakeFiles items={files} onChange={setFiles} />
            </FormSection>

            {/* 04: Confidentiality */}
            <FormSection
              number="04"
              title="Security & confidentiality"
              description="Select the security tier for this case workspace."
            >
              <div className="grid gap-3 sm:grid-cols-3">
                <button
                  type="button"
                  role="radio"
                  aria-checked={securityLevel === "PRIVATE"}
                  onClick={() => setSecurityLevel("PRIVATE")}
                  className={cn(
                    "flex flex-col items-start gap-2.5 rounded border p-4 text-left transition-all",
                    securityLevel === "PRIVATE"
                      ? "border-brass bg-brass/10 ring-1 ring-brass"
                      : "border-line bg-paper hover:border-brass/40"
                  )}
                >
                  <div className="flex w-full items-center justify-between">
                    <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-brass/10 text-brass">
                      <Lock className="h-4 w-4" aria-hidden />
                    </span>
                    {securityLevel === "PRIVATE" && (
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-brass">Active</span>
                    )}
                  </div>
                  <div>
                    <h3 className="font-serif text-[15px] font-bold text-ink">Private</h3>
                    <p className="mt-0.5 text-[11px] font-medium text-brass">Lead Counsel Only</p>
                  </div>
                  <p className="text-[12px] leading-relaxed text-muted">
                    Encrypted client-attorney privileged matter. Only you can view or edit this file.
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
                      ? "border-indigo-ai bg-indigo-ai/10 ring-1 ring-indigo-ai"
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
                    Shared with assigned advocates and chamber juniors with collaborator access.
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
                      ? "border-emerald-600 bg-emerald-50 ring-1 ring-emerald-600"
                      : "border-line bg-paper hover:border-emerald-600/40"
                  )}
                >
                  <div className="flex w-full items-center justify-between">
                    <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                      <Globe className="h-4 w-4" aria-hidden />
                    </span>
                    {securityLevel === "PUBLIC" && (
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700">Active</span>
                    )}
                  </div>
                  <div>
                    <h3 className="font-serif text-[15px] font-bold text-ink">Public</h3>
                    <p className="mt-0.5 text-[11px] font-medium text-emerald-700">Open Legal Docket</p>
                  </div>
                  <p className="text-[12px] leading-relaxed text-muted">
                    Open public docket matter accessible to all authenticated advocates in workspace.
                  </p>
                </button>
              </div>
            </FormSection>

            {!caseCreated && (
              <div className="flex flex-col-reverse gap-3 border-t border-line pt-6 sm:flex-row sm:justify-end">
                <Button type="button" variant="ghost" onClick={leave} disabled={isSubmitting}>
                  Cancel
                </Button>
                <Button type="submit" loading={isSubmitting}>
                  {isSubmitting ? "Creating case and processing…" : "Create case"}
                </Button>
              </div>
            )}
          </fieldset>

          {caseCreated && createdCase.current && (
            <section className="space-y-4 rounded-xl border border-emerald-500/40 bg-emerald-50/50 p-6" aria-live="polite">
              <div>
                <h2 className="font-serif text-[1.3rem] font-bold text-ink">Case created successfully</h2>
                <p className="mt-1 text-[13px] text-muted">
                  {createdCase.current.title} · Intake record and documents registered.
                </p>
              </div>
              {files.length > 0 && (
                <ol className="space-y-1.5 rounded-lg border border-line bg-white p-3 text-[12px]">
                  {files.map(({ file }, index) => {
                    const result = fileResults[index];
                    return (
                      <li key={`${file.name}:${file.lastModified}:${index}`} className="flex flex-wrap justify-between gap-2">
                        <span className="break-all font-medium text-ink">
                          {index + 1}. {file.name} · {formatBytes(file.size)}
                        </span>
                        <span className={result?.status.includes("Failed") ? "text-red-700 font-semibold" : "text-emerald-700 font-semibold"}>
                          {result?.status ?? (
                            uploading ? (
                              <span className="inline-flex items-center gap-1.5 text-brass font-medium">
                                <AnimatedWorkingIcon variant="upload" size="xs" /> Uploading & indexing…
                              </span>
                            ) : (
                              "Attached"
                            )
                          )}
                        </span>
                      </li>
                    );
                  })}
                </ol>
              )}
              <div className="flex flex-wrap gap-2 pt-2">
                <ButtonLink to={`/cases/${encodeURIComponent(createdCase.current.id)}`} size="sm">
                  Open case workspace →
                </ButtonLink>
              </div>
            </section>
          )}
        </form>
      </div>

      {confirmLeave && (
        <div className="lc-backdrop fixed inset-0 z-[80] grid place-items-center bg-walnut-deep/45 px-5" role="presentation">
          <div role="alertdialog" aria-modal="true" aria-labelledby="unsaved-title" className="lc-dialog w-full max-w-md rounded-xl border border-line bg-paper p-6 shadow-paper-lg">
            <p className="eyebrow">Unsaved case</p>
            <h2 id="unsaved-title" className="mt-2 font-serif text-[1.55rem]">Leave without creating this case?</h2>
            <p className="mt-2 text-[13px] text-muted">The information entered here will be discarded.</p>
            <div className="mt-6 flex justify-end gap-3">
              <Button type="button" variant="secondary" onClick={() => setConfirmLeave(false)}>
                Keep editing
              </Button>
              <Button type="button" variant="destructive" onClick={() => navigate("/cases")}>
                Leave page
              </Button>
            </div>
          </div>
        </div>
      )}
    </ContentContainer>
  );
}
