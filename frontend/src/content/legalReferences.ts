/**
 * Verbatim public legal text used ONLY to illustrate the interface on the
 * landing and authentication pages.
 *
 * This is not application data. Authenticated pages must never import it; they
 * render backend responses only. Every entry carries its source so nothing here
 * is presented without attribution, and nothing is paraphrased as a quotation.
 *
 * Sources
 *  - Constitution of India, official English and Hindi texts
 *    (Legislative Department, Ministry of Law and Justice; India Code).
 *  - Reported judgments of the Supreme Court of India, cited to the
 *    Supreme Court Cases (SCC) reporter.
 */

export const CONSTITUTION = {
  title: "Constitution of India",
  titleHi: "भारत का संविधान",
  partIII: "Part III — Fundamental Rights",
  partIIIHi: "भाग 3 — मूल अधिकार",
  source: "India Code",
} as const;

/** Official bilingual publication used by the public source-highlight preview. */
export const CONSTITUTION_PUBLICATION = {
  publisher: "Legislative Department, Ministry of Law and Justice",
  edition: "Bilingual edition, 1 May 2024",
  url: "https://cdnbbsr.s3waas.gov.in/s380537a945c7aaa788ccfcdf1b99b5d8f/uploads/2024/07/20240716890312078.pdf",
} as const;

export interface ArticleText {
  number: string;
  heading: string;
  headingHi?: string;
  text: string;
  textHi?: string;
  part: string;
}

export const ARTICLES: Record<"14" | "21" | "22(1)" | "22(2)" | "32(1)" | "39A", ArticleText> = {
  "14": {
    number: "14",
    heading: "Equality before law",
    part: "Part III",
    text: "The State shall not deny to any person equality before the law or the equal protection of the laws within the territory of India.",
  },
  "21": {
    number: "21",
    heading: "Protection of life and personal liberty",
    headingHi: "प्राण और दैहिक स्वतंत्रता का संरक्षण",
    part: "Part III",
    text: "No person shall be deprived of his life or personal liberty except according to procedure established by law.",
    textHi: "किसी व्यक्ति को उसके प्राण या दैहिक स्वतंत्रता से विधि द्वारा स्थापित प्रक्रिया के अनुसार ही वंचित किया जाएगा, अन्यथा नहीं।",
  },
  "22(1)": {
    number: "22(1)",
    heading: "Protection against arrest and detention in certain cases",
    part: "Part III",
    text: "No person who is arrested shall be detained in custody without being informed, as soon as may be, of the grounds for such arrest nor shall he be denied the right to consult, and to be defended by, a legal practitioner of his choice.",
  },
  "22(2)": {
    number: "22(2)",
    heading: "Protection against arrest and detention in certain cases",
    part: "Part III",
    text: "Every person who is arrested and detained in custody shall be produced before the nearest magistrate within a period of twenty-four hours of such arrest excluding the time necessary for the journey from the place of arrest to the court of the magistrate and no such person shall be detained in custody beyond the said period without the authority of a magistrate.",
  },
  "32(1)": {
    number: "32(1)",
    heading: "Remedies for enforcement of rights conferred by this Part",
    part: "Part III",
    text: "The right to move the Supreme Court by appropriate proceedings for the enforcement of the rights conferred by this Part is guaranteed.",
  },
  "39A": {
    number: "39A",
    heading: "Equal justice and free legal aid",
    part: "Part IV",
    text: "The State shall secure that the operation of the legal system promotes justice, on a basis of equal opportunity, and shall, in particular, provide free legal aid, by suitable legislation or schemes or in any other way, to ensure that opportunities for securing justice are not denied to any citizen by reason of economic or other disabilities.",
  },
};

export interface ReportedCase {
  title: string;
  court: string;
  citation: string;
  decided: string;
  /** A one-line description of what the judgment concerns — not a quotation. */
  concerns: string;
  source: string;
}

export const CASES: Record<"manekaGandhi" | "dkBasu", ReportedCase> = {
  manekaGandhi: {
    title: "Maneka Gandhi v. Union of India",
    court: "Supreme Court of India",
    citation: "(1978) 1 SCC 248",
    decided: "25 January 1978",
    concerns: "The procedure required by Article 21 must be fair, just and reasonable.",
    source: "Supreme Court of India",
  },
  dkBasu: {
    title: "D.K. Basu v. State of West Bengal",
    court: "Supreme Court of India",
    citation: "(1997) 1 SCC 416",
    decided: "18 December 1996",
    concerns: "Requirements to be followed in all cases of arrest or detention.",
    source: "Supreme Court of India",
  },
};

/** Concise product disclaimer used wherever one is appropriate. */
export const DISCLAIMER =
  "LegalCase AI provides AI-assisted legal research and document analysis. Its outputs are informational and should be verified against authoritative legal sources.";
