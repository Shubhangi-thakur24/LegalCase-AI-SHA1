/** Official Supreme Court judgment PDFs bundled for the public demo. */
export const LANDMARK_JUDGMENTS = [
  {
    title: "Vishaka v. State of Rajasthan",
    citation: "(1997) 6 SCC 241",
    decided: "13 August 1997",
    caseNumber: "W.P. (Crl.) Nos. 666–670 of 1992",
    englishPdf: "/demo/judgments/Vishaka_1997_EN.pdf",
    sourceUrl: "https://api.sci.gov.in/jonew/judis/13856.pdf",
    hindiStatus: "Not included — no official Hindi PDF verified for this demo.",
  },
  {
    title: "D.K. Basu v. State of West Bengal",
    citation: "(1997) 1 SCC 416",
    decided: "18 December 1996",
    caseNumber: "W.P. (Crl.) No. 539 of 1986 with W.P. (Crl.) No. 592 of 1987",
    englishPdf: "/demo/judgments/DK_Basu_1996_EN.pdf",
    sourceUrl: "https://api.sci.gov.in/judgment/judis/14580.pdf",
    hindiStatus: "Not included — no official Hindi PDF verified for this demo.",
  },
  {
    title: "Maneka Gandhi v. Union of India",
    citation: "(1978) 1 SCC 248",
    decided: "25 January 1978",
    caseNumber: "W.P. No. 231 of 1977",
    englishPdf: "/demo/judgments/Maneka_Gandhi_1978_EN.pdf",
    sourceUrl: "https://api.sci.gov.in/jonew/judis/5154.pdf",
    hindiStatus: "Not included — no official Hindi PDF verified for this demo.",
  },
  {
    title: "Justice K.S. Puttaswamy (Retd.) v. Union of India",
    citation: "(2017) 10 SCC 1",
    decided: "24 August 2017",
    caseNumber: "W.P. (C) No. 494 of 2012",
    englishPdf: "/demo/judgments/Puttaswamy_2017_EN.pdf",
    sourceUrl: "https://api.sci.gov.in/supremecourt/2012/35071/35071_2012_Judgement_24-Aug-2017.pdf",
    hindiStatus: "Not included — no official Hindi PDF verified for this demo.",
  },
  {
    title: "National Legal Services Authority v. Union of India",
    citation: "(2014) 5 SCC 438",
    decided: "15 April 2014",
    caseNumber: "W.P. (C) No. 400 of 2012",
    englishPdf: "/demo/judgments/NALSA_2014_EN.pdf",
    sourceUrl: "https://api.sci.gov.in/jonew/judis/41411.pdf",
    hindiStatus: "Not included — no official Hindi PDF verified for this demo.",
  },
] as const;

/** Statute PDFs included in the public demo, with official India Code references. */
export const DEMO_STATUTES = [
  {
    title: "Indian Contract Act, 1872",
    hindiTitle: "भारतीय संविदा अधिनियम, 1872",
    actNumber: "Act No. 9 of 1872",
    hindiPdf: "/demo/judgments/Indian_Contract_Act_1872_HI_provided.pdf",
    hindiSourceUrl: "https://www.indiacode.nic.in/bitstream/123456789/2187/3/H1872-09.pdf",
    englishSourceUrl: "https://www.indiacode.nic.in/bitstream/123456789/2187/2/A187209.pdf",
  },
] as const;

/** An official e-SCR Hindi judgment from a case distinct from the English examples. */
export const DEMO_HINDI_CASES = [
  {
    title: "Ram Charan & Ors. v. Sukhram & Ors.",
    citation: "2025 INSC 865 · [2025] 8 S.C.R. 272",
    decided: "17 July 2025",
    caseNumber: "Civil Appeal No. 9537 of 2025",
    coram: "Sanjay Karol and Joymalya Bagchi, JJ.",
    hindiPdf: "/demo/judgments/Ram_Charan_2025_HI.pdf",
    sourceUrl: "https://scr.sci.gov.in//scrsearch/tmp/80d0434f2a2b900f15147c2a2112691c2745cca3e5247dfd95bdd87e15b45fc21796881765.pdf",
    portalUrl: "https://scr.sci.gov.in/scrsearch/?p=pdf_search%2Findex",
  },
] as const;
