import { useEffect, useMemo, useState } from "react";
import { BookOpen, Scale, Sparkles, Plus, ExternalLink } from "lucide-react";
import { cn } from "@/utils/cn";
import { apiUrl } from "@/utils/apiUrl";

export interface LegalRecommendation {
  id: string;
  type: "statute" | "precedent" | "constitutional" | "procedural";
  title: string;
  citation: string;
  summary: string;
  keywords: string[];
  suggestedText: string;
}

const CANONICAL_LEGAL_LIBRARY: LegalRecommendation[] = [
  // Criminal & Procedure
  {
    id: "crpc-482",
    type: "statute",
    title: "Section 482 CrPC / Section 528 BNSS",
    citation: "Code of Criminal Procedure, 1973 § 482 (BNSS § 528)",
    summary: "Inherent powers of the High Court to prevent abuse of the process of court and secure the ends of justice.",
    keywords: ["quash", "quashing", "482", "528", "inherent", "fir", "abuse", "process", "criminal"],
    suggestedText: "Under Section 482 CrPC (now Section 528 BNSS), the High Court possesses inherent powers to quash proceedings to prevent an abuse of the court's process.",
  },
  {
    id: "crpc-438",
    type: "statute",
    title: "Section 438 CrPC / Section 482 BNSS",
    citation: "Code of Criminal Procedure, 1973 § 438 (BNSS § 482)",
    summary: "Direction for grant of bail to person apprehending arrest (Anticipatory Bail).",
    keywords: ["anticipatory", "bail", "arrest", "apprehend", "438", "liberty", "custody"],
    suggestedText: "Pursuant to Section 438 CrPC (Anticipatory Bail), the applicant apprehends arrest in a non-bailable accusation without reasonable cause.",
  },
  {
    id: "crpc-439",
    type: "statute",
    title: "Section 439 CrPC / Section 483 BNSS",
    citation: "Code of Criminal Procedure, 1973 § 439 (BNSS § 483)",
    summary: "Special powers of High Court or Court of Session regarding regular bail.",
    keywords: ["regular bail", "439", "bail", "custody", "undertrial", "charge sheet"],
    suggestedText: "Under Section 439 CrPC, bail is the rule and jail is the exception; continuous custody serves no investigatory purpose.",
  },
  {
    id: "crpc-154-lalita",
    type: "precedent",
    title: "Lalita Kumari v. Govt. of U.P. (2014)",
    citation: "(2014) 2 SCC 1",
    summary: "Registration of FIR is mandatory under Section 154 CrPC if the information discloses commission of a cognizable offence.",
    keywords: ["fir", "mandatory", "cognizable", "lalita kumari", "154", "police", "preliminary"],
    suggestedText: "As held in Lalita Kumari v. Govt. of U.P. (2014) 2 SCC 1, registration of an FIR is mandatory under Section 154 CrPC if a cognizable offence is disclosed.",
  },
  {
    id: "bhajan-lal",
    type: "precedent",
    title: "State of Haryana v. Bhajan Lal (1992)",
    citation: "1992 Supp (1) SCC 335",
    summary: "Seven golden categories where extraordinary inherent powers under Section 482 CrPC / Art. 226 may be exercised to quash FIR.",
    keywords: ["bhajan lal", "quash", "guidelines", "absurd", "frivolous", "malafide", "categories"],
    suggestedText: "The case squarely falls within Category (1) & (7) of State of Haryana v. Bhajan Lal (1992), as the allegations do not disclose any prima facie cognizable offence.",
  },
  {
    id: "arnesh-kumar",
    type: "precedent",
    title: "Arnesh Kumar v. State of Bihar (2014)",
    citation: "(2014) 8 SCC 273",
    summary: "Mandatory compliance with Section 41 & 41A CrPC before arrest in offences punishable with up to 7 years imprisonment.",
    keywords: ["arnesh kumar", "41a", "arrest", "notice", "498a", "dowry", "guidelines"],
    suggestedText: "In terms of Arnesh Kumar v. State of Bihar (2014) 8 SCC 273, mechanical arrest without recording satisfaction under Section 41(1)(b) CrPC is prohibited.",
  },

  // Constitutional Law
  {
    id: "art-21",
    type: "constitutional",
    title: "Article 21 · Right to Life & Personal Liberty",
    citation: "Constitution of India, Art. 21",
    summary: "No person shall be deprived of his life or personal liberty except according to procedure established by law.",
    keywords: ["article 21", "art 21", "liberty", "life", "procedure", "fundamental rights", "fair trial"],
    suggestedText: "Article 21 guarantees that personal liberty cannot be curtailed except through just, fair, and reasonable procedure established by law.",
  },
  {
    id: "art-226",
    type: "constitutional",
    title: "Article 226 · High Court Writ Jurisdiction",
    citation: "Constitution of India, Art. 226",
    summary: "Power of High Courts to issue certain writs (habeas corpus, mandamus, prohibition, quo warranto, certiorari) for enforcement of rights.",
    keywords: ["226", "art 226", "writ", "mandamus", "certiorari", "high court", "quash", "arbitrary"],
    suggestedText: "The Petitioner invokes the writ jurisdiction of this Hon'ble Court under Article 226 of the Constitution to set aside the arbitrary and impugned action.",
  },
  {
    id: "art-32",
    type: "constitutional",
    title: "Article 32 · Supreme Court Writ Remedies",
    citation: "Constitution of India, Art. 32",
    summary: "Remedies for enforcement of Fundamental Rights before the Supreme Court of India.",
    keywords: ["32", "art 32", "supreme court", "writ", "fundamental rights", "habeas corpus"],
    suggestedText: "Invoking the constitutional remedy under Article 32 of the Constitution for enforcement of fundamental rights guaranteed under Part III.",
  },
  {
    id: "puttaswamy-privacy",
    type: "precedent",
    title: "K.S. Puttaswamy v. Union of India (2017)",
    citation: "(2017) 10 SCC 1",
    summary: "Nine-judge bench holding that the Right to Privacy is a fundamental right protected under Article 21.",
    keywords: ["puttaswamy", "privacy", "surveillance", "data", "proportionality", "fundamental right"],
    suggestedText: "As recognized in K.S. Puttaswamy v. Union of India (2017) 10 SCC 1, the right to privacy and informational autonomy is protected under Article 21.",
  },

  // Negotiable Instruments & Commercial
  {
    id: "ni-138",
    type: "statute",
    title: "Section 138 Negotiable Instruments Act, 1881",
    citation: "Negotiable Instruments Act, 1881 § 138",
    summary: "Dishonour of cheque for insufficiency of funds in the account; statutory notice and cause of action.",
    keywords: ["cheque", "dishonour", "138", "bounced", "notice", "statutory notice", "funds", "presumption"],
    suggestedText: "Under Section 138 of the Negotiable Instruments Act, 1881, the legal notice was dispatched within 30 days and no payment was tendered within the statutory 15 days.",
  },
  {
    id: "rangappa-mohan",
    type: "precedent",
    title: "Rangappa v. Sri Mohan (2010)",
    citation: "(2010) 11 SCC 441",
    summary: "Presumption under Section 139 of the NI Act includes the existence of a legally enforceable debt or liability.",
    keywords: ["rangappa", "139", "presumption", "legally enforceable", "cheque", "rebuttal"],
    suggestedText: "As held in Rangappa v. Sri Mohan (2010) 11 SCC 441, the statutory presumption under Section 139 of the NI Act includes the existence of a legally enforceable debt.",
  },

  // Civil Procedure & Injunctions
  {
    id: "cpc-order39",
    type: "procedural",
    title: "Order XXXIX Rules 1 & 2 CPC · Temporary Injunction",
    citation: "Code of Civil Procedure, 1908 Order XXXIX R. 1 & 2",
    summary: "Three-fold test: prima facie case, balance of convenience, and irreparable injury not compensable in money.",
    keywords: ["injunction", "stay", "order 39", "temporary injunction", "balance of convenience", "irreparable"],
    suggestedText: "Under Order XXXIX Rules 1 & 2 of the CPC, the plaintiff satisfies all three tests: a prima facie case, balance of convenience, and imminent irreparable loss.",
  },
  {
    id: "cpc-order7rule11",
    type: "procedural",
    title: "Order VII Rule 11 CPC · Rejection of Plaint",
    citation: "Code of Civil Procedure, 1908 Order VII R. 11",
    summary: "Rejection of plaint for lack of cause of action, undervaluation, or barred by any law.",
    keywords: ["order 7 rule 11", "rejection of plaint", "cause of action", "limitation", "barred by law"],
    suggestedText: "The plaint is liable to be rejected under Order VII Rule 11 CPC as it fails to disclose any viable cause of action and is expressly barred by law.",
  },

  // Arbitration & Contract
  {
    id: "arb-sec-9",
    type: "statute",
    title: "Section 9 Arbitration & Conciliation Act, 1996",
    citation: "Arbitration and Conciliation Act, 1996 § 9",
    summary: "Interim measures of protection by Court before, during, or after arbitral proceedings.",
    keywords: ["arbitration", "section 9", "interim measures", "injunction", "protection", "asset"],
    suggestedText: "Under Section 9 of the Arbitration and Conciliation Act, 1996, interim protection is urgently required to prevent dissipation of the subject-matter assets.",
  },
  {
    id: "arb-sec-11",
    type: "statute",
    title: "Section 11 Arbitration & Conciliation Act, 1996",
    citation: "Arbitration and Conciliation Act, 1996 § 11",
    summary: "Appointment of arbitrators by High Court or Supreme Court upon failure of agreed procedure.",
    keywords: ["appointment", "arbitrator", "section 11", "arbitral tribunal", "arbitration clause"],
    suggestedText: "Section 11(6) of the Arbitration Act is invoked for appointment of an independent sole arbitrator following failure to mutually concur.",
  },
  {
    id: "contract-73",
    type: "statute",
    title: "Section 73 Indian Contract Act, 1872",
    citation: "Indian Contract Act, 1872 § 73",
    summary: "Compensation for loss or damage caused by breach of contract arising naturally in the usual course.",
    keywords: ["contract", "breach", "damages", "compensation", "section 73", "remoteness", "loss"],
    suggestedText: "Under Section 73 of the Indian Contract Act, 1872, the aggrieved party is entitled to compensation for direct losses naturally arising from the breach.",
  },

  // Family Law & Maintenance
  {
    id: "crpc-125-maintenance",
    type: "statute",
    title: "Section 125 CrPC / Section 144 BNSS",
    citation: "Code of Criminal Procedure, 1973 § 125 (BNSS § 144)",
    summary: "Order for maintenance of wives, children, and parents; prevention of destitution.",
    keywords: ["maintenance", "125", "144", "wife", "child", "interim maintenance", "destitution"],
    suggestedText: "Section 125 CrPC (now Section 144 BNSS) is a social welfare measure to prevent vagrancy and guarantee adequate monthly maintenance.",
  },
  {
    id: "rajnesh-neha",
    type: "precedent",
    title: "Rajnesh v. Neha (2021)",
    citation: "(2021) 2 SCC 324",
    summary: "Comprehensive guidelines on payment of maintenance in matrimonial matters and mandatory Affidavit of Assets and Liabilities.",
    keywords: ["rajnesh v neha", "maintenance", "affidavit", "assets", "liabilities", "matrimonial"],
    suggestedText: "In accordance with Rajnesh v. Neha (2021) 2 SCC 324, both parties must file comprehensive Affidavits of Assets and Liabilities to determine fair quantum.",
  },
];

