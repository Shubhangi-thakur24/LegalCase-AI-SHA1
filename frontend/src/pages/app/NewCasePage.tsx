import { useCallback, useEffect, useRef, useState } from "react";
import { useBlocker, useNavigate, type BlockerFunction } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowLeft, LockKeyhole } from "lucide-react";
import { casesApi } from "@/api/cases";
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

  const {
    register,
    handleSubmit,
    setError,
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

  const shouldBlock = useCallback<BlockerFunction>(
    ({ currentLocation, nextLocation }) =>
      isDirty
      && !isSubmitting
      && !allowNavigation.current
      && currentLocation.pathname !== nextLocation.pathname,
    [isDirty, isSubmitting]
  );
  const blocker = useBlocker(shouldBlock);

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
        privacy: "private",
        parties: [
          { role: "Petitioner", name: values.petitioner ?? "" },
          { role: "Respondent", name: values.respondent ?? "" },
        ],
      });

      allowNavigation.current = true;
      navigate(`/cases/${encodeURIComponent(created.id)}`, { replace: true });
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

  const leaveForCases = () => navigate("/cases");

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

            <FormSection number="03" title="Privacy" description="This case is created as a private workspace.">
              <div className="flex items-start gap-4 border-l-2 border-brass/55 py-1 pl-4">
                <LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-walnut" aria-hidden />
                <div>
                  <PrivacyBadge level="private" />
                  <p className="mt-2 max-w-xl text-[13px] leading-relaxed text-muted">
                    Your case and uploaded documents are available only to users authorized by the application&apos;s access controls.
                  </p>
                </div>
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

      {blocker.state === "blocked" && (
        <div className="fixed inset-0 z-[80] grid place-items-center bg-walnut-deep/45 px-5" role="presentation">
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="unsaved-title"
            aria-describedby="unsaved-description"
            onKeyDown={(event) => {
              if (event.key === "Escape") blocker.reset();
            }}
            className="w-full max-w-md rounded-[4px] border border-line bg-paper p-6 shadow-paper-lg"
          >
            <p className="eyebrow">Unsaved case</p>
            <h2 id="unsaved-title" className="mt-2 font-serif text-[1.55rem] font-medium text-ink">Leave without creating this case?</h2>
            <p id="unsaved-description" className="mt-2 text-[13.5px] leading-relaxed text-muted">The information entered on this page will be discarded.</p>
            <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
              <Button type="button" variant="secondary" onClick={() => blocker.reset()} autoFocus>
                Keep editing
              </Button>
              <Button
                type="button"
                variant="destructive"
                onClick={() => {
                  allowNavigation.current = true;
                  blocker.proceed();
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