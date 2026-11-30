/**
 * Indian Statutory Crosswalk (Frontend Utilities)
 * Bidirectional conversion between IPC ↔ BNS, CrPC ↔ BNSS, IEA ↔ BSA,
 * and Constitution of India articles.
 */

export interface StatutoryMapping {
  sourceStatute: "IPC" | "CrPC" | "IEA" | "BNS" | "BNSS" | "BSA";
  sourceSection: string;
  targetStatute: "IPC" | "CrPC" | "IEA" | "BNS" | "BNSS" | "BSA";
  targetSection: string;
  titleEn: string;
  titleHi: string;
  category: string;
  keyIngredients: string[];
}

export interface ConstitutionArticle {
  article: string;
  titleEn: string;
  titleHi: string;
  category: string;
  summary: string;
}

export const STATUTORY_MAPPINGS: StatutoryMapping[] = [
  // IPC <-> BNS
  {
    sourceStatute: "IPC",
    sourceSection: "302",
    targetStatute: "BNS",
    targetSection: "103(1)",
    titleEn: "Murder (Punishment for murder)",
    titleHi: "हत्या के लिए दंड",
    category: "Offenses Affecting Life",
    keyIngredients: ["Intention of causing death", "Knowledge that act causes death", "Bodily injury sufficient in ordinary course"],
  },
  {
    sourceStatute: "IPC",
    sourceSection: "307",
    targetStatute: "BNS",
    targetSection: "109",
    titleEn: "Attempt to Murder",
    titleHi: "हत्या का प्रयास",
    category: "Offenses Affecting Life",
    keyIngredients: ["Act done with intention or knowledge", "Execution where death would be murder"],
  },
  {
    sourceStatute: "IPC",
    sourceSection: "420",
    targetStatute: "BNS",
    targetSection: "318(4)",
    titleEn: "Cheating and dishonestly inducing delivery of property",
    titleHi: "धोखाधड़ी और बेईमानी से संपत्ति परिदान कराना",
    category: "Offenses Against Property",
    keyIngredients: ["Deception of any person", "Fraudulent/dishonest inducement", "Delivery of property"],
  },
  {
    sourceStatute: "IPC",
    sourceSection: "376",
    targetStatute: "BNS",
    targetSection: "64",
    titleEn: "Rape (Punishment for rape)",
    titleHi: "बलात्कार के लिए दंड",
    category: "Offenses Against Women",
    keyIngredients: ["Sexual assault without consent"],
  },
  {
    sourceStatute: "IPC",
    sourceSection: "498A",
    targetStatute: "BNS",
    targetSection: "85",
    titleEn: "Husband or relative of husband subjecting woman to cruelty",
    titleHi: "पति या पति के नातेदार द्वारा महिला के प्रति क्रूरता",
    category: "Offenses Against Marriage",
    keyIngredients: ["Willful conduct causing grave injury", "Unlawful dowry harassment"],
  },
  {
    sourceStatute: "IPC",
    sourceSection: "379",
    targetStatute: "BNS",
    targetSection: "303(2)",
    titleEn: "Theft (Punishment for theft)",
    titleHi: "चोरी के लिए दंड",
    category: "Offenses Against Property",
    keyIngredients: ["Dishonest taking of movable property without consent"],
  },
  {
    sourceStatute: "IPC",
    sourceSection: "34",
    targetStatute: "BNS",
    targetSection: "3(5)",
    titleEn: "Acts done in furtherance of common intention",
    titleHi: "सामान्य आशय को अग्रसर करने में किए गए कार्य",
    category: "General Explanations",
    keyIngredients: ["Act done by several persons", "Common intention", "Active participation"],
  },
  {
    sourceStatute: "IPC",
    sourceSection: "120B",
    targetStatute: "BNS",
    targetSection: "61",
    titleEn: "Criminal Conspiracy",
    titleHi: "आपराधिक षड्यंत्र",
    category: "Inchoate Offenses",
    keyIngredients: ["Agreement between two or more persons to commit illegal act"],
  },
  {
    sourceStatute: "IPC",
    sourceSection: "124A",
    targetStatute: "BNS",
    targetSection: "152",
    titleEn: "Endangering sovereignty, unity and integrity of India",
    titleHi: "भारत की संप्रभुता, एकता और अखंडता को खतरे में डालना",
    category: "Offenses Against State",
    keyIngredients: ["Exciting armed rebellion, secession, or subversive activities"],
  },
  // CrPC <-> BNSS
  {
    sourceStatute: "CrPC",
    sourceSection: "154",
    targetStatute: "BNSS",
    targetSection: "173",
    titleEn: "First Information Report (FIR)",
    titleHi: "प्रथम सूचना रिपोर्ट (प्राथमिकी / एफआईआर)",
    category: "Investigation Procedure",
    keyIngredients: ["Cognizable offense report", "Reduced to writing", "Signed by informant", "E-FIR enabled"],
  },
  {
    sourceStatute: "CrPC",
    sourceSection: "41A",
    targetStatute: "BNSS",
    targetSection: "35(3)",
    titleEn: "Notice of appearance before police officer",
    titleHi: "पुलिस के समक्ष उपस्थिति की सूचना",
    category: "Arrest Procedure",
    keyIngredients: ["Notice for offenses under 7 years imprisonment"],
  },
  {
    sourceStatute: "CrPC",
    sourceSection: "167",
    targetStatute: "BNSS",
    targetSection: "187",
    titleEn: "Police Remand & Default Bail (24 hour procedure)",
    titleHi: "रिमांड एवं डिफॉल्ट जमानत प्रक्रिया",
    category: "Remand & Custody",
    keyIngredients: ["15 days police custody in initial 40/60 days", "Statutory default bail at 60/90 days"],
  },
  {
    sourceStatute: "CrPC",
    sourceSection: "173",
    targetStatute: "BNSS",
    targetSection: "193",
    titleEn: "Police final report (Charge Sheet)",
    titleHi: "अन्वेषण रिपोर्ट (आरोप पत्र / चालान)",
    category: "Trial Procedure",
    keyIngredients: ["Completion of investigation", "Electronic evidence filing"],
  },
  {
    sourceStatute: "CrPC",
    sourceSection: "437",
    targetStatute: "BNSS",
    targetSection: "480",
    titleEn: "Regular Bail before Magistrate in non-bailable offense",
    titleHi: "गैर-जमानती मामलों में नियमित जमानत",
    category: "Bail Provisions",
    keyIngredients: ["Discretion in non-capital offenses", "Special protection for women/sick persons"],
  },
  {
    sourceStatute: "CrPC",
    sourceSection: "438",
    targetStatute: "BNSS",
    targetSection: "482",
    titleEn: "Direction for grant of Anticipatory Bail",
    titleHi: "अग्रिम जमानत का निर्देश",
    category: "Bail Provisions",
    keyIngredients: ["Apprehension of arrest", "Sessions or High Court jurisdiction", "Cooperation in investigation"],
  },
  {
    sourceStatute: "CrPC",
    sourceSection: "439",
    targetStatute: "BNSS",
    targetSection: "483",
    titleEn: "Special powers of High Court / Sessions regarding bail",
    titleHi: "जमानत की विशेष शक्तियां (सत्र / उच्च न्यायालय)",
    category: "Bail Provisions",
    keyIngredients: ["Release on bail while in custody", "Imposition or relaxation of conditions"],
  },
  {
    sourceStatute: "CrPC",
    sourceSection: "482",
    targetStatute: "BNSS",
    targetSection: "528",
    titleEn: "Inherent powers of High Court (Quashing of FIR / Proceedings)",
    titleHi: "उच्च न्यायालय की अंतर्निहित शक्तियां (प्राथमिकी निरस्तीकरण)",
    category: "Inherent Powers",
    keyIngredients: ["Prevent abuse of court process", "Secure ends of justice"],
  },
  // IEA <-> BSA
  {
    sourceStatute: "IEA",
    sourceSection: "27",
    targetStatute: "BSA",
    targetSection: "23",
    titleEn: "Information from accused leading to discovery of fact",
    titleHi: "अभियुक्त से प्राप्त सूचना से तथ्य की बरामदगी",
    category: "Relevancy of Facts",
    keyIngredients: ["Discovery of weapon, body, or material evidence"],
  },
  {
    sourceStatute: "IEA",
    sourceSection: "32",
    targetStatute: "BSA",
    targetSection: "26",
    titleEn: "Dying Declaration",
    titleHi: "मृत्युकालिक कथन (डाइंग डिक्लेरेशन)",
    category: "Relevancy of Statements",
    keyIngredients: ["Statement as to cause of death", "Fit state of mind"],
  },
  {
    sourceStatute: "IEA",
    sourceSection: "65B",
    targetStatute: "BSA",
    targetSection: "63",
    titleEn: "Admissibility of electronic records (Electronic Certificate)",
    titleHi: "इलेक्ट्रॉनिक अभिलेखों की ग्राह्यता (डिजिटल साक्ष्य)",
    category: "Electronic Evidence",
    keyIngredients: ["Hash and technical identification of digital device/record"],
  },
];

