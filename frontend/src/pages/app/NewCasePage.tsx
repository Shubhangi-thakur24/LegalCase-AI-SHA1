import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowLeft, Globe, LockKeyhole } from "lucide-react";
import { casesApi } from "@/api/cases";
import { fetchDraftTemplates, type LegalCatalogItem } from "@/api/library";
import { describeError, type UserFacingError } from "@/api/client";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { FormSection, TextareaField } from "@/components/ui/Fields";
import { ErrorState, InlineNotice } from "@/components/ui/States";
import { FormField } from "@/components/auth/FormField";
import { PrivacyBadge } from "@/components/legal/Badges";

const optionalText = z.string().trim().optional().or(z.literal(""));

/** Fields mirror the existing CreateCasePayload; no frontend-only values are added. */
const schema = z.object({
  title: z.string().trim().min(1, "Case title is required."),
  description: optionalText,
  caseNumber: optionalText,
  court: optionalText,
  caseType: optionalText,
  petitioner: optionalText,
  respondent: optionalText,
});

type Values = z.infer<typeof schema>;

const FIELD_MAP: Record<string, keyof Values> = {
  title: "title",
  description: "description",
  case_number: "caseNumber",
  caseNumber: "caseNumber",
  court: "court",
  case_type: "caseType",
  caseType: "caseType",
  petitioner: "petitioner",
  respondent: "respondent",
};

