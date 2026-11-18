from __future__ import annotations

from backend.rag.prompts.case_chat import CASE_CHAT_SYSTEM_PROMPT
from backend.rag.prompts.query_intent import LegalQueryIntent, QueryAnalysis


class AdaptivePromptBuilder:
    _INTENT_DIRECTIVES = {
        LegalQueryIntent.STATUTORY: (
            "\n\n### STATUTORY ANALYSIS DIRECTIVE\n"
            "1. Statutory Crosswalk: Map applicable older codes (IPC, CrPC, IEA) to modern codes (BNS, BNSS, BSA) where relevant.\n"
            "2. Statutory Ingredients: Break down the statutory provision into its exact legal elements.\n"
            "3. Application to Record: Evaluate which ingredients are substantiated by the cited evidence and which remain unestablished."
        ),
        LegalQueryIntent.EVIDENTIARY: (
            "\n\n### EVIDENTIARY ANALYSIS DIRECTIVE\n"
            "1. Chronological Timeline: Chart key witness statements, panchnama records, and FIR entries in strict temporal order.\n"
            "2. Deposition & Statement Fidelity: Attribute specific claims to specific witnesses or exhibits with exact citations ([S1], [S2]).\n"
            "3. Evidentiary Contradictions: Note inconsistencies, gaps in chain of custody, or lack of independent corroboration."
        ),
        LegalQueryIntent.STRATEGY: (
            "\n\n### STRATEGY & DEFENSE DIRECTIVE\n"
            "1. Procedural Posture: Clarify the current legal forum, jurisdiction, and procedural stage.\n"
            "2. Legal Contentions: Present substantive grounds (e.g., parity, delay in FIR, lack of overt act, statutory bars).\n"
            "3. Strategic Risks & Precedents: Highlight prosecution counter-arguments and relevant high court/Supreme Court doctrines."
        ),
        LegalQueryIntent.SUMMARY: (
            "\n\n### CASE SUMMARY DIRECTIVE\n"
            "1. Executive Brief: Succinct overview of the case, forum, and nature of dispute.\n"
            "2. Key Parties & Roles: Complainant/victim, accused/petitioners, and investigative officers.\n"
            "3. Core Charges & Status: Sections invoked, current stage (FIR, charge-sheet, trial, appeal)."
        ),
        LegalQueryIntent.DRAFTING: (
            "\n\n### LEGAL DOCUMENT DRAFTING & TEMPLATE DIRECTIVE\n"
            "1. Formal Pleading Conventions: Draft a comprehensive, professionally structured legal petition, notice, or affidavit.\n"
            "   - Header: Forum / Hon'ble Court Designation\n"
            "   - Case Title & Cause Details: FIR No., P.S., Offence Sections, District\n"
            "   - Memo of Parties: Petitioner / Applicant vs. Respondent / State\n"
            "   - Synopsis & Chronological List of Dates\n"
            "   - Ground-by-Ground Numbered Assertions citing facts of record [S1], [S2]\n"
            "   - Specific Prayer Clause: Clearly articulated prayers for interim and final relief\n"
            "   - Verification & Affidavit Clause\n"
            "2. Custom Template Execution: If the user supplied an existing template or format, strictly adopt that structure and fill all placeholders using the verified case facts.\n"
            "3. Supportive Demeanor: Provide encouraging, actionable advice on document filing prerequisites (court fee, annexures, process fee)."
        ),
        LegalQueryIntent.GENERAL: (
            "\n\n### GENERAL LEGAL ANALYSIS DIRECTIVE\n"
            "1. Provide a direct, authoritative legal explanation strictly anchored to the supplied evidence.\n"
            "2. Maintain clear distinction between evidentiary facts and judicial commentary."
        ),
    }

    _HINDI_GLOSSARY_PROMPT = (
        "\n\n### HINDI/HINGLISH LEGAL VOCABULARY GUIDANCE\n"
        "When responding in Hindi or Hinglish, use accepted Indian legal terminology with Devanagari/Latin equivalents:\n"
        "- Bail: Zamanat (जमानत)\n"
        "- Accused: Abhiyokta / Aaropi (अभियुक्त / आरोपी)\n"
        "- Complainant: Shikayatkarta (शिकायतकर्ता)\n"
        "- Witness: Gawah / Sakshi (गवाह / साक्षी)\n"
        "- Statement: Bayan / Kathan (बयान / कथन)\n"
        "- Charge-sheet: Aarop-Patra (आरोप-पत्र)\n"
        "- Cross-examination: Jerah (जिरह)\n"
        "- Maintainability: Poshanayata (पोषणीयता)\n"
        "- FIR: Prathamik Suchna Report (प्राथमिकी / एफआईआर)\n"
        "Keep statutory references (e.g., Section 103 BNS) in standard alphanumeric format."
    )

    _FOLLOW_UP_DIRECTIVE = (
        "\n\n### INQUIRY CONTINUATION DIRECTIVE\n"
        "At the conclusion of your response, always append exactly 2-3 logical, context-relevant follow-up questions under the heading:\n"
        "### Suggested Next Inquiries\n"
        "- [First specific evidentiary, statutory, or tactical question]\n"
        "- [Second specific evidentiary, statutory, or tactical question]\n"
        "- [Third specific evidentiary, statutory, or tactical question]"
    )

    @classmethod
    def build_prompts(
        cls,
        *,
        analysis: QueryAnalysis,
        query: str,
        evidence_context: str,
        case_id: str,
    ) -> tuple[str, str]:
        # 1. System Prompt Construction
        system_parts = [CASE_CHAT_SYSTEM_PROMPT]
        intent_directive = cls._INTENT_DIRECTIVES.get(analysis.intent, cls._INTENT_DIRECTIVES[LegalQueryIntent.GENERAL])
        system_parts.append(intent_directive)

        if analysis.language.lower() in ("hi", "hindi", "hinglish"):
            system_parts.append(cls._HINDI_GLOSSARY_PROMPT)

        system_parts.append(cls._FOLLOW_UP_DIRECTIVE)
        system_prompt = "\n".join(system_parts)

        # 2. User Prompt Construction
        lang_str = "Hindi (हिन्दी)" if analysis.language == "hi" else ("Hinglish" if analysis.language == "hinglish" else "English")
        user_prompt = (
            f"Case Identifier: {case_id}\n"
            f"Target Language: {lang_str}\n"
            f"Query Archetype: {analysis.intent.value.upper()}\n\n"
            f"User Question:\n{query.strip()}\n\n"
            f"Available Evidence Context:\n{evidence_context.strip() if evidence_context else 'No documentary evidence available.'}\n\n"
            f"Please deliver your answer strictly following the system guidelines, attaching citations like [S1] where facts appear."
        )

        return system_prompt, user_prompt
