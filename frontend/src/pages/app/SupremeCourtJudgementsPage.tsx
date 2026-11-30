import { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { researchApi } from "@/api/research";
import { casesApi } from "@/api/cases";
import { legalSourcesApi } from "@/api/legalSources";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/utils/cn";
import { formatDate } from "@/utils/format";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { SelectField } from "@/components/ui/Fields";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";
import { PrivacyBadge } from "@/components/legal/Badges";
import { describeError } from "@/api/client";
import { LegalDocumentReaderDrawer, type ReadableLegalAuthority } from "@/components/research/LegalDocumentReaderDrawer";

const COURTS = [
  { value: "", label: "All courts" },
  { value: "Supreme Court of India", label: "Supreme Court of India" },
  { value: "High Court", label: "High Courts" },
];

const TYPES = [
  { value: "", label: "All judgments" },
  { value: "judgment", label: "Judgments" },
  { value: "court_order", label: "Court orders" },
];

const LANGUAGES = [
  { value: "", label: "Any language" },
  { value: "en", label: "English" },
  { value: "hi", label: "\u0939\u093f\u0928\u094d\u0926\u093f" },
];

function sourceBadge(source?: string) {
  if (!source) return null;
  return (
    <span className="inline-flex items-center gap-1 rounded bg-line px-2 py-0.5 text-[10px] font-semibold text-muted">
      {source}
    </span>
  );
}

function OfficialLinks() {
  return (
    <section className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <article className="border rounded p-5">
        <div className="flex items-center gap-2 mb-3">
          <ExternalLink className="h-5 w-5 shrink-0 text-brass" aria-hidden />
          <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-brass">Official portal</span>
        </div>
        <h3 className="font-serif text-[16px] leading-tight text-ink mb-2">Supreme Court of India</h3>
        <p className="text-[12px] leading-relaxed text-muted mb-4">
          Official Supreme Court of India website. Judgments, daily orders, cause lists and case status. Search forms are protected by CAPTCHA — open the portal to browse and download.
        </p>
        <a
          href="https://www.sci.gov.in/judgements-case-no/"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 btn-primary min-h-[40px] !px-4 !py-2 !text-[12px]"
        >
          Open judgments search <span className="text-[10px]">→</span>
        </a>
        <p className="mt-3 text-[11px] text-muted">sci.gov.in/judgements-case-no/</p>
      </article>

      <article className="border rounded p-5">
        <div className="flex items-center gap-2 mb-3">
          <ExternalLink className="h-5 w-5 shrink-0 text-brass" aria-hidden />
          <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-brass">Official repository</span>
        </div>
        <h3 className="font-serif text-[16px] leading-tight text-ink mb-2">eSCR \u2014 Supreme Court Reports</h3>
        <p className="text-[12px] leading-relaxed text-muted mb-4">
          Electronic Supreme Court Reports repository. Full-text judgments and orders of the Supreme Court and High Courts. Search is protected by CAPTCHA — open the portal to read and download PDFs.
        </p>
        <a
          href="https://scr.sci.gov.in/scrsearch/"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 btn-primary min-h-[40px] !px-4 !py-2 !text-[12px]"
        >
          Open eSCR search <span className="text-[10px]">→</span>
        </a>
        <p className="mt-3 text-[11px] text-muted">scr.sci.gov.in/scrsearch/</p>
      </article>

      <article className="border rounded p-5">
        <div className="flex items-center gap-2 mb-3">
          <ExternalLink className="h-5 w-5 shrink-0 text-brass" aria-hidden />
          <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-brass">eCourts portal</span>
        </div>
        <h3 className="font-serif text-[16px] leading-tight text-ink mb-2">eCourts India Services</h3>
        <p className="text-[12px] leading-relaxed text-muted mb-4">
          National eCourts portal: case status, cause lists and order requests. Some services require a registered litigant account. Open the portal to track cases and request order copies.
        </p>
        <a
          href="https://services.ecourts.gov.in/ecourtindia_v6/"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 btn-primary min-h-[40px] !px-4 !py-2 !text-[12px]"
        >
          Open eCourts portal <span className="text-[10px]">→</span>
        </a>
        <p className="mt-3 text-[11px] text-muted">services.ecourts.gov.in</p>
      </article>
    </section>
  );
}

function ResearchResults() {
  const [query, setQuery] = useState("");
  const [court, setCourt] = useState("");
  const [type, setType] = useState("");
  const [language, setLanguage] = useState("");
  const [importing, setImporting] = useState<Record<string, boolean>>({});

  const [cases, setCases] = useState<Array<{ id: string; title: string }>>([]);
  const [selectedCaseId, setSelectedCaseId] = useState("");
  const [activeReaderItem, setActiveReaderItem] = useState<ReadableLegalAuthority | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const page = await casesApi.list({ pageSize: 100 });
        if (!cancelled) setCases(page.items.map(({ id, title }) => ({ id, title })));
      } catch {
        // non-fatal; import requires a case
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const results = useResource(
    (signal) =>
      researchApi.search({
        q: query,
        type,
        language,
        signal,
      }),
    [query, court, type, language],
    {
      enabled: query.trim().length > 0,
      subject: "supreme court judgments",
      revalidateOnFocus: false,
    }
  );

  async function doImport(result: any) {
    if (!selectedCaseId) return;
    const docId = result.sourceDocumentId || result.source_document_id || result.id;
    const srcType = result.type || result.source_type;
    const srcId = result.sourceId || (docId && docId.includes(":") ? docId.split(":")[0] : "ecourtsindia_cases");
    const rawDocId = docId && docId.includes(":") ? docId.split(":").slice(1).join(":") : docId;
    const key = result.id || docId;
    setImporting((prev) => ({ ...prev, [key]: true }));
    try {
      const imp = await legalSourcesApi.importDocument(
        selectedCaseId,
        srcId,
        rawDocId,
        result.title,
        srcType
      );
      if (imp.documentId) {
        alert(`Imported “${imp.sourceDocumentTitle || result.title}”. Open the case Documents page to view and process.`);
      }
    } catch (error) {
      alert(describeError(error, "import").detail);
    } finally {
      setImporting((prev) => ({ ...prev, [key]: false }));
    }
  }

  return (
    <section className="mt-8">
      <PageHeader
        eyebrow="Supreme Court judgments"
        title="Find and import Supreme Court judgments."
        description="Search live court records, open official portals to read and download judgments, and import a judgment into a case so its PDF text can be extracted."
        meta={<PrivacyBadge level="public" />}
      />

      <OfficialLinks />

      <form
        role="search"
        onSubmit={(event) => { event.preventDefault(); }}
        className="paper-sheet mt-8 p-4 sm:p-5"
      >
        <p className="text-[10px] font-semibold tracking-[0.16em] text-muted">SEARCH COURT RECORDS</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-4 items-end">
          <div>
            <label className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted block mb-2">Case name or keyword</label>
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="e.g. Kesavananda Bharati, Article 370, Shayara Bano"
              className="h-12 w-full border border-line rounded bg-paper px-3 py-2 text-[15px] text-ink outline-none focus:border-kd-coffee-brown focus:ring-1 focus:ring-kd-coffee-brown"
            />
          </div>
          <SelectField label="Court" labelHidden name="court" value={court} onChange={(event) => setCourt(event.target.value)} options={COURTS} />
          <SelectField label="Type" labelHidden name="type" value={type} onChange={(event) => setType(event.target.value)} options={TYPES} />
          <SelectField label="Language" labelHidden name="language" value={language} onChange={(event) => setLanguage(event.target.value)} options={LANGUAGES} />
        </div>
        <div className="mt-4">
          <Button type="submit" size="sm" disabled={!query.trim()}>
            Search court records
          </Button>
        </div>
      </form>

      <div className="mt-8">
        <ResourceBoundary
          resource={results}
          loadingLabel="Searching court records"
          loading={<LegalObjectLoader label="Searching court records" detail="Querying registered legal sources." />}
          isEmpty={(items) => items.length === 0}
          empty={
            <EmptyState
              className="mt-4"
              title="No judgments matched"
              description="Try a case name, keyword, or court citation. Results come from registered legal sources."
            />
          }
        >
          {(items) => (
            <>
              <p className="mb-3 text-[12px] text-muted">
                {items.length} {items.length === 1 ? "judgment" : "judgments"} found
              </p>
              <div className="divide-y divide-line border-t border-line rounded">
                {items.map((item) => (
                  <article key={item.id} className="p-4 border-b border-line last:border-0">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 mb-1.5">
                          {item.source && sourceBadge(item.source)}
                          <span className="text-[10px] font-semibold text-muted">{item.type}</span>
                        </div>
                        <h3 className="font-serif text-[16px] leading-snug text-ink mb-1">
                          <button
                            type="button"
                            onClick={() =>
                              setActiveReaderItem({
                                id: item.id,
                                title: item.title,
                                full_text: item.full_text || null,
                                excerpt: item.excerpt,
                                official_reference_url: item.official_reference_url || item.url || undefined,
                                authority_type: "supreme_court",
                                old_law_mapping: item.old_law_mapping,
                                court: item.court,
                                citation: item.citation,
                                date: item.date,
                                language: item.language,
                              })
                            }
                            className="text-left transition-colors hover:text-brass underline-offset-2 hover:underline"
                          >
                            {item.title}
                          </button>
                        </h3>
                        <p className="text-[12px] text-muted mb-2">
                          {[item.court, item.date ? formatDate(item.date) : null, item.citation].filter(Boolean).join(" \u00b7 ")}
                          {item.url && (
                            <>
                              {" · "}
                              <a
                                href={item.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-[11px] underline text-muted hover:text-ink"
                              >
                                Official Reference ↗
                              </a>
                            </>
                          )}
                        </p>
                        {item.excerpt && (
                          <p className={cn("mt-2 max-w-2xl font-serif text-[14px] italic leading-relaxed text-ink/80", item.language === "hi" && "font-devanagari not-italic")}>
                            \u201c{item.excerpt}\u201d
                          </p>
                        )}
                      </div>
                      <div className="text-right">
                        <Button
                          size="sm"
                          disabled={!selectedCaseId || importing[item.id]}
                          onClick={() => void doImport(item)}
                        >
                          {importing[item.id] ? "Importing\u2026" : "Import to case"}
                        </Button>
                        <p className="mt-1 text-[10px] text-muted">
                          Import extracts PDF text into your case.
                        </p>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            </>
          )}
        </ResourceBoundary>
      </div>

      <section className="mt-8 paper-sheet p-4 sm:p-5 border rounded">
        <p className="text-[10px] font-semibold tracking-[0.16em] text-muted">IMPORT TO CASE</p>
        <div className="mt-3 flex flex-col sm:flex-row sm:items-center gap-3">
          <label className="text-sm text-muted shrink-0">Case:</label>
          <select
            value={selectedCaseId}
            onChange={(event) => setSelectedCaseId(event.target.value)}
            className="border border-line bg-paper px-3 py-1.5 text-sm flex-1 sm:w-64"
          >
            <option value="">\u2014 select a case \u2014</option>
            {cases.map((c) => (
              <option key={c.id} value={c.id}>{c.title}</option>
            ))}
          </select>
          {!selectedCaseId && (
            <span className="text-[11.5px] text-muted">Select a case to enable import.</span>
          )}
        </div>
        <p className="mt-3 text-[12px] text-muted">
          Imported judgments are stored as documents in your case. Open the case\u2019s Documents page and select Process to extract text from the PDF using the document service.
        </p>
      </section>

      <LegalDocumentReaderDrawer
        caseId={selectedCaseId || undefined}
        authority={activeReaderItem}
        onClose={() => setActiveReaderItem(null)}
      />
    </section>
  );
}

export default function SupremeCourtJudgementsPage() {
  return <ContentContainer><ResearchResults /></ContentContainer>;
}

