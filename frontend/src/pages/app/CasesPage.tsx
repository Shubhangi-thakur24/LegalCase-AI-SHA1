import { useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { Search, X } from "lucide-react";
import { casesApi } from "@/api/cases";
import { dataServiceConnected } from "@/api/client";
import type { CaseStatusValue } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { SelectField } from "@/components/ui/Fields";
import { EmptyState, NotConnectedState, ResourceBoundary } from "@/components/ui/States";
import { CasesLoading } from "@/components/cases/CasesLoading";
import { CasesWorkspaceList } from "@/components/cases/CasesWorkspaceList";
import { CreateCaseCard } from "@/components/cases/CreateCaseCard";
import { useLanguage } from "@/services/preferences";

const CASE_STATUSES: CaseStatusValue[] = ["active", "draft", "under_review", "closed", "archived"];
const PAGE_SIZE = 20;

function isCaseStatus(value: string): value is CaseStatusValue {
  return CASE_STATUSES.includes(value as CaseStatusValue);
}

export default function CasesPage() {
  const [appLang] = useLanguage();
  const hindi = appLang === "hi";
  const STATUS_OPTIONS = [
    { value: "", label: hindi ? "सभी स्थितियाँ" : "All statuses" },
    { value: "active", label: hindi ? "सक्रिय" : "Active" },
    { value: "draft", label: hindi ? "प्रारूप" : "Draft" },
    { value: "under_review", label: hindi ? "समीक्षाधीन" : "Under review" },
    { value: "closed", label: hindi ? "निस्तारित" : "Closed" },
    { value: "archived", label: hindi ? "अभिलेखित" : "Archived" },
  ];
  const [params, setParams] = useSearchParams();
  const query = params.get("q")?.trim() ?? "";
  const rawStatus = params.get("status") ?? "";
  const status: CaseStatusValue | "" = isCaseStatus(rawStatus) ? rawStatus : "";
  const rawPage = Number(params.get("page") ?? "1");
  const page = Number.isInteger(rawPage) && rawPage > 0 ? rawPage : 1;
  const [draft, setDraft] = useState(query);

  useEffect(() => setDraft(query), [query]);

  /* Invalid hand-edited query values are removed instead of reaching the API. */
  useEffect(() => {
    if ((!rawStatus || isCaseStatus(rawStatus)) && rawPage === page) return;
    const clean = new URLSearchParams(params);
    if (rawStatus && !isCaseStatus(rawStatus)) clean.delete("status");
    if (rawPage !== page) clean.delete("page");
    setParams(clean, { replace: true });
  }, [page, params, rawPage, rawStatus, setParams]);

  const resource = useResource(
    (signal) => casesApi.list({
      q: query || undefined,
      status,
      page,
      pageSize: PAGE_SIZE,
      signal,
    }),
    [query, status, page],
    { enabled: dataServiceConnected, subject: "your cases" }
  );

  const totalPages = resource.status === "success"
    ? Math.max(1, Math.ceil(resource.data.total / (resource.data.pageSize || PAGE_SIZE)))
    : 1;

  /* If deletion makes the current page disappear, return to the last real page. */
  useEffect(() => {
    if (resource.status !== "success" || resource.data.total === 0 || page <= totalPages) return;
    const next = new URLSearchParams(params);
    next.set("page", String(totalPages));
    setParams(next, { replace: true });
  }, [page, params, resource, setParams, totalPages]);

  const updateParams = (updates: Record<string, string>, options: { keepPage?: boolean } = {}) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(updates)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!options.keepPage) next.delete("page");
    setParams(next);
  };

  const submitSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    updateParams({ q: draft.trim() });
  };

  const clearFilters = () => {
    setDraft("");
    setParams({});
  };

  const filtered = Boolean(query || status);
  const initialLoading = dataServiceConnected && resource.status === "loading" && resource.data === undefined;

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={hindi ? "वाद कार्यक्षेत्र" : "Case workspace"}
        title={hindi ? "वाद / मुकदमे" : "Cases"}
        description={hindi ? "सक्रिय विधिक प्रकरणों और निजी कार्यक्षेत्रों का प्रबंधन करें।" : "Manage active legal matters and private case workspaces."}
      />

      <div className="mt-6 max-w-2xl"><CreateCaseCard /></div>

      <form
        role="search"
        aria-label="Search and filter cases"
        onSubmit={submitSearch}
        className="mt-6 grid gap-3 sm:grid-cols-[minmax(0,1fr)_12rem_auto] sm:items-start"
      >
        <div className="relative min-w-0">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
          <input
            type="search"
            aria-label={hindi ? "वाद खोजें" : "Search cases"}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder={hindi ? "वाद खोजें…" : "Search cases…"}
            className="field-input !py-2.5 pl-11 pr-11 text-[14px]"
          />
          {draft && (
            <button
              type="button"
              aria-label="Clear case search"
              onClick={() => {
                setDraft("");
                if (query) updateParams({ q: "" });
              }}
              className="absolute right-1.5 top-1/2 grid h-9 w-9 -translate-y-1/2 place-items-center text-muted transition-colors hover:text-ink"
            >
              <X className="h-4 w-4" aria-hidden />
            </button>
          )}
        </div>

        <SelectField
          label="Case status"
          labelHidden
          name="status"
          value={status}
          onChange={(event) => updateParams({ status: event.target.value })}
          options={STATUS_OPTIONS}
        />

        <Button type="submit" variant="secondary" size="sm">
          {hindi ? "खोजें" : "Search"}
        </Button>
      </form>

      <div className="mt-7">
        {!dataServiceConnected ? (
          <NotConnectedState />
        ) : initialLoading ? (
          <CasesLoading />
        ) : (
          <ResourceBoundary
            resource={resource}
            loadingLabel={hindi ? "वाद लोड हो रहे हैं" : "Loading cases"}
            isEmpty={(data) => data.items.length === 0}
            empty={
              filtered ? (
                <EmptyState
                  title={hindi ? "कोई मिलता-जुलता वाद नहीं मिला" : "No cases match your search"}
                  description={hindi ? "अन्य शब्द आज़माएं या फ़िल्टर हटाएं।" : "Try a different search or clear the status filter."}
                  action={
                    <Button variant="secondary" size="sm" onClick={clearFilters}>
                      {hindi ? "खोज व फ़िल्टर हटाएं" : "Clear search and filters"}
                    </Button>
                  }
                />
              ) : (
                <EmptyState
                  title={hindi ? "आपका कार्यक्षेत्र तैयार है" : "Your workspace is ready"}
                  description={hindi ? "दस्तावेज़ व विधिक विश्लेषण शुरू करने के लिए ऊपर नया वाद बनाएं।" : "Use the Create a case card above to start organising documents and case-specific legal intelligence."}
                />
              )
            }
          >
            {(data) => (
              <>
                <div className="mb-3 flex flex-wrap items-center justify-between gap-3 text-[12px] text-muted">
                  <p aria-live="polite">
                    {hindi ? `कुल ${data.total} में से ${data.items.length} वाद दिख रहे हैं` : `Showing ${data.items.length} of ${data.total} ${data.total === 1 ? "case" : "cases"}`}
                  </p>
                  {filtered && (
                    <Button variant="ghost" size="sm" onClick={clearFilters}>
                      {hindi ? "फ़िल्टर हटाएं" : "Clear filters"}
                    </Button>
                  )}
                </div>

                <CasesWorkspaceList cases={data.items} />

                {totalPages > 1 && (
                  <nav aria-label="Case list pages" className="mt-6 flex items-center justify-between gap-4 border-t border-line pt-4">
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={page <= 1}
                      onClick={() => updateParams({ page: String(page - 1) }, { keepPage: true })}
                    >
                      {hindi ? "पिछला" : "Previous"}
                    </Button>
                    <p className="text-center text-[12.5px] text-muted" aria-live="polite">
                      {hindi ? `पृष्ठ ${page} / ${totalPages}` : `Page ${page} of ${totalPages}`}
                    </p>
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={page >= totalPages}
                      onClick={() => updateParams({ page: String(page + 1) }, { keepPage: true })}
                    >
                      {hindi ? "अगला" : "Next"}
                    </Button>
                  </nav>
                )}
              </>
            )}
          </ResourceBoundary>
        )}
      </div>
    </ContentContainer>
  );
}