export default function NewCasePage() {
  const navigate = useNavigate();
  const requestInFlight = useRef(false);
  const allowNavigation = useRef(false);
  const [failure, setFailure] = useState<UserFacingError | null>(null);
  const [templates, setTemplates] = useState<LegalCatalogItem[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState("");
  const [openInEditor, setOpenInEditor] = useState(true);
  const [privacyMode, setPrivacyMode] = useState<"private" | "public">("private");
  const [confirmLeave, setConfirmLeave] = useState(false);

  useEffect(() => {
    let active = true;
    fetchDraftTemplates()
      .then((res) => {
        if (active) setTemplates(res.items || []);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const {
    register,
    handleSubmit,
    setError,
    setValue,
    getValues,
    clearErrors,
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
    },
  });

  useEffect(() => {
    const warnBeforeUnload = (event: BeforeUnloadEvent) => {
      if (!isDirty || isSubmitting || allowNavigation.current) return;
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warnBeforeUnload);
    return () => window.removeEventListener("beforeunload", warnBeforeUnload);
  }, [isDirty, isSubmitting]);

  const onSubmit = async (values: Values) => {
    if (requestInFlight.current) return;
    requestInFlight.current = true;
    setFailure(null);
    clearErrors();

    try {
      const created = await casesApi.create({
        title: values.title,
        description: values.description || undefined,
        caseNumber: values.caseNumber || undefined,
        court: values.court || undefined,
        caseType: values.caseType || undefined,
        privacy: privacyMode,
        parties: [
          { role: "Petitioner", name: values.petitioner ?? "" },
          { role: "Respondent", name: values.respondent ?? "" },
        ],
      });

      allowNavigation.current = true;
      const selectedTemplate = templates.find((t) => t.doc_id === selectedTemplateId);
      if (selectedTemplate?.full_text && openInEditor) {
        navigate(`/cases/${encodeURIComponent(created.id)}/editor`, {
          replace: true,
          state: { draft: selectedTemplate.full_text },
        });
      } else {
        navigate(`/cases/${encodeURIComponent(created.id)}`, { replace: true });
      }
    } catch (error) {
      const described = describeError(error, "the case");
      setFailure(described);
      let focusFirst = true;
      for (const [field, message] of Object.entries(described.fieldErrors)) {
        const target = FIELD_MAP[field];
        if (!target) continue;
        setError(target, { message }, { shouldFocus: focusFirst });
        focusFirst = false;
      }
    } finally {
      requestInFlight.current = false;
    }
  };

  const retry = () => void handleSubmit(onSubmit)();

  const leaveForCases = () => {
    if (isDirty && !isSubmitting && !allowNavigation.current) {
      setConfirmLeave(true);
      return;
    }
    navigate("/cases");
  };

  return (
    <ContentContainer>
      <button
        type="button"
        onClick={leaveForCases}
        className="mb-4 inline-flex min-h-10 items-center gap-1.5 text-[12.5px] font-semibold text-muted transition-colors hover:text-ink"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
        Cases
      </button>

      <PageHeader
        eyebrow="Create case"
        title="Create a private case workspace."
        description="Add the information you have now. Documents and case-specific research can be added after creation."
      />

      <div className="mx-auto max-w-[900px]">
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-4">
          {failure?.kind === "validation" ? (
            <InlineNotice tone="warning" className="mb-4">{failure.detail}</InlineNotice>
          ) : failure ? (
            <ErrorState error={failure} onRetry={failure.retryable ? retry : undefined} className="mb-4" />
          ) : null}

          <fieldset disabled={isSubmitting} className="contents">
            <FormSection number="01" title="Case information" description="Give this workspace a clear title and an optional description.">
              {templates.length > 0 && (
                <div className="space-y-2 rounded-[4px] border border-line bg-ivory/60 p-3.5">
                  <label htmlFor="case-draft-template" className="block text-[12.5px] font-semibold text-ink">
                    Indian legal draft template <span className="font-normal text-muted">(Optional — {templates.length} available)</span>
                  </label>
                  <select
                    id="case-draft-template"
                    value={selectedTemplateId}
                    onChange={(e) => {
                      const nextId = e.target.value;
                      const prevTpl = templates.find((t) => t.doc_id === selectedTemplateId);
                      const nextTpl = templates.find((t) => t.doc_id === nextId);
                      setSelectedTemplateId(nextId);
                      if (!nextTpl) return;
                      const curTitle = getValues("title").trim();
                      if (!curTitle || curTitle === prevTpl?.title) {
                        setValue("title", nextTpl.title, { shouldDirty: true });
                      }
                      const curType = getValues("caseType")?.trim() || "";
                      if (!curType || curType === (prevTpl?.citation_or_number || prevTpl?.sub_category || "")) {
                        setValue("caseType", nextTpl.citation_or_number || nextTpl.sub_category || "", { shouldDirty: true });
                      }
                      const curDesc = getValues("description")?.trim() || "";
                      if (!curDesc || curDesc === (prevTpl?.excerpt || "")) {
                        setValue("description", nextTpl.excerpt || "", { shouldDirty: true });
                      }
                    }}
                    className="w-full rounded-[4px] border border-line bg-paper px-3 py-2 text-[13px] text-ink outline-none transition focus:border-brass focus:ring-1 focus:ring-brass"
                  >
                    <option value="">Blank case workspace (no template)</option>
                    {templates.map((tpl) => (
                      <option key={tpl.doc_id} value={tpl.doc_id}>
                        [{tpl.sub_category || "Legal Draft"}] {tpl.title}
                      </option>
                    ))}
                  </select>
                  {selectedTemplateId && (
                    <label className="flex items-center gap-2 pt-1 text-[12.5px] text-muted">
                      <input
                        type="checkbox"
                        checked={openInEditor}
                        onChange={(e) => setOpenInEditor(e.target.checked)}
                        className="h-3.5 w-3.5 rounded border-line accent-brass"
                      />
                      Open Drafting Studio with this template after creating the case
                    </label>
                  )}
                </div>
              )}
              <FormField
                label="Case title *"
                placeholder="Enter a title for this case"
                error={errors.title?.message}
                required
                autoFocus
                {...register("title")}
              />
              <TextareaField
                label="Description"
                optionalLabel="Optional"
                placeholder="Add a brief description of the matter, if needed."
                error={errors.description?.message}
                rows={6}
                {...register("description")}
              />
            </FormSection>

            <FormSection number="02" title="Additional information" description="Add only information already known for this matter.">
              <div className="grid gap-5 sm:grid-cols-2">
                <FormField
                  label="Case number"
                  optionalLabel="Optional"
                  placeholder="Enter the case number exactly as recorded"
                  error={errors.caseNumber?.message}
                  {...register("caseNumber")}
                />
                <FormField
                  label="Court or forum"
                  optionalLabel="Optional"
                  placeholder="Enter the court or forum, if known"
                  error={errors.court?.message}
                  {...register("court")}
                />
              </div>
              <FormField
                label="Case type"
                optionalLabel="Optional"
                placeholder="Enter the case type, if known"
                error={errors.caseType?.message}
                {...register("caseType")}
              />
              <div className="grid gap-5 sm:grid-cols-2">
                <FormField
                  label="Petitioner or applicant"
                  optionalLabel="Optional"
                  placeholder="Enter a name, if known"
                  error={errors.petitioner?.message}
                  {...register("petitioner")}
                />
                <FormField
                  label="Respondent or opposite party"
                  optionalLabel="Optional"
                  placeholder="Enter a name, if known"
                  error={errors.respondent?.message}
                  {...register("respondent")}
                />
              </div>
            </FormSection>

            <FormSection number="03" title="Privacy" description="Choose the confidentiality mode for this case workspace.">
              <div className="grid gap-3 sm:grid-cols-2">
                <button
                  type="button"
                  onClick={() => setPrivacyMode("private")}
                  aria-pressed={privacyMode === "private"}
                  className={`flex flex-col items-start gap-2 rounded-[4px] border p-4 text-left transition ${
                    privacyMode === "private"
                      ? "border-brass bg-ivory shadow-sm"
                      : "border-line bg-paper hover:border-brass/50"
                  }`}
                >
                  <div className="flex w-full items-center justify-between gap-2">
                    <LockKeyhole className="h-4 w-4 shrink-0 text-walnut" aria-hidden />
                    <PrivacyBadge level="private" />
                  </div>
                  <p className="text-[13px] font-semibold text-ink">Confidential / Local Only</p>
                  <p className="text-[12px] leading-relaxed text-muted">
                    Case documents remain strictly within your authorized workspace. External web research (Tavily) is disabled.
                  </p>
                </button>

                <button
                  type="button"
                  onClick={() => setPrivacyMode("public")}
                  aria-pressed={privacyMode === "public"}
                  className={`flex flex-col items-start gap-2 rounded-[4px] border p-4 text-left transition ${
                    privacyMode === "public"
                      ? "border-brass bg-ivory shadow-sm"
                      : "border-line bg-paper hover:border-brass/50"
                  }`}
                >
                  <div className="flex w-full items-center justify-between gap-2">
                    <Globe className="h-4 w-4 shrink-0 text-navy" aria-hidden />
                    <PrivacyBadge level="public" />
                  </div>
                  <p className="text-[13px] font-semibold text-ink">Open Research Mode</p>
                  <p className="text-[12px] leading-relaxed text-muted">
                    Enables live Tavily internet research and external statutory/precedent lookup alongside case documents.
                  </p>
                </button>
              </div>
            </FormSection>
          </fieldset>

          <div className="flex flex-col-reverse gap-3 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-end">
            <Button type="button" variant="ghost" onClick={leaveForCases} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button type="submit" loading={isSubmitting}>
              {isSubmitting ? "Creating case…" : "Create case"}
            </Button>
          </div>
        </form>
      </div>

      {confirmLeave && (
        <div className="lc-backdrop fixed inset-0 z-[80] grid place-items-center bg-walnut-deep/45 px-5" role="presentation">
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="unsaved-title"
            aria-describedby="unsaved-description"
            onKeyDown={(event) => {
              if (event.key === "Escape") setConfirmLeave(false);
            }}
            className="lc-dialog w-full max-w-md rounded-[4px] border border-line bg-paper p-6 shadow-paper-lg"
          >
            <p className="eyebrow">Unsaved case</p>
            <h2 id="unsaved-title" className="mt-2 font-serif text-[1.55rem] font-medium text-ink">Leave without creating this case?</h2>
            <p id="unsaved-description" className="mt-2 text-[13.5px] leading-relaxed text-muted">The information entered on this page will be discarded.</p>
            <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
              <Button type="button" variant="secondary" onClick={() => setConfirmLeave(false)} autoFocus>
                Keep editing
              </Button>
              <Button
                type="button"
                variant="destructive"
                onClick={() => {
                  allowNavigation.current = true;
                  setConfirmLeave(false);
                  navigate("/cases");
                }}
              >
                Leave page
              </Button>
            </div>
          </div>
        </div>
      )}
    </ContentContainer>
  );
}