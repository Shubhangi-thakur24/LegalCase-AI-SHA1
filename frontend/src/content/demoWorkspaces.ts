import type { CreateCasePayload } from "@/api/cases";

export interface DemoWorkspaceDocument {
  filename: string;
  path: string;
  sourceUrl: string;
}

export interface DemoWorkspace {
  marker: string;
  payload: CreateCasePayload;
  documents: DemoWorkspaceDocument[];
}

export const DEMO_WORKSPACES: DemoWorkspace[] = [
  {
    marker: "legalcase-demo-vishaka-1997",
    payload: {
      title: "Vishaka v. State of Rajasthan · Demo case",
      caseNumber: "W.P. (Crl.) Nos. 666–670 of 1992",
      court: "Supreme Court of India",
      caseType: "Constitutional writ petition",
      language: "en",
      description: "[legalcase-demo-vishaka-1997] Public demo workspace. Decided 13 August 1997; (1997) 6 SCC 241. The original judgment and directly related authorities are included. Hindi translation: no official Hindi judgment PDF was verified for this case.",
      facts: "The petitions raised the absence of workplace safeguards against sexual harassment and sought enforcement of working women's fundamental rights. The Court framed interim guidelines pending legislation.",
      legalIssues: "Workplace sexual harassment; Articles 14, 15, 19(1)(g), 21 and 32; judicial guidelines pending legislation; employer duties.",
      parties: [{ role: "Petitioner", name: "Vishaka and others" }, { role: "Respondent", name: "State of Rajasthan and others" }],
    },
    documents: [
      { filename: "Vishaka_1997_EN.pdf", path: "/demo/judgments/Vishaka_1997_EN.pdf", sourceUrl: "https://api.sci.gov.in/jonew/judis/13856.pdf" },
      { filename: "Apparel_Export_Council_1999_EN.pdf", path: "/demo/workspaces/Apparel_Export_Council_1999_EN.pdf", sourceUrl: "https://cdnbbsr.s3waas.gov.in/s3ec0490f1f4972d133619a60c30f3559e/uploads/2024/01/2024011693.pdf" },
      { filename: "Medha_Kotwal_Lele_2012_EN.pdf", path: "/demo/workspaces/Medha_Kotwal_Lele_2012_EN.pdf", sourceUrl: "https://cdnbbsr.s3waas.gov.in/s3ec0490f1f4972d133619a60c30f3559e/uploads/2024/01/2024011667.pdf" },
      { filename: "Aureliano_Fernandes_2023_EN.pdf", path: "/demo/workspaces/Aureliano_Fernandes_2023_EN.pdf", sourceUrl: "https://api.sci.gov.in/supremecourt/2012/21189/21189_2012_17_1501_44461_Judgement_12-May-2023.pdf" },
      { filename: "DS_Grewal_2008_EN.pdf", path: "/demo/workspaces/DS_Grewal_2008_EN.pdf", sourceUrl: "https://cdnbbsr.s3waas.gov.in/s3ec0490f1f4972d133619a60c30f3559e/uploads/2024/01/2024011640.pdf" },
    ],
  },
  {
    marker: "legalcase-demo-ram-charan-2025",
    payload: {
      title: "राम चरण बनाम सुखराम · Hindi demo case",
      caseNumber: "Civil Appeal No. 9537 of 2025",
      court: "Supreme Court of India",
      caseType: "Civil appeal · tribal succession and equality",
      language: "hi",
      description: "[legalcase-demo-ram-charan-2025] राम चरण व अन्य बनाम सुखराम व अन्य, 2025 INSC 865 · [2025] 8 SCR 272; निर्णय 17 जुलाई 2025. आधिकारिक e-SCR हिंदी निर्णय शामिल है। अन्य दस्तावेज़ संबंधित विधियां और न्यायनिर्णय हैं; वे इस मामले का हिंदी अनुवाद नहीं हैं।",
      facts: "The appeal concerns succession rights and customary law in a Scheduled Tribe community, including the application of Section 2(2) of the Hindu Succession Act and equality under Article 14.",
      legalIssues: "Scheduled Tribe succession; customary law; Hindu Succession Act, 1956 Section 2(2); constitutional equality; Article 14.",
      parties: [{ role: "Appellant", name: "Ram Charan and others" }, { role: "Respondent", name: "Sukhram and others" }],
    },
    documents: [
      { filename: "Ram_Charan_2025_HI.pdf", path: "/demo/judgments/Ram_Charan_2025_HI.pdf", sourceUrl: "https://scr.sci.gov.in//scrsearch/tmp/80d0434f2a2b900f15147c2a2112691c2745cca3e5247dfd95bdd87e15b45fc21796881765.pdf" },
      { filename: "Madhu_Kishwar_1996_EN.pdf", path: "/demo/workspaces/Madhu_Kishwar_1996_EN.pdf", sourceUrl: "https://api.sci.gov.in/jonew/judis/15685.pdf" },
      { filename: "Hindu_Succession_Act_1956_EN.pdf", path: "/demo/workspaces/Hindu_Succession_Act_1956_EN.pdf", sourceUrl: "https://www.indiacode.nic.in/bitstream/123456789/1713/1/AAA1956suc___30.pdf" },
      { filename: "Constitution_of_India_2026_HI_EN.pdf", path: "/demo/workspaces/Constitution_of_India_2026_HI_EN.pdf", sourceUrl: "https://www.legislative.gov.in/static/uploads/2025/07/c9fe9c9b6840524844316f74bb1c556c.pdf" },
      { filename: "Shayara_Bano_2017_EN.pdf", path: "/demo/workspaces/Shayara_Bano_2017_EN.pdf", sourceUrl: "https://api.sci.gov.in/supremecourt/2016/6716/6716_2016_Judgement_22-Aug-2017.pdf" },
    ],
  },
];
