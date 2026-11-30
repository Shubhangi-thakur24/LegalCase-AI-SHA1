/**
 * Client-Side Hindi Legal Document Processor (Devanagari NLP)
 * Extracts legal entities, predicts BNS sections, and classifies Hindi legal documents.
 */

import { lookupStatuteCrosswalk } from "./statutoryCrosswalk";

export interface HindiExtractedEntity {
  label: string;
  value: string;
  category: "section" | "court" | "police_station" | "party" | "date";
  bnsEquivalent?: string;
}

export interface HindiDocumentAnalysis {
  isHindi: boolean;
  documentType: string;
  documentTypeHindi: string;
  entities: HindiExtractedEntity[];
  predictedSections: Array<{ original: string; bns: string; title: string }>;
  timelineDates: string[];
}

export function isDevanagari(text: string): boolean {
  const devanagariCount = (text.match(/[\u0900-\u097F]/g) || []).length;
  return devanagariCount >= 15;
}

export function classifyHindiDocType(text: string): { type: string; hindi: string } {
  const t = text.toLowerCase();
  if (t.includes("जमानत") || t.includes("धारा 482") || t.includes("धारा 438")) {
    return { type: "BAIL_APPLICATION", hindi: "जमानत प्रार्थना पत्र (Bail Application)" };
  }
  if (t.includes("प्रथम सूचना") || t.includes("प्राथमिकी") || t.includes("अपराध संख्या") || t.includes("एफआईआर")) {
    return { type: "FIRST_INFORMATION_REPORT", hindi: "प्रथम सूचना रिपोर्ट (FIR)" };
  }
  if (t.includes("आरोप पत्र") || t.includes("चालान")) {
    return { type: "CHARGE_SHEET", hindi: "आरोप पत्र (Charge Sheet)" };
  }
  if (t.includes("रिट") || t.includes("अनुच्छेद 226") || t.includes("अनुच्छेद 32")) {
    return { type: "WRIT_PETITION", hindi: "रिट याचिका (Writ Petition)" };
  }
  if (t.includes("लिखित कथन") || t.includes("जवाब दावा")) {
    return { type: "WRITTEN_STATEMENT", hindi: "लिखित कथन (Written Statement)" };
  }
  if (t.includes("आदेश") || t.includes("निर्णय")) {
    return { type: "JUDGMENT_ORDER", hindi: "न्यायिक आदेश / निर्णय (Court Order)" };
  }
  return { type: "LEGAL_PETITION", hindi: "विधिक दस्तावेज (Legal Document)" };
}

export function analyzeHindiLegalText(text: string): HindiDocumentAnalysis {
  const isHindi = isDevanagari(text);
  const docType = classifyHindiDocType(text);
  const entities: HindiExtractedEntity[] = [];
  const predictedSections: Array<{ original: string; bns: string; title: string }> = [];

  // Police Station (थाना)
  const thanaMatch = text.match(/थाना[:\s]+([^\n,।]+)/i);
  if (thanaMatch) {
    entities.push({
      label: "थाना (Police Station)",
      value: thanaMatch[1].trim(),
      category: "police_station",
    });
  }

  // Parties
  const complainantMatch = text.match(/(?:प्रार्थी|वादी|आवेदक)[:\s]+([^\n,।]+)/i);
  if (complainantMatch) {
    entities.push({
      label: "वादी / प्रार्थी (Complainant)",
      value: complainantMatch[1].trim(),
      category: "party",
    });
  }

  const accusedMatch = text.match(/(?:अभियुक्त|आरोपी|प्रतिवादी)[:\s]+([^\n,।]+)/i);
  if (accusedMatch) {
    entities.push({
      label: "अभियुक्त / आरोपी (Accused)",
      value: accusedMatch[1].trim(),
      category: "party",
    });
  }

  // Dates
  const dateMatches = text.match(/\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b/g) || [];
  const uniqueDates = Array.from(new Set(dateMatches));
  uniqueDates.forEach((d) => {
    entities.push({
      label: "तारीख (Date)",
      value: d,
      category: "date",
    });
  });

  // Sections (धारा)
  const sectionMatches = text.match(/धारा\s+([0-9A-Za-z()]+(?:[,\s]+[0-9A-Za-z()]+)*)/g) || [];
  const sectionNums = new Set<string>();

  sectionMatches.forEach((match) => {
    const nums = match.match(/\b\d+[A-Za-z]*(?:\(\d+\))?\b/g) || [];
    nums.forEach((n) => sectionNums.add(n));
  });

  sectionNums.forEach((num) => {
    const crosswalk = lookupStatuteCrosswalk("IPC", num) || lookupStatuteCrosswalk("CrPC", num);
    const bnsStr = crosswalk ? `${crosswalk.targetStatute} §${crosswalk.targetSection}` : undefined;

    entities.push({
      label: `धारा ${num}`,
      value: num,
      category: "section",
      bnsEquivalent: bnsStr,
    });

    if (crosswalk) {
      predictedSections.push({
        original: `${crosswalk.sourceStatute} §${num}`,
        bns: `${crosswalk.targetStatute} §${crosswalk.targetSection}`,
        title: crosswalk.titleHi || crosswalk.titleEn,
      });
    }
  });

  return {
    isHindi,
    documentType: docType.type,
    documentTypeHindi: docType.hindi,
    entities,
    predictedSections,
    timelineDates: uniqueDates,
  };
}
