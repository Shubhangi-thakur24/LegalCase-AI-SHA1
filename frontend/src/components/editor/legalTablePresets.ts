import type { MarginPreset, PageMarginsMm, PageNumberFormat, PageSettings, PageSizePreset } from "@/api/legalEditor";

export const MM_TO_PX = 96 / 25.4;

export const PAGE_SIZE_DIMENSIONS_MM: Record<Exclude<PageSizePreset, "Custom">, { width: number; height: number; label: string }> = {
  A4: { width: 210, height: 297, label: "A4 (210 × 297 mm)" },
  Letter: { width: 215.9, height: 279.4, label: "Letter (8.5 × 11 in)" },
  Legal: { width: 215.9, height: 355.6, label: "Legal (8.5 × 14 in)" },
};

export const MARGIN_PRESETS_MM: Record<Exclude<MarginPreset, "custom">, { margins: PageMarginsMm; label: string }> = {
  normal: { label: "Normal (25.4 mm)", margins: { top: 25.4, bottom: 25.4, left: 25.4, right: 25.4 } },
  narrow: { label: "Narrow (12.7 mm)", margins: { top: 12.7, bottom: 12.7, left: 12.7, right: 12.7 } },
  moderate: { label: "Moderate (25.4 × 19.1 mm)", margins: { top: 25.4, bottom: 25.4, left: 19.05, right: 19.05 } },
  wide: { label: "Wide (25.4 × 50.8 mm)", margins: { top: 25.4, bottom: 25.4, left: 50.8, right: 50.8 } },
  court_filing: { label: "Indian Court Filing (Left 44 mm)", margins: { top: 38, bottom: 38, left: 44, right: 25.4 } },
};

export function resolvePageDimensionsPx(settings: PageSettings) {
  const preset = settings.size !== "Custom" ? PAGE_SIZE_DIMENSIONS_MM[settings.size] : null;
  let wMm = preset ? preset.width : Number(settings.widthMm || 210);
  let hMm = preset ? preset.height : Number(settings.heightMm || 297);
  if (settings.orientation === "landscape" && wMm < hMm) {
    [wMm, hMm] = [hMm, wMm];
  } else if (settings.orientation === "portrait" && wMm > hMm) {
    [wMm, hMm] = [hMm, wMm];
  }
  const m = settings.marginsMm || MARGIN_PRESETS_MM.normal.margins;
  return {
    pageWidthPx: Math.round(wMm * MM_TO_PX),
    pageHeightPx: Math.round(hMm * MM_TO_PX),
    marginTopPx: Math.round(m.top * MM_TO_PX),
    marginBottomPx: Math.round(m.bottom * MM_TO_PX),
    marginLeftPx: Math.round(m.left * MM_TO_PX),
    marginRightPx: Math.round(m.right * MM_TO_PX),
  };
}

export function formatPageNumber(num: number, format: PageNumberFormat): string {
  const safe = Math.max(1, num);
  if (format === "roman_lower" || format === "roman_upper") {
    const vals = [1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1];
    const syms = ["M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"];
    let n = safe;
    let out = "";
    for (let i = 0; i < vals.length; i++) {
      while (n >= vals[i]) {
        out += syms[i];
        n -= vals[i];
      }
    }
    return format === "roman_lower" ? out.toLowerCase() : out;
  }
  return String(safe);
}

export const SPECIAL_CHARACTERS = [
  "§", "¶", "©", "®", "™", "—", "–", "₹", "°", "•", "†", "‡", "“", "”", "‘", "’", "≤", "≥", "≠", "½", "¼", "¾", "×", "÷",
];

export interface LegalTablePreset {
  id: string;
  label: string;
  description: string;
  headers: string[];
  rows: string[][];
}

export const LEGAL_TABLE_PRESETS: LegalTablePreset[] = [
  {
    id: "case_details",
    label: "Case Details",
    description: "Court, Case No., Filing Date & Bench summary",
    headers: ["Particulars", "Details"],
    rows: [
      ["Court / Tribunal", ""],
      ["Case Type & Number", ""],
      ["Filing Date", ""],
      ["Applicable Statutes", ""],
      ["Next Hearing / Stage", ""],
    ],
  },
  {
    id: "parties_advocates",
    label: "Parties and Advocates",
    description: "Petitioners, Respondents & Counsel on Record",
    headers: ["Party Role", "Name & Address", "Advocate / Enrolment No."],
    rows: [
      ["Petitioner / Applicant", "", ""],
      ["Respondent / Opposite Party", "", ""],
    ],
  },
  {
    id: "chronology",
    label: "Chronology of Events",
    description: "Date-wise sequence of material events",
    headers: ["Date", "Event / Material Particulars", "Page / Annexure"],
    rows: [
      ["", "", ""],
      ["", "", ""],
      ["", "", ""],
    ],
  },
  {
    id: "list_of_documents",
    label: "List of Documents",
    description: "Formal court index of filed documents",
    headers: ["S. No.", "Description of Document", "Date", "Page No."],
    rows: [
      ["1.", "", "", ""],
      ["2.", "", "", ""],
      ["3.", "", "", ""],
    ],
  },
  {
    id: "evidence_index",
    label: "Evidence Index",
    description: "Exhibits, witness statements & evidentiary relevance",
    headers: ["Exhibit Mark", "Document / Witness", "Proved Fact / Relevance", "Status"],
    rows: [
      ["Ex. P-1", "", "", ""],
      ["Ex. P-2", "", "", ""],
    ],
  },
  {
    id: "legal_issues",
    label: "Legal Issues & Arguments",
    description: "Issues framed, statutory basis & precedents",
    headers: ["Issue No.", "Question of Law / Fact", "Supporting Authority", "Submission"],
    rows: [
      ["Issue 1", "", "", ""],
      ["Issue 2", "", "", ""],
    ],
  },
];

export function buildPresetTableNode(preset: LegalTablePreset) {
  const headerRow = {
    type: "tableRow",
    content: preset.headers.map((text) => ({
      type: "tableHeader",
      content: [{ type: "paragraph", content: [{ type: "text", text }] }],
    })),
  };
  const bodyRows = preset.rows.map((row) => ({
    type: "tableRow",
    content: row.map((cellText) => ({
      type: "tableCell",
      content: [{ type: "paragraph", content: cellText ? [{ type: "text", text: cellText }] : [] }],
    })),
  }));
  return {
    type: "table",
    content: [headerRow, ...bodyRows],
  };
}
