import type { DocumentDetail } from "@/api/types";
import { titleCase } from "@/utils/format";
import { ProcessingStatus } from "@/components/legal/Badges";
import { SectionTitle } from "@/components/layout/PageHeader";

const SAFE_METADATA: { key: string; label: string }[] = [
  { key: "mimeType", label: "MIME type" },
  { key: "processingStage", label: "Current stage" },
  { key: "extractionSource", label: "Text source" },
  { key: "ocrStatus", label: "OCR" },
  { key: "ocrConfidence", label: "OCR confidence" },
  { key: "detectedLanguage", label: "Detected language" },
  { key: "languageConfidence", label: "Language confidence" },
  { key: "normalizationStatus", label: "Bilingual normalization" },
];

function metadataValue(value: unknown) {
  if (typeof value === "string" && value.trim()) return value;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return null;
}

/** Displays only known, user-safe processing metadata that the backend returned. */
export function DocumentProcessingDetails({ document }: { document: DocumentDetail }) {
  const metadata = document.metadata ?? {};
  const rows = SAFE_METADATA.flatMap(({ key, label }) => {
    const value = metadataValue(metadata[key]);
    return value ? [{ key, label, value }] : [];
  });

  return (
    <section aria-labelledby="processing-details-heading">
      <SectionTitle title={<span id="processing-details-heading">Processing</span>} description="States reported by the document service." />
      <dl className="mt-3 divide-y divide-line-soft">
        <div className="flex items-center justify-between gap-4 py-2.5">
          <dt className="text-[12.5px] text-muted">Document status</dt>
          <dd><ProcessingStatus status={document.status} /></dd>
        </div>
        {rows.map((row) => (
          <div key={row.key} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] items-baseline gap-4 py-2.5 text-[12.5px]">
            <dt className="text-muted">{row.label}</dt>
            <dd className="break-words text-right text-ink">{row.key.endsWith("Status") || row.key === "processingStage" ? titleCase(row.value) : row.value}</dd>
          </div>
        ))}
      </dl>
      {rows.length === 0 && (
        <p className="mt-3 text-[12.5px] leading-relaxed text-muted">
          Detailed OCR, extraction-source and normalization metadata are not available for this document.
        </p>
      )}
    </section>
  );
}