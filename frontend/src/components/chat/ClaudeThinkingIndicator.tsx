import React, { useState, useEffect } from "react";
import { ChevronDown, CheckCircle2, Sparkles, Scale, BookOpen, FileCheck2, UserCheck, Edit3, LoaderCircle } from "lucide-react";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";

export interface ThinkingThought {
  id: string;
  title: string;
  detail: string;
  icon?: React.ComponentType<{ className?: string }>;
}

export function generateDynamicThinkingThoughts(
  query: string = "",
  role: string = "",
  language: string = "en"
): ThinkingThought[] {
  const isHi = language === "hi";
  const qLower = query.toLowerCase();
  const thoughts: ThinkingThought[] = [];

  // Persona / Role thought if specified
  if (role) {
    thoughts.push({
      id: "role_adaptation",
      title: isHi ? `भूमिका अनुकूलन: ${role}` : `Adopting Persona: ${role}`,
      detail: isHi
        ? "उपयोगकर्ता द्वारा निर्धारित भूमिका एवं संवेगात्मक दृष्टिकोण को सक्रिय किया जा रहा है"
        : `Calibrating tone, emotional intelligence, and strategic perspective for ${role}`,
      icon: UserCheck,
    });
  }

  // Domain-specific dynamic reasoning steps
  if (
    qLower.includes("draft") ||
    qLower.includes("template") ||
    qLower.includes("petition") ||
    qLower.includes("affidavit") ||
    qLower.includes("notice") ||
    qLower.includes("प्रारूप")
  ) {
    thoughts.push(
      {
        id: "template_structure",
        title: isHi ? "याचिका एवं टेम्प्लेट प्रारूपण विश्लेषण" : "Structuring Legal Template & Cause Title",
        detail: isHi
          ? "न्यायालय का नाम, पक्षकारों का विवरण, धाराएं एवं आवश्यक खंडों की रूपरेखा"
          : "Mapping court designation, memo of parties, statutory provisions, and standard pleading conventions",
        icon: Edit3,
      },
      {
        id: "factual_averments",
        title: isHi ? "अभिलेखीय तथ्यों एवं आधारों का एकीकरण" : "Synthesizing Case Facts & Grounds of Relief",
        detail: isHi
          ? "केस साक्ष्यों से तिथिवार घटनाक्रम एवं कानूनी आधारों का समावेश [S1], [S2]"
          : "Aligning factual chronology from case record with substantive relief grounds",
        icon: FileCheck2,
      },
      {
        id: "prayer_and_verification",
        title: isHi ? "प्रार्थना खंड एवं सत्यापन प्रारूप" : "Drafting Specific Prayer Clause & Verification",
        detail: isHi
          ? "अंतरिम व अंतिम राहत प्रार्थना पत्र एवं सत्यापन शपथपत्र का प्रारूपण"
          : "Formulating interim/substantive prayers, verification clause, and supporting affidavit",
        icon: Sparkles,
      }
    );
  } else if (
    qLower.includes("bail") ||
    qLower.includes("anticipatory") ||
    qLower.includes("438") ||
    qLower.includes("439") ||
    qLower.includes("480") ||
    qLower.includes("483") ||
    qLower.includes("जमानत")
  ) {
    thoughts.push(
      {
        id: "bail_statutory",
        title: isHi ? "जमानत अधिकारिता एवं वैधानिक परीक्षण" : "Evaluating Bail Jurisprudence & BNSS / CrPC Provisions",
        detail: isHi
          ? "धारा 437/439 CrPC (धारा 480/483 BNSS) एवं धारा 41A नोटिस अनुपालन की समीक्षा"
          : "Evaluating Section 439 CrPC / 483 BNSS regular bail principles and Section 41A compliance",
        icon: Scale,
      },
      {
        id: "bail_parity",
        title: isHi ? "सह-अभियुक्त समता एवं चार्जशीट स्थिति" : "Analyzing Record for Parity & Investigation Stage",
        detail: isHi
          ? "चार्जशीट दाखिल होने, हिरासत की अनावश्यकता एवं सह-अभियुक्त की जमानत समता की जांच"
          : "Checking completion of investigation, absence of custodial need, and co-accused bail parity",
        icon: FileCheck2,
      },
      {
        id: "bail_strategy",
        title: isHi ? "रणनीतिक राहत आधार एवं अनुवर्ती जांच" : "Formulating Encouraging Defense Strategy & Next Inquiries",
        detail: isHi
          ? "सहानुभूतिपूर्ण व उत्साहवर्धक कानूनी परामर्श, ज़मानत के सशक्त आधार एवं आगामी कदम"
          : "Structuring reassuring legal advice, primary bail grounds, and actionable next inquiries",
        icon: Sparkles,
      }
    );
  } else if (
    qLower.includes("quash") ||
    qLower.includes("482") ||
    qLower.includes("528") ||
    qLower.includes("निरस्त")
  ) {
    thoughts.push(
      {
        id: "quash_jurisdiction",
        title: isHi ? "उच्च न्यायालय अंतर्निहित शक्ति परीक्षण" : "Scrutinizing Section 482 Inherent Quashing Powers",
        detail: isHi
          ? "न्यायिक प्रक्रिया के दुरुपयोग और सिविल विवाद को आपराधिक रंग देने के आधार का विश्लेषण"
          : "Evaluating criteria under Bhajan Lal rubric regarding non-disclosure of cognizable offence",
        icon: Scale,
      },
      {
        id: "quash_evidence",
        title: isHi ? "प्राथमिकी तथ्यों एवं दस्तावेजी साक्ष्यों की जांच" : "Cross-Checking FIR Allegations against Written Contracts",
        detail: isHi
          ? "आरोपों में आपराधिक आशय (Mens Rea) के अभाव एवं संविदात्मक पत्राचार का मिलान"
          : "Identifying absence of fraudulent intent at inception and purely civil/commercial nature",
        icon: BookOpen,
      },
      {
        id: "quash_relief",
        title: isHi ? "अंतरिम रोक एवं कानूनी उपाय" : "Formulating Strategy for Interim Stay & Protective Relief",
        detail: isHi
          ? "जांच एवं दंडात्मक कार्रवाई पर अंतरिम स्थगन हेतु प्रार्थना पत्र की तैयारी"
          : "Structuring prayers to stay coercive proceedings and protect personal liberty",
        icon: Sparkles,
      }
    );
  } else if (
    qLower.includes("cheque") ||
    qLower.includes("138") ||
    qLower.includes("dishonour") ||
    qLower.includes("चेक")
  ) {
    thoughts.push(
      {
        id: "ni_notice",
        title: isHi ? "वैधानिक मांग सूचना एवं परिसीमा गणना" : "Verifying Statutory Demand Notice & Limitation",
        detail: isHi
          ? "बैंक मेमो, 30 दिवसीय विधिक नोटिस एवं 15 दिवसीय उपचार अवधि की समय-सीमा जांच"
          : "Checking 30-day notice timeline, delivery tracking, and cause of action date under NI Act",
        icon: Scale,
      },
      {
        id: "ni_presumption",
        title: isHi ? "धारा 139 विधिक उपधारणा एवं खंडन आधार" : "Analyzing Section 139 Presumption & Rebuttal Strategy",
        detail: isHi
          ? "सुरक्षा चेक, ऋण के अभाव एवं वित्तीय क्षमता पर जिरह की रूपरेखा"
          : "Assessing defences of security instrument, dispute of debt consideration, and ITR cross-examination",
        icon: BookOpen,
      },
      {
        id: "ni_relief",
        title: isHi ? "प्रक्रियात्मक रणनीति एवं अंतरिम मुआवजा आपत्ति" : "Formulating Trial Roadmap & Section 143A Objections",
        detail: isHi
          ? "धारा 91 आवेदन एवं 20% अंतरिम मुआवजे पर लिखित आपत्ति की रणनीति"
          : "Formulating defence strategy against interim compensation and summoning financial records",
        icon: Sparkles,
      }
    );
  } else {
    // General dynamic reasoning thoughts
    thoughts.push(
      {
        id: "gen_intent",
        title: isHi ? "विधिक प्रश्न एवं प्रासंगिक विधि का विश्लेषण" : "Deconstructing Legal Intent & Statutory Context",
        detail: isHi
          ? "प्रश्न के मुख्य कानूनी तत्वों, नवीन संहिताओं (BNS/BNSS/BSA) एवं लागू नियमों का निर्धारण"
          : `Deconstructing query parameters: "${query.slice(0, 50)}..." and mapping relevant statutory provisions`,
        icon: Scale,
      },
      {
        id: "gen_records",
        title: isHi ? "अधिकृत केस रिकॉर्ड एवं साक्ष्यों का मिलान" : "Correlating Authorized Case Filings & Evidence",
        detail: isHi
          ? "केस अभिलेखों से सत्यापित उद्धरणों [S1], [S2] एवं तथ्यात्मक दावों की पुष्टि"
          : "Corroborating documentary evidence anchors with verified case records",
        icon: FileCheck2,
      },
      {
        id: "gen_synthesis",
        title: isHi ? "सहानुभूतिपूर्ण विधिक परामर्श एवं अनुवर्ती कदम" : "Synthesizing Encouraging Guidance & Actionable Roadmap",
        detail: isHi
          ? "स्पष्ट, व्यावहारिक व उत्साहवर्धक समाधान, अधिकार संरक्षण एवं अगले कदम"
          : "Structuring clear, supportive legal guidance with actionable next inquiries",
        icon: Sparkles,
      }
    );
  }

  return thoughts;
}

interface ClaudeThinkingIndicatorProps {
  isGenerating?: boolean;
  durationSeconds?: number;
  language?: string;
  query?: string;
  role?: string;
  thoughts?: ThinkingThought[];
  defaultExpanded?: boolean;
  className?: string;
  compact?: boolean;
}

export function ClaudeThinkingIndicator({
  isGenerating = false,
  durationSeconds,
  language = "en",
  query = "",
  role = "",
  thoughts,
  defaultExpanded = isGenerating,
  className = "",
  compact = false,
}: ClaudeThinkingIndicatorProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);
  const [elapsed, setElapsed] = useState(0);
  const reduceMotion = useReducedMotion();

  const isHindi = language === "hi";
  const activeThoughts = thoughts || generateDynamicThinkingThoughts(query, role, language);

  // Live timer while generating
  useEffect(() => {
    if (!isGenerating) {
      if (durationSeconds != null) {
        setElapsed(durationSeconds);
      }
      return;
    }

    const start = Date.now();
    const interval = setInterval(() => {
      setElapsed((Date.now() - start) / 1000);
    }, 100);

    return () => clearInterval(interval);
  }, [isGenerating, durationSeconds]);

  const displayTime = durationSeconds != null ? durationSeconds.toFixed(1) : elapsed.toFixed(1);

  return (
    <div
      aria-busy={isGenerating || undefined}
      className={`rounded-xl border border-amber-200/70 bg-gradient-to-b from-amber-50/50 via-stone-50/40 to-amber-50/30 transition-all ${className}`}
    >
      {isGenerating && <span role="status" aria-live="polite" className="sr-only">Generating a grounded legal response</span>}
      {/* Animated Top Shimmer Line while generating */}
      {isGenerating && (
        <div className="relative h-0.5 w-full overflow-hidden rounded-t-xl bg-amber-100/60">
          <motion.div
            className="absolute inset-y-0 h-full w-2/5 bg-gradient-to-r from-transparent via-amber-500 to-transparent"
            animate={reduceMotion ? undefined : { x: ["-100%", "300%"] }}
            transition={{ duration: 1.8, repeat: Infinity, ease: "linear" }}
          />
        </div>
      )}

      {/* Header bar / Toggle Button */}
      <button
        type="button"
        onClick={() => setIsExpanded(!isExpanded)}
        className={`flex w-full items-center justify-between gap-3 text-left transition-colors hover:bg-amber-100/30 ${
          compact ? "px-3 py-2 text-xs" : "px-3.5 py-2.5 text-[12.5px]"
        }`}
        aria-expanded={isExpanded}
      >
        <div className="flex items-center gap-2">
          {/* Animated Glowing Spark / Pulse icon */}
          <div className="relative flex h-4 w-4 shrink-0 items-center justify-center">
            {isGenerating ? (
              <div className="relative flex h-4 w-4 items-center justify-center">
                <motion.span
                  aria-hidden
                  className="absolute inset-0"
                  animate={{ rotate: 360 }}
                  transition={{ duration: reduceMotion ? 6 : 1.2, repeat: Infinity, ease: "linear" }}
                >
                  <LoaderCircle className="h-4 w-4 text-amber-600" />
                </motion.span>
                <Sparkles className="relative h-2.5 w-2.5 text-amber-900" aria-hidden />
              </div>
            ) : (
              <Sparkles className="h-3.5 w-3.5 text-amber-600/80" />
            )}
          </div>

          <div className="flex items-center gap-1.5 font-medium text-stone-700">
            {isGenerating ? (
              <span className="flex items-center gap-2">
                <span className="font-semibold text-amber-950">
                  {isHindi ? `विधिक विश्लेषण प्रक्रिया जारी है (${displayTime}s)...` : `Thinking (${displayTime}s)...`}
                </span>
                {Number(displayTime) >= 4 && (
                  <span className="hidden sm:inline text-[11px] italic text-amber-800 font-normal">
                    · Synthesizing precedents & statutory provisions
                  </span>
                )}
                {role && (
                  <span className="rounded-full bg-amber-200/80 px-2 py-0.5 text-[10.5px] font-semibold text-amber-900">
                    {role}
                  </span>
                )}
              </span>
            ) : (
              <span className="flex items-center gap-2">
                <span>
                  {isHindi
                    ? `विधिक विचारणा पूर्ण (${displayTime}s · आंतरिक विचार देखें)`
                    : `Thought for ${displayTime}s · View internal legal reasoning`}
                </span>
                {role && (
                  <span className="rounded-full bg-amber-100 px-1.5 py-0.2 text-[10px] font-medium text-amber-800">
                    {role}
                  </span>
                )}
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-1.5 text-stone-400">
          <span className="text-[11px] font-normal tracking-wide">
            {isExpanded ? (isHindi ? "छिपाएं" : "Collapse") : (isHindi ? "विस्तार" : "Expand")}
          </span>
          <ChevronDown
            className={`h-3.5 w-3.5 transition-transform duration-200 ${
              isExpanded ? "rotate-180" : ""
            }`}
          />
        </div>
      </button>

      {/* Expandable Internal Reasoning Body (Accessible during and after generation) */}
      <AnimatePresence initial={false}>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.22, ease: "easeOut" }}
            className="overflow-hidden border-t border-amber-200/50 px-3.5 py-3"
          >
            <div className="space-y-3">
              {activeThoughts.map((step, idx) => {
                const IconComponent = step.icon || Sparkles;

                return (
                  <div key={step.id} className="relative flex items-start gap-2.5">
                    {/* Connecting line between steps */}
                    {idx < activeThoughts.length - 1 && (
                      <span className="absolute left-[11px] top-6 h-full w-[1.5px] bg-amber-200/70" />
                    )}

                    {/* Step Status Icon / Badge */}
                    <div className="relative z-10 flex h-5 w-5 shrink-0 items-center justify-center">
                      {isGenerating ? (
                        <div className="relative flex h-4 w-4 items-center justify-center">
                          <motion.div
                            className="absolute h-4 w-4 rounded-full border-2 border-amber-500 border-t-transparent"
                            animate={{ rotate: 360 }}
                            transition={{ duration: reduceMotion ? 5 : 1.2, repeat: Infinity, ease: "linear" }}
                          />
                          <span className="h-1.5 w-1.5 rounded-full bg-amber-600" />
                        </div>
                      ) : (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      )}
                    </div>

                    {/* Step Title & Detail */}
                    <div className="flex-1 min-w-0 pt-0.5">
                      <div className="flex items-center gap-1.5">
                        <IconComponent className="h-3 w-3 shrink-0 text-amber-700" />
                        <p className="text-[12px] font-bold text-amber-950 leading-tight">
                          {step.title}
                        </p>
                      </div>

                      <p className="mt-0.5 text-[11px] leading-relaxed text-stone-600">
                        {step.detail}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