export interface LegalLibraryRecommenderProps {
  queryText: string;
  onSelectRecommendation: (rec: LegalRecommendation) => void;
  onSearchCatalog?: (searchTerm: string) => void;
  mode?: "compact" | "full" | "chips";
  className?: string;
  placeholderNote?: string;
}

export function LegalLibraryRecommender({
  queryText,
  onSelectRecommendation,
  onSearchCatalog,
  mode = "compact",
  className,
  placeholderNote,
}: LegalLibraryRecommenderProps) {
  const [liveHits, setLiveHits] = useState<LegalRecommendation[]>([]);

  // Local instant match based on text tokens
  const matchedCanonical = useMemo(() => {
    const text = (queryText || "").toLowerCase().trim();
    if (!text || text.length < 2) {
      // Return top 4 general foundational provisions when empty or short
      return CANONICAL_LEGAL_LIBRARY.slice(0, 4);
    }

    const tokens = text.split(/[\s,.;:/?!()[\]"]+/).filter((t) => t.length > 1);

    const scored = CANONICAL_LEGAL_LIBRARY.map((item) => {
      let score = 0;
      for (const token of tokens) {
        if (item.keywords.some((kw) => kw.includes(token) || token.includes(kw))) {
          score += 3;
        }
        if (item.title.toLowerCase().includes(token)) score += 4;
        if (item.citation.toLowerCase().includes(token)) score += 2;
        if (item.summary.toLowerCase().includes(token)) score += 1;
      }
      return { item, score };
    });

    const relevant = scored.filter((s) => s.score > 0).sort((a, b) => b.score - a.score);
    if (relevant.length > 0) {
      return relevant.slice(0, 5).map((r) => r.item);
    }
    return CANONICAL_LEGAL_LIBRARY.slice(0, 3);
  }, [queryText]);

  // Async query for live library items when user types a longer query (>4 chars)
  useEffect(() => {
    const q = queryText.trim();
    if (q.length < 4) {
      setLiveHits([]);
      return;
    }

    const timer = setTimeout(async () => {
      try {
        const res = await fetch(apiUrl(`/api/v1/library/content/open-law/search?q=${encodeURIComponent(q)}&limit=3`));
        if (!res.ok) return;
        const data = await res.json();
        const items = data.items || [];
        const converted: LegalRecommendation[] = items.map((it: any) => ({
          id: `live-${it.doc_id}`,
          type: it.category === "statute" ? "statute" : "precedent",
          title: it.title || "Legal Document",
          citation: it.neutral_citation || it.citation_or_number || "Open India Law",
          summary: (it.excerpt || it.title || "").slice(0, 160),
          keywords: [q],
          suggestedText: `Reference: ${it.title} (${it.neutral_citation || it.citation_or_number || "Indian Law Report"})`,
        }));
        setLiveHits(converted);
      } catch {
        // Fallback silently to canonical list
      }
    }, 400);

    return () => clearTimeout(timer);
  }, [queryText]);

  const combined = useMemo(() => {
    const list = [...matchedCanonical];
    for (const hit of liveHits) {
      if (!list.some((existing) => existing.title === hit.title)) {
        list.push(hit);
      }
    }
    return list.slice(0, 6);
  }, [matchedCanonical, liveHits]);

  if (mode === "chips") {
    return (
      <div className={cn("flex flex-wrap items-center gap-1.5 py-1.5", className)}>
        <span className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-brass">
          <Sparkles className="h-2.5 w-2.5 text-brass" /> Suggested:
        </span>
        {combined.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => onSelectRecommendation(item)}
            className="group inline-flex items-center gap-1 rounded-[3px] border border-line bg-paper px-2 py-0.5 text-[11px] font-medium text-ink transition hover:border-brass hover:bg-ivory"
            title={`${item.title} — ${item.summary}`}
          >
            {item.type === "statute" && <Scale className="h-2.5 w-2.5 text-courtroom shrink-0" />}
            {item.type === "precedent" && <BookOpen className="h-2.5 w-2.5 text-brass shrink-0" />}
            <span className="truncate max-w-[200px]">{item.title}</span>
            <Plus className="h-2.5 w-2.5 opacity-60 group-hover:opacity-100 shrink-0 text-brass" />
          </button>
        ))}
      </div>
    );
  }

  return (
    <div className={cn("rounded border border-brass/30 bg-ivory/80 p-3 text-ink", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line/60 pb-2">
        <div className="flex items-center gap-1.5">
          <BookOpen className="h-3 w-3 text-brass shrink-0" />
          <span className="text-[10.5px] font-bold uppercase tracking-wider text-brass">
            Legal Library Recommendations
          </span>
        </div>
        <div className="flex items-center gap-2">
          {placeholderNote && (
            <span className="text-[10px] text-muted">{placeholderNote}</span>
          )}
        </div>
      </div>

      <div className="mt-2.5 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {combined.map((item) => (
          <div
            key={item.id}
            className="flex flex-col justify-between rounded border border-line bg-paper p-2.5 text-xs transition hover:border-brass hover:shadow-sm"
          >
            <div>
              <div className="flex items-start justify-between gap-1.5">
                <span className="font-semibold text-ink line-clamp-1">{item.title}</span>
                <span
                  className={cn(
                    "shrink-0 rounded px-1.5 py-0.2 text-[9px] font-bold uppercase",
                    item.type === "statute"
                      ? "bg-navy/10 text-navy"
                      : item.type === "constitutional"
                      ? "bg-brass/15 text-brass"
                      : "bg-courtroom/15 text-courtroom"
                  )}
                >
                  {item.type}
                </span>
              </div>
              <p className="mt-0.5 text-[10.5px] font-mono text-muted">{item.citation}</p>
              <p className="mt-1 text-[11px] leading-snug text-ink/80 line-clamp-2">{item.summary}</p>
            </div>

            <div className="mt-2.5 flex items-center justify-between gap-1 border-t border-line/50 pt-1.5">
              <button
                type="button"
                onClick={() => onSelectRecommendation(item)}
                className="inline-flex items-center gap-1 rounded bg-brass/15 px-2 py-0.5 text-[10.5px] font-medium text-navy transition hover:bg-brass hover:text-paper"
              >
                <Plus className="h-2.5 w-2.5" />
                Insert into Draft
              </button>
              {onSearchCatalog && (
                <button
                  type="button"
                  onClick={() => onSearchCatalog(item.title)}
                  className="inline-flex items-center gap-0.5 text-[10.5px] text-muted hover:text-ink"
                  title="Search in primary library catalog"
                >
                  <ExternalLink className="h-2.5 w-2.5" />
                  Explore
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
