"""Resilient heuristic and bilingual legal document classifier.

Classifies English, Hindi, and bilingual/mixed legal documents without requiring remote GPU services.
"""

from __future__ import annotations

import re
from backend.documents.normalizer import normalize_text
from backend.ml.classification.inference.predictor import ClassificationPredictor
from backend.ml.classification.src.schemas import (
    ClassificationRequest,
    ClassificationResult,
)
from backend.agents.document_classification.heuristics import (
    is_ambiguous,
    predict_document_types,
)
from backend.knowledge_graph.nlp.hindi_legal_processor import (
    is_devanagari_text,
    classify_hindi_document_type,
)


class LocalHeuristicClassificationPredictor(ClassificationPredictor):
    """Deterministic, zero-GPU bilingual legal document classifier."""

    MODEL_VERSION = "LegalCase-heuristic-bilingual-v1"

    LABEL_MAP: dict[str, str] = {
        "judgment": "JUDGMENT",
        "order": "ORDER",
        "petition": "PETITION",
        "writ": "WRIT_PETITION",
        "bail_application": "BAIL_APPLICATION",
        "fir": "FIRST_INFORMATION_REPORT",
        "charge_sheet": "CHARGE_SHEET",
        "affidavit": "AFFIDAVIT",
        "notice": "LEGAL_NOTICE",
        "contract": "CONTRACT",
        "agreement": "AGREEMENT",
        "legal_opinion": "LEGAL_OPINION",
    }

    def predict(self, request: ClassificationRequest) -> ClassificationResult:
        raw_text = request.text or ""
        text = normalize_text(raw_text).strip()
        filename = (request.filename or "").lower().strip()
        lang_hint = (request.language or "").lower().strip()

        if not text and not filename:
            return ClassificationResult(
                label="UNKNOWN",
                confidence=0.0,
                model_version=self.MODEL_VERSION,
                needs_review=True,
                explanation="No text or filename provided.",
            )

        # 1. Analyze language distribution
        devanagari_chars = len(re.findall(r"[\u0900-\u097F]", text))
        latin_chars = len(re.findall(r"[A-Za-z]", text))
        has_devanagari = devanagari_chars >= 15 or is_devanagari_text(text)
        is_hindi_dominant = has_devanagari and (latin_chars == 0 or devanagari_chars >= latin_chars or lang_hint in ("hi", "hindi"))
        is_bilingual = has_devanagari and latin_chars >= 25

        # 2. Check bilingual/Devanagari statutory cues if text has Devanagari or is Hindi-dominant
        hindi_doc_type: str | None = None
        if has_devanagari or lang_hint in ("hi", "hindi"):
            candidate_hindi = classify_hindi_document_type(text)
            if candidate_hindi != "LEGAL_DOCUMENT":
                hindi_doc_type = candidate_hindi

        # 3. Check structural & statutory cues across all languages
        matches = predict_document_types(text) if text else []
        specificity = {
            "writ": 10,
            "bail_application": 9,
            "fir": 9,
            "charge_sheet": 9,
            "order": 8,
            "judgment": 8,
            "affidavit": 7,
            "notice": 7,
            "contract": 7,
            "agreement": 7,
            "legal_opinion": 7,
            "petition": 1,
        }
        if matches:
            is_order_header = bool(re.search(r"\b(?:order dated|interim order|final order|court order|न्यायिक आदेश)\b", text, re.IGNORECASE))
            if is_order_header and any(m.document_type == "order" for m in matches):
                matches.sort(key=lambda item: (-(item.document_type == "order"), -item.score, -item.matched_cues, -specificity.get(item.document_type, 0)))
            else:
                matches.sort(key=lambda item: (-item.score, -specificity.get(item.document_type, 0), -item.matched_cues))
        top_match = matches[0] if matches else None
        ambiguous = is_ambiguous(matches) if len(matches) >= 2 else False

        # If Hindi statutory markers found and no conflicting stronger English structural cues
        if hindi_doc_type is not None:
            # Map Hindi doc types
            mapped_hindi_label = {
                "BAIL_APPLICATION": "BAIL_APPLICATION",
                "FIRST_INFORMATION_REPORT": "FIRST_INFORMATION_REPORT",
                "CHARGE_SHEET": "CHARGE_SHEET",
                "WRIT_PETITION": "WRIT_PETITION",
                "WRITTEN_STATEMENT": "WRITTEN_STATEMENT",
                "AFFIDAVIT": "AFFIDAVIT",
                "CONTRACT": "CONTRACT",
                "AGREEMENT": "AGREEMENT",
                "LEGAL_NOTICE": "LEGAL_NOTICE",
                "LEGAL_OPINION": "LEGAL_OPINION",
                "JUDGMENT": "JUDGMENT",
                "ORDER": "ORDER",
                "LEGAL_PETITION": "PETITION",
            }.get(hindi_doc_type, hindi_doc_type)

            # High confidence if verified specific statutory markers
            conf = 0.94 if mapped_hindi_label in (
                "BAIL_APPLICATION",
                "FIRST_INFORMATION_REPORT",
                "CHARGE_SHEET",
                "WRIT_PETITION",
                "AFFIDAVIT",
            ) else 0.88

            lang_tag = "Bilingual (Hindi-English)" if is_bilingual else "Hindi (Devanagari)"
            return ClassificationResult(
                label=mapped_hindi_label,
                confidence=conf,
                model_version=self.MODEL_VERSION,
                needs_review=False,
                explanation=f"{lang_tag} legal document identified from statutory markers as {mapped_hindi_label}.",
            )

        # 4. English / Bilingual heuristic matches
        if top_match:
            mapped_label = self.LABEL_MAP.get(top_match.document_type, top_match.document_type.upper())
            base_conf = round(min(0.95, max(0.60, 0.60 + (top_match.score * 0.35))), 2)

            if ambiguous:
                base_conf = round(max(0.50, base_conf - 0.15), 2)

            needs_review = ambiguous or (base_conf < 0.70)
            lang_desc = "Bilingual" if is_bilingual else "English"
            ambiguity_note = " (ambiguous with competing candidates)" if ambiguous else ""

            return ClassificationResult(
                label=mapped_label,
                confidence=base_conf,
                model_version=self.MODEL_VERSION,
                needs_review=needs_review,
                explanation=f"Matched {top_match.matched_cues} {lang_desc} structural cues for {mapped_label}{ambiguity_note}.",
            )

        # 5. Filename cues (secondary fallback when text cues are sparse)
        filename_map = [
            ("bail", "BAIL_APPLICATION", 0.85),
            ("fir", "FIRST_INFORMATION_REPORT", 0.90),
            ("chargesheet", "CHARGE_SHEET", 0.85),
            ("charge_sheet", "CHARGE_SHEET", 0.85),
            ("writ", "WRIT_PETITION", 0.85),
            ("petition", "PETITION", 0.80),
            ("affidavit", "AFFIDAVIT", 0.85),
            ("notice", "LEGAL_NOTICE", 0.85),
            ("judgment", "JUDGMENT", 0.85),
            ("judgement", "JUDGMENT", 0.85),
            ("order", "ORDER", 0.80),
            ("contract", "CONTRACT", 0.85),
            ("agreement", "AGREEMENT", 0.85),
            ("opinion", "LEGAL_OPINION", 0.80),
        ]
        for key, fname_label, fname_conf in filename_map:
            if key in filename:
                return ClassificationResult(
                    label=fname_label,
                    confidence=fname_conf,
                    model_version=self.MODEL_VERSION,
                    needs_review=False,
                    explanation=f"Identified from document filename cue as {fname_label}.",
                )

        # 6. Fallback for generic legal documents without distinct cues
        return ClassificationResult(
            label="LEGAL_DOCUMENT",
            confidence=0.45,
            model_version=self.MODEL_VERSION,
            needs_review=True,
            explanation="General legal document (no specific statutory or structural cues matched; review recommended).",
        )
