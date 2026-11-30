"""High-precision Indian legal provision identification and validation pipeline.

Identifies applicable legal sections across Indian penal, procedural, civil,
commercial, and constitutional law in English and Devanagari Hindi.
Validates references against authoritative statutory limits, distinguishes
historical legislation from 2023 enacted statutes (BNS, BNSS, BSA), maps
outdated references, computes deterministic confidence scores, provides
multi-label classification, and extracts traceable textual evidence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from backend.legal_sources.statutory_crosswalk import (
    StatutoryEra,
    get_constitution_article,
    resolve_provision,
)


@dataclass(frozen=True)
class StatuteAuthority:
    """Authoritative legal statute boundary metadata."""

    code: str
    name_en: str
    name_hi: str
    era: str  # CURRENT_2023, HISTORICAL_REPEALED, ACTIVE_STANDING
    max_section: int
    repealed_by: Optional[str] = None
    default_domain: str = "criminal"
    primary_category: str = "penal"


# Authoritative boundaries defined by Parliament of India / Central Acts
AUTHORITATIVE_STATUTES: Dict[str, StatuteAuthority] = {
    "IPC": StatuteAuthority(
        code="IPC",
        name_en="Indian Penal Code, 1860",
        name_hi="भारतीय दंड संहिता, 1860",
        era="HISTORICAL_REPEALED",
        max_section=511,
        repealed_by="Bharatiya Nyaya Sanhita, 2023 (BNS)",
        default_domain="criminal",
        primary_category="penal",
    ),
    "BNS": StatuteAuthority(
        code="BNS",
        name_en="Bharatiya Nyaya Sanhita, 2023",
        name_hi="भारतीय न्याय संहिता, 2023",
        era="CURRENT_2023",
        max_section=358,
        default_domain="criminal",
        primary_category="penal",
    ),
    "CrPC": StatuteAuthority(
        code="CrPC",
        name_en="Code of Criminal Procedure, 1973",
        name_hi="दंड प्रक्रिया संहिता, 1973",
        era="HISTORICAL_REPEALED",
        max_section=484,
        repealed_by="Bharatiya Nagarik Suraksha Sanhita, 2023 (BNSS)",
        default_domain="criminal",
        primary_category="procedural",
    ),
    "BNSS": StatuteAuthority(
        code="BNSS",
        name_en="Bharatiya Nagarik Suraksha Sanhita, 2023",
        name_hi="भारतीय नागरिक सुरक्षा संहिता, 2023",
        era="CURRENT_2023",
        max_section=531,
        default_domain="criminal",
        primary_category="procedural",
    ),
    "IEA": StatuteAuthority(
        code="IEA",
        name_en="Indian Evidence Act, 1872",
        name_hi="भारतीय साक्ष्य अधिनियम, 1872",
        era="HISTORICAL_REPEALED",
        max_section=167,
        repealed_by="Bharatiya Sakshya Adhiniyam, 2023 (BSA)",
        default_domain="criminal",
        primary_category="evidence",
    ),
    "BSA": StatuteAuthority(
        code="BSA",
        name_en="Bharatiya Sakshya Adhiniyam, 2023",
        name_hi="भारतीय साक्ष्य अधिनियम, 2023",
        era="CURRENT_2023",
        max_section=170,
        default_domain="criminal",
        primary_category="evidence",
    ),
    "CONST": StatuteAuthority(
        code="CONST",
        name_en="Constitution of India, 1950",
        name_hi="भारत का संविधान, 1950",
        era="ACTIVE_STANDING",
        max_section=395,
        default_domain="constitutional",
        primary_category="constitutional",
    ),
    "CPC": StatuteAuthority(
        code="CPC",
        name_en="Code of Civil Procedure, 1908",
        name_hi="सिविल प्रक्रिया संहिता, 1908",
        era="ACTIVE_STANDING",
        max_section=158,
        default_domain="civil_procedure",
        primary_category="procedural",
    ),
    "NIA": StatuteAuthority(
        code="NIA",
        name_en="Negotiable Instruments Act, 1881",
        name_hi="परक्राम्य लिखत अधिनियम, 1881",
        era="ACTIVE_STANDING",
        max_section=148,
        default_domain="commercial",
        primary_category="commercial",
    ),
    "POCSO": StatuteAuthority(
        code="POCSO",
        name_en="Protection of Children from Sexual Offences Act, 2012",
        name_hi="लैंगिक अपराधों से बालकों का संरक्षण अधिनियम, 2012",
        era="ACTIVE_STANDING",
        max_section=46,
        default_domain="criminal",
        primary_category="special_statute",
    ),
    "NDPS": StatuteAuthority(
        code="NDPS",
        name_en="Narcotic Drugs and Psychotropic Substances Act, 1985",
        name_hi="स्वापक औषधि और मनःप्रभावी पदार्थ अधिनियम, 1985",
        era="ACTIVE_STANDING",
        max_section=83,
        default_domain="criminal",
        primary_category="special_statute",
    ),
    "PCA": StatuteAuthority(
        code="PCA",
        name_en="Prevention of Corruption Act, 1988",
        name_hi="भ्रष्टाचार निवारण अधिनियम, 1988",
        era="ACTIVE_STANDING",
        max_section=31,
        default_domain="criminal",
        primary_category="special_statute",
    ),
    "CCA": StatuteAuthority(
        code="CCA",
        name_en="Commercial Courts Act, 2015",
        name_hi="वाणिज्यिक न्यायालय अधिनियम, 2015",
        era="ACTIVE_STANDING",
        max_section=23,
        default_domain="commercial",
        primary_category="commercial",
    ),
    "ARB": StatuteAuthority(
        code="ARB",
        name_en="Arbitration and Conciliation Act, 1996",
        name_hi="माध्यस्थम और सुलह अधिनियम, 1996",
        era="ACTIVE_STANDING",
        max_section=86,
        default_domain="commercial",
        primary_category="commercial",
    ),
    "LIM": StatuteAuthority(
        code="LIM",
        name_en="Limitation Act, 1963",
        name_hi="परिसीमा अधिनियम, 1963",
        era="ACTIVE_STANDING",
        max_section=32,
        default_domain="civil_procedure",
        primary_category="procedural",
    ),
}

# Aliases mapped to standardized act codes
ACT_ALIASES: Dict[str, str] = {
    # IPC
    "ipc": "IPC",
    "i.p.c.": "IPC",
    "indian penal code": "IPC",
    "भा.दं.सं.": "IPC",
    "भादंसं": "IPC",
    "आईपीसी": "IPC",
    "भारतीय दंड संहिता": "IPC",
    # BNS
    "bns": "BNS",
    "b.n.s.": "BNS",
    "bharatiya nyaya sanhita": "BNS",
    "bhartiya nyaya sanhita": "BNS",
    "बीएनएस": "BNS",
    "भारतीय न्याय संहिता": "BNS",
    # CrPC
    "crpc": "CrPC",
    "cr.p.c.": "CrPC",
    "cr p c": "CrPC",
    "code of criminal procedure": "CrPC",
    "criminal procedure code": "CrPC",
    "दं.प्र.सं.": "CrPC",
    "दंप्रसं": "CrPC",
    "सीआरपीसी": "CrPC",
    "दंड प्रक्रिया संहिता": "CrPC",
    # BNSS
    "bnss": "BNSS",
    "b.n.s.s.": "BNSS",
    "bharatiya nagarik suraksha sanhita": "BNSS",
    "bhartiya nagarik suraksha sanhita": "BNSS",
    "बीएनएसएस": "BNSS",
    "भारतीय नागरिक सुरक्षा संहिता": "BNSS",
    # IEA
    "iea": "IEA",
    "i.e.a.": "IEA",
    "evidence act": "IEA",
    "indian evidence act": "IEA",
    "साक्ष्य अधिनियम": "IEA",
    "भारतीय साक्ष्य अधिनियम": "IEA",
    # BSA
    "bsa": "BSA",
    "b.s.a.": "BSA",
    "bharatiya sakshya adhiniyam": "BSA",
    "bhartiya sakshya adhiniyam": "BSA",
    "बीएसए": "BSA",
    # CPC
    "cpc": "CPC",
    "c.p.c.": "CPC",
    "code of civil procedure": "CPC",
    "civil procedure code": "CPC",
    "सि.प्र.सं.": "CPC",
    "सीपीसी": "CPC",
    "सिविल प्रक्रिया संहिता": "CPC",
    # NIA
    "ni act": "NIA",
    "n.i. act": "NIA",
    "negotiable instruments act": "NIA",
    "negotiable instrument act": "NIA",
    "परक्राम्य लिखत अधिनियम": "NIA",
    "एनआई एक्ट": "NIA",
    # Constitution
    "constitution": "CONST",
    "constitution of india": "CONST",
    "indian constitution": "CONST",
    "संविधान": "CONST",
    "भारत का संविधान": "CONST",
    # Special Statutes
    "pocso": "POCSO",
    "pocso act": "POCSO",
    "पॉक्सो": "POCSO",
    "ndps": "NDPS",
    "ndps act": "NDPS",
    "एनडीपीएस": "NDPS",
    "pc act": "PCA",
    "prevention of corruption act": "PCA",
    "commercial courts act": "CCA",
    "arbitration act": "ARB",
    "arbitration and conciliation act": "ARB",
    "limitation act": "LIM",
}

# Regex alias group
_ESCAPED_ALIASES = sorted([re.escape(k) for k in ACT_ALIASES.keys()], key=len, reverse=True)
_ACT_REGEX_FRAGMENT = r"(?:" + "|".join(_ESCAPED_ALIASES) + r")"

# Multi-label taxonomy keywords
TAXONOMY_KEYWORDS: Dict[str, list[str]] = {
    "bail": ["bail", "anticipatory", "remand", "custody", "surety", "जमानत", "अग्रिम जमानत", "हिरासत"],
    "homicide": ["murder", "death", "culpable homicide", "negligence", "killing", "हत्या", "मृत्यु"],
    "property_crime": ["theft", "cheating", "fraud", "stolen", "misappropriation", "extortion", "चोरी", "छल", "धोखाधड़ी"],
    "crimes_against_women": ["rape", "cruelty", "modesty", "harassment", "dowry", "बलात्कार", "क्रूरता", "दहेज"],
    "conspiracy": ["conspiracy", "common intention", "abetment", "षड्यंत्र", "सामान्य आशय"],
    "electronic_evidence": ["electronic", "digital", "certificate", "computer", "phone", "इलेक्ट्रॉनिक"],
    "quashing": ["quash", "inherent powers", "abuse of process", "निरस्त"],
    "injunction": ["injunction", "stay", "interim relief", "व्यादेश", "रोक"],
    "cheque_bounce": ["cheque", "dishonour", "insufficient", "अनादर", "चेक"],
    "writ_remedy": ["writ", "mandamus", "habeas corpus", "certiorari", "quashing", "रिट"],
}


class ProvisionIdentifier:
    """Identify, map, classify, and validate Indian legal provisions."""

    def __init__(self) -> None:
        self._compiled_regexes()

    def _compiled_regexes(self) -> None:
        # Pattern 1: Section <num> [of/in/,] <Act>  (e.g., "Section 302 IPC", "Sec. 438 of Cr.P.C.", "धारा 302 भा.दं.सं.")
        self._pat_sec_act = re.compile(
            rf"(?:^|[\s,;:\(\)\[\]])(?:under\s+)?(?P<full>(?:Section|Sec\.?|धारा|अनुभाग|u/s)\s+"
            rf"([0-9]{{1,4}}[A-Za-zक-ह]?(?:\s*\([0-9A-Za-z]+\))*)"
            rf"(?:\s*(?:of\s+the|of|,|under|के\s+तहत|के\s+अधीन|का|के|की)?\s*({_ACT_REGEX_FRAGMENT})))"
            rf"(?=[\s,;:\.।\(\)\[\]]|$)",
            re.IGNORECASE,
        )

        # Pattern 2: <Act> [Section/Sec] <num>  (e.g., "IPC Section 302", "भा.दं.सं. की धारा 302")
        self._pat_act_sec = re.compile(
            rf"(?:^|[\s,;:\(\)\[\]])(?P<full>({_ACT_REGEX_FRAGMENT})\s*(?:की|के|का)?\s*"
            rf"(?:Section|Sec\.?|धारा|अनुभाग)?\s*"
            rf"([0-9]{{1,4}}[A-Za-zक-ह]?(?:\s*\([0-9A-Za-z]+\))*))"
            rf"(?=[\s,;:\.।\(\)\[\]]|$)",
            re.IGNORECASE,
        )

        # Pattern 3: Constitutional Articles (e.g., "Article 14 of the Constitution", "अनुच्छेद 226")
        self._pat_const_article = re.compile(
            rf"(?:^|[\s,;:\(\)\[\]])(?:under\s+)?(?P<full>(?:Article|Art\.?|अनुच्छेद)\s+"
            rf"([0-9]{{1,3}}[A-Za-zक-ह]?)"
            rf"(?:\s*(?:of\s+the\s+Constitution(?:\s+of\s+India)?|of\s+Constitution|संविधान)?))"
            rf"(?=[\s,;:\.।\(\)\[\]]|$)",
            re.IGNORECASE,
        )

        # Pattern 4: CPC Orders & Rules (e.g., "Order 39 Rule 1 and 2 CPC", "Order VII Rule 11")
        self._pat_cpc_order = re.compile(
            rf"(?:^|[\s,;:\(\)\[\]])(?:under\s+)?(?P<full>Order\s+([A-Za-z0-9]+)(?:\s+Rule\s+([0-9A-Za-z,\s]+))?"
            rf"(?:\s*(?:of\s+the|of|,)?\s*({_ACT_REGEX_FRAGMENT}))?)"
            rf"(?=[\s,;:\.।\(\)\[\]]|$)",
            re.IGNORECASE,
        )

        # Pattern 5: Bare statutory sections in proximity with leading context (e.g., "r/w Section 34", "Section 120B")
        self._pat_bare_sec = re.compile(
            rf"(?:^|[\s,;:\(\)\[\]])(?:r/w|read\s+with|and|&|एवं|तथा)?\s*"
            rf"(?P<full>(?:Section|Sec\.?|धारा)\s+([0-9]{{1,4}}[A-Za-zक-ह]?(?:\s*\([0-9A-Za-z]+\))*))"
            rf"(?=[\s,;:\.।\(\)\[\]]|$)",
            re.IGNORECASE,
        )

    def identify(
        self,
        text: str,
        *,
        min_confidence: float = 0.40,
        filter_invalid: bool = True,
    ) -> list[dict]:
        """Identify and extract legal provisions from text.

        Returns structured dictionaries containing exact evidence offsets,
        authoritative validation, multi-label classifications, and
        historical vs 2023 statutory crosswalk counterparts.
        """
        if not text or not text.strip():
            return []

        provisions: list[dict] = []
        seen_keys: set[str] = set()

        # Step 1: Detect explicit Section + Act mentions (Forward: Sec X Act)
        for match in self._pat_sec_act.finditer(text):
            sec_raw = match.group(2).strip()
            act_raw = match.group(3).strip().lower()
            act_code = ACT_ALIASES.get(act_raw)
            if not act_code:
                continue

            clean_sec = self._clean_section_number(sec_raw)
            item = self._build_provision_record(
                text=text,
                match_span=(match.start("full"), match.end("full")),
                raw_match=match.group("full"),
                act_code=act_code,
                section=clean_sec,
                syntax_type="explicit_sec_act",
            )
            if item and self._should_keep(item, seen_keys, min_confidence, filter_invalid):
                provisions.append(item)

        # Step 2: Detect Act + Section mentions (Reverse: Act Sec X)
        for match in self._pat_act_sec.finditer(text):
            act_raw = match.group(2).strip().lower()
            sec_raw = match.group(3).strip()
            act_code = ACT_ALIASES.get(act_raw)
            if not act_code:
                continue

            clean_sec = self._clean_section_number(sec_raw)
            item = self._build_provision_record(
                text=text,
                match_span=(match.start("full"), match.end("full")),
                raw_match=match.group("full"),
                act_code=act_code,
                section=clean_sec,
                syntax_type="explicit_act_sec",
            )
            if item and self._should_keep(item, seen_keys, min_confidence, filter_invalid):
                provisions.append(item)

        # Step 3: Detect Constitutional Articles
        for match in self._pat_const_article.finditer(text):
            art_raw = match.group(2).strip()
            clean_art = self._clean_section_number(art_raw)
            raw_match = match.group("full")
            has_explicit_const = bool(re.search(r"Constitution|संविधान", raw_match, re.I))

            item = self._build_provision_record(
                text=text,
                match_span=(match.start("full"), match.end("full")),
                raw_match=raw_match,
                act_code="CONST",
                section=clean_art,
                syntax_type="constitutional_article",
                explicit_act=has_explicit_const,
            )
            if item and self._should_keep(item, seen_keys, min_confidence, filter_invalid):
                provisions.append(item)

        # Step 4: Detect CPC Orders
        for match in self._pat_cpc_order.finditer(text):
            order_num = match.group(2).strip()
            rule_num = match.group(3).strip() if match.group(3) else None
            act_candidate = match.group(4)
            has_cpc = bool(act_candidate and ACT_ALIASES.get(act_candidate.lower()) == "CPC")
            order_sec = f"Order {order_num}" + (f" Rule {rule_num}" if rule_num else "")

            item = self._build_provision_record(
                text=text,
                match_span=(match.start("full"), match.end("full")),
                raw_match=match.group("full"),
                act_code="CPC",
                section=order_sec,
                syntax_type="cpc_order",
                explicit_act=has_cpc,
            )
            if item and self._should_keep(item, seen_keys, min_confidence, filter_invalid):
                provisions.append(item)

        # Step 5: Contextual Inferred Bare Sections (e.g., "read with Section 34")
        if provisions:
            # Inherit predominant act context from nearest preceding provision
            for match in self._pat_bare_sec.finditer(text):
                m_start, m_end = match.start("full"), match.end("full")
                # Check if this span overlaps with any existing provision
                if any(not (m_end <= p["char_start"] or m_start >= p["char_end"]) for p in provisions):
                    continue

                sec_raw = match.group(2).strip()
                clean_sec = self._clean_section_number(sec_raw)

                # Find closest preceding provision within 300 characters
                closest_prev = None
                min_dist = float("inf")
                for p in provisions:
                    if p["char_end"] <= m_start:
                        dist = m_start - p["char_end"]
                        if dist < min_dist and dist <= 300:
                            min_dist = dist
                            closest_prev = p

                if closest_prev:
                    act_code = closest_prev.get("act_code") or "IPC"
                    item = self._build_provision_record(
                        text=text,
                        match_span=(m_start, m_end),
                        raw_match=match.group("full"),
                        act_code=act_code,
                        section=clean_sec,
                        syntax_type="contextual_bare_sec",
                        explicit_act=False,
                    )
                    if item and self._should_keep(item, seen_keys, min_confidence, filter_invalid):
                        provisions.append(item)

        # Sort provisions by text appearance order
        provisions.sort(key=lambda x: x["char_start"])
        return provisions

    def _should_keep(
        self,
        item: dict,
        seen_keys: set[str],
        min_confidence: float,
        filter_invalid: bool,
    ) -> bool:
        """Filter duplicates, unsupported hallucinated sections, and low confidence."""
        if filter_invalid and not item.get("is_authoritative_valid", True):
            return False

        if item.get("confidence", 0.0) < min_confidence:
            return False

        dedup_key = f"{item['act_code']}:{item['section']}:{item['char_start']}"
        if dedup_key in seen_keys:
            return False

        seen_keys.add(dedup_key)
        return True

    def _clean_section_number(self, sec: str) -> str:
        """Normalize section string format."""
        s = re.sub(r"\s+", "", sec)
        return s.upper()

    def _extract_numeric_section(self, sec: str) -> Optional[int]:
        """Extract primary integer number from section/order for boundary checking."""
        m = re.search(r"\d+", sec)
        return int(m.group(0)) if m else None

    def validate_statutory_bounds(self, act_code: str, section: str) -> Tuple[bool, str]:
        """Validate provision against authoritative parliamentary enactment limits."""
        authority = AUTHORITATIVE_STATUTES.get(act_code)
        if not authority:
            return False, f"Unknown statute authority: {act_code}"

        num = self._extract_numeric_section(section)
        if num is None:
            return False, f"Could not determine numeric section from: {section}"

        if num < 1 or num > authority.max_section:
            return False, (
                f"Section {num} exceeds maximum statutory limit of "
                f"Section {authority.max_section} for {authority.name_en}."
            )

        return True, f"Verified within authoritative boundaries (1-{authority.max_section}) of {authority.code}."

    def _build_provision_record(
        self,
        text: str,
        match_span: Tuple[int, int],
        raw_match: str,
        act_code: str,
        section: str,
        syntax_type: str,
        explicit_act: bool = True,
    ) -> Optional[dict]:
        """Construct verified, traceable provision object with crosswalk and taxonomy."""
        authority = AUTHORITATIVE_STATUTES.get(act_code)
        if not authority:
            return None

        # Authoritative boundary validation
        is_valid, val_reason = self.validate_statutory_bounds(act_code, section)

        # Context evidence extraction (100 chars before, 100 chars after)
        start_idx, end_idx = match_span
        snippet_start = max(0, start_idx - 100)
        snippet_end = min(len(text), end_idx + 100)
        evidence_snippet = text[snippet_start:snippet_end].replace("\n", " ").strip()
        if snippet_start > 0:
            evidence_snippet = "..." + evidence_snippet
        if snippet_end < len(text):
            evidence_snippet = evidence_snippet + "..."

        # Provision Mapping & Historical vs 2023 Enacted Legislation
        is_historical = (authority.era == "HISTORICAL_REPEALED")
        is_current = (authority.era == "CURRENT_2023")
        current_eq: Optional[str] = None
        historical_eq: Optional[str] = None
        offense_title: Optional[str] = None
        key_ingredients: list[str] = []

        if is_historical:
            # Map historic (IPC/CrPC/IEA) -> 2023 (BNS/BNSS/BSA)
            mapping = resolve_provision(act_code, section, StatutoryEra.NEW_2023)
            if mapping:
                current_eq = f"Section {mapping.target_section} {mapping.target_statute}"
                offense_title = mapping.offense_title
                key_ingredients = mapping.key_ingredients
            else:
                current_eq = f"Corresponding section under {authority.repealed_by or '2023 Enacted Code'}"

        elif is_current:
            # Map 2023 (BNS/BNSS/BSA) -> historic counterpart for precedent retrieval
            mapping = resolve_provision(act_code, section, StatutoryEra.OLD_HISTORIC)
            if mapping:
                historical_eq = f"Section {mapping.target_section} {mapping.target_statute}"
                offense_title = mapping.offense_title
                key_ingredients = mapping.key_ingredients

        elif act_code == "CONST":
            art_meta = get_constitution_article(section)
            if art_meta:
                offense_title = art_meta.title
                key_ingredients = [art_meta.summary]

        # Multi-Label Classification
        labels = self._classify_multilabel(
            act_code=act_code,
            section=section,
            offense_title=offense_title,
            context=evidence_snippet,
            authority=authority,
        )

        # Deterministic Confidence Scoring
        confidence = self._compute_confidence(
            syntax_type=syntax_type,
            explicit_act=explicit_act,
            is_valid=is_valid,
            has_corroboration=any(k in evidence_snippet.lower() for k in labels),
            has_crosswalk=bool(current_eq or historical_eq or offense_title),
        )

        citation_str = f"Section {section} {authority.code}" if act_code != "CONST" else f"Article {section}"

        return {
            # Backward-compatible schema fields
            "provision_type": authority.default_domain,
            "text": raw_match,
            "citation": citation_str,
            "relevance_score": confidence,
            # Audit & Precision Metadata
            "act_code": authority.code,
            "act_name": authority.name_en,
            "act_name_hi": authority.name_hi,
            "section": section,
            "statute_era": authority.era,
            "is_historical": is_historical,
            "is_current": is_current,
            "repealed_by": authority.repealed_by,
            "current_equivalent": current_eq,
            "historical_equivalent": historical_eq,
            "offense_or_subject": offense_title,
            "key_ingredients": key_ingredients,
            "labels": labels,
            "confidence": confidence,
            "char_start": start_idx,
            "char_end": end_idx,
            "evidence_snippet": evidence_snippet,
            "is_authoritative_valid": is_valid,
            "validation_source": "India Code & Parliament Central Acts Official Registry",
            "validation_notes": val_reason,
        }

    def _classify_multilabel(
        self,
        act_code: str,
        section: str,
        offense_title: Optional[str],
        context: str,
        authority: StatuteAuthority,
    ) -> list[str]:
        """Generate comprehensive multi-label classification tags."""
        labels: list[str] = [authority.default_domain, authority.primary_category]

        # Era tag
        if authority.era == "HISTORICAL_REPEALED":
            labels.append("historical_legislation")
        elif authority.era == "CURRENT_2023":
            labels.append("current_enacted_2023")
        else:
            labels.append("standing_statute")

        ctx_lower = (context + " " + (offense_title or "")).lower()

        # Subject-matter and procedural tags
        for tag, keywords in TAXONOMY_KEYWORDS.items():
            if any(kw in ctx_lower for kw in keywords):
                labels.append(tag)

        # Section-specific specificities
        if act_code in ("CrPC", "BNSS") and section in ("437", "438", "439", "480", "482", "483"):
            labels.extend(["bail_proceeding", "personal_liberty"])
        if act_code in ("CrPC", "BNSS") and section in ("154", "173", "193"):
            labels.extend(["investigation", "police_report"])
        if act_code in ("CrPC", "BNSS") and section in ("482", "528"):
            labels.extend(["inherent_powers", "quashing_pleading"])
        if act_code in ("IPC", "BNS") and section in ("302", "307", "103(1)", "109"):
            labels.extend(["heinous_crime", "trial_by_sessions"])
        if act_code in ("IEA", "BSA") and section in ("65B", "63"):
            labels.extend(["electronic_certificate", "evidence_admissibility"])
        if act_code == "NIA" and section in ("138", "139"):
            labels.extend(["cheque_dishonour", "commercial_prosecution"])
        if act_code == "CONST" and section in ("32", "226"):
            labels.extend(["writ_jurisdiction", "constitutional_remedy"])

        # Deduplicate preserving order
        seen = set()
        deduped = []
        for lbl in labels:
            if lbl not in seen:
                seen.add(lbl)
                deduped.append(lbl)

        return deduped

    def _compute_confidence(
        self,
        syntax_type: str,
        explicit_act: bool,
        is_valid: bool,
        has_corroboration: bool,
        has_crosswalk: bool,
    ) -> float:
        """Compute transparent, deterministic confidence score (0.0 to 1.0)."""
        if not is_valid:
            return 0.0

        if syntax_type == "explicit_sec_act":
            score = 0.94 if explicit_act else 0.85
        elif syntax_type == "explicit_act_sec":
            score = 0.92
        elif syntax_type == "constitutional_article":
            score = 0.95 if explicit_act else 0.86
        elif syntax_type == "cpc_order":
            score = 0.92 if explicit_act else 0.80
        elif syntax_type == "contextual_bare_sec":
            score = 0.72
        else:
            score = 0.70

        if has_corroboration:
            score += 0.04

        if has_crosswalk:
            score += 0.02

        return min(0.99, round(score, 2))