export const CONSTITUTION_ARTICLES: Record<string, ConstitutionArticle> = {
  "14": {
    article: "14",
    titleEn: "Equality before law and equal protection of laws",
    titleHi: "विधि के समक्ष समता और विधियों का समान संरक्षण",
    category: "Fundamental Rights",
    summary: "Prohibits arbitrary state action, ensures non-discrimination and reasonable classification.",
  },
  "19": {
    article: "19",
    titleEn: "Protection of freedom of speech, expression, assembly",
    titleHi: "वाक् और अभिव्यक्ति की स्वतंत्रता का अधिकार",
    category: "Fundamental Rights",
    summary: "Guarantees core freedoms subject to reasonable public order restrictions under 19(2).",
  },
  "20": {
    article: "20",
    titleEn: "Protection in respect of conviction (Double Jeopardy & Self-Incrimination)",
    titleHi: "अपराधों की दोषसिद्धि के संबंध में संरक्षण",
    category: "Fundamental Rights",
    summary: "Bars retrospective penal law, double trial (20(2)), and compelled self-incrimination (20(3)).",
  },
  "21": {
    article: "21",
    titleEn: "Protection of life and personal liberty",
    titleHi: "प्राण और दैहिक स्वतंत्रता का संरक्षण",
    category: "Fundamental Rights",
    summary: "Right to fair trial, personal liberty, privacy, and right against arbitrary detention.",
  },
  "22": {
    article: "22",
    titleEn: "Protection against arrest and detention",
    titleHi: "गिरफ्तारी और निरोध से संरक्षण",
    category: "Fundamental Rights",
    summary: "Right to know arrest grounds, legal representation, and magistrate appearance within 24 hours.",
  },
  "32": {
    article: "32",
    titleEn: "Supreme Court remedies for enforcement of Fundamental Rights (Writs)",
    titleHi: "संवैधानिक उपचारों का अधिकार (सर्वोच्च न्यायालय रिट)",
    category: "Constitutional Remedies",
    summary: "Direct petition to Supreme Court for Habeas Corpus, Mandamus, Quo Warranto, Certiorari.",
  },
  "44": {
    article: "44",
    titleEn: "Uniform Civil Code for the citizens (UCC)",
    titleHi: "नागरिकों के लिए समान नागरिक संहिता (यूसीसी)",
    category: "Directive Principles",
    summary: "Endeavor of the State to secure a Uniform Civil Code across India.",
  },
  "226": {
    article: "226",
    titleEn: "Power of High Courts to issue certain writs",
    titleHi: "उच्च न्यायालयों की रिट जारी करने की शक्ति",
    category: "High Courts",
    summary: "Writ jurisdiction for fundamental rights and any other legal injury.",
  },
};

/**
 * Cross-walk lookup utility.
 */
export function lookupStatuteCrosswalk(statute: string, section: string): StatutoryMapping | null {
  const normStat = statute.trim().toUpperCase();
  const normSec = section.trim().replace(/[§\s]/g, "").toUpperCase();

  for (const m of STATUTORY_MAPPINGS) {
    if (m.sourceStatute === normStat && m.sourceSection.replace(/\s/g, "").toUpperCase() === normSec) {
      return m;
    }
    if (m.targetStatute === normStat && m.targetSection.replace(/\s/g, "").toUpperCase() === normSec) {
      return {
        sourceStatute: m.targetStatute,
        sourceSection: m.targetSection,
        targetStatute: m.sourceStatute,
        targetSection: m.sourceSection,
        titleEn: m.titleEn,
        titleHi: m.titleHi,
        category: m.category,
        keyIngredients: m.keyIngredients,
      };
    }
  }
  return null;
}
