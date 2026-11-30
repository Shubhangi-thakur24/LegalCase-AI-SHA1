"""Bilingual rule-based and regex legal NER predictor.

Extracts core legal entities across English and Devanagari Hindi text
without requiring heavy deep learning checkpoints or remote servers.
"""

from __future__ import annotations

import re
from backend.ml.ner.src.schemas import EntitySpan, NERRequest, NERResult


class LocalRuleNERPredictor:
    """Deterministic legal entity extractor for English and Hindi."""

    MODEL_VERSION = "LegalCase-rule-ner-bilingual-v1"

    # Patterns with (regex, label, confidence)
    PATTERNS = [
        # Statutes & Sections (English)
        (r"\b(?:Section|Sec\.|u/s|U/S)\s+([0-9]+[A-Za-z]*(?:\([0-9A-Za-z]+\))*)", "SECTION", 0.95),
        (r"\b(?:Indian Penal Code|IPC|Code of Criminal Procedure|CrPC|Indian Evidence Act|IEA|Bharatiya Nyaya Sanhita|BNS|Bharatiya Nagarik Suraksha Sanhita|BNSS|Bharatiya Sakshya Adhiniyam|BSA|Constitution of India)\b", "STATUTE", 0.95),
        (r"\b(?:Article|Art\.)\s+([0-9]+[A-Za-z]*)", "CONSTITUTIONAL_ARTICLE", 0.95),

        # Courts (English)
        (r"\b(?:Supreme Court of India|Supreme Court|High Court of [A-Za-z]+|High Court|District Court|Sessions Court|Magistrate Court)\b", "COURT", 0.90),

        # Statutes & Sections (Hindi Devanagari)
        (r"(?:धारा|कलम)\s+([0-9०-९]+[क-हA-Za-z]*(?:\([0-9A-Za-z०-९]+\))*)", "SECTION", 0.95),
        (r"(?:भा\.दं\.सं\.|भारतीय दंड संहिता|बीएनएस|भारतीय न्याय संहिता|सीआरपीसी|बीएनएसएस|भारतीय नागरिक सुरक्षा संहिता|साक्ष्य अधिनियम|बीएसए|भारतीय संविधान)", "STATUTE", 0.95),
        (r"(?:अनुच्छेद)\s+([0-9०-९]+[क-हA-Za-z]*)", "CONSTITUTIONAL_ARTICLE", 0.95),

        # Courts (Hindi)
        (r"(?:सर्वोच्च न्यायालय|उच्च न्यायालय|सत्र न्यायालय|जिला न्यायालय|न्यायिक दंडाधिकारी)", "COURT", 0.90),

        # Police Station & Crime No (Hindi & English)
        (r"(?:थाना|Police Station)\s*[:\-]?\s*([^\n,;]{2,40})", "POLICE_STATION", 0.88),
        (r"(?:मुकदमा अपराध संख्या|मु\.अ\.सं\.|FIR No\.|Crime No\.)\s*[:\-]?\s*([0-9A-Za-z/०-९\-]+)", "CASE_NUMBER", 0.92),

        # Dates
        (r"\b(?:[0-3]?[0-9][/\-.][0-1]?[0-9][/\-.](?:19|20)[0-9]{2})\b", "DATE", 0.85),
    ]

    def predict(self, request: NERRequest) -> NERResult:
        text = request.text
        if not text or not text.strip():
            return NERResult(entities=(), model_version=self.MODEL_VERSION, needs_review=False)

        spans: list[EntitySpan] = []
        occupied: set[int] = set()

        for pattern, label, conf in self.PATTERNS:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                start, end = match.span()
                matched_text = text[start:end].strip()
                if not matched_text:
                    continue

                # Avoid overlapping entity spans
                span_range = set(range(start, start + len(matched_text)))
                if span_range & occupied:
                    continue

                try:
                    span = EntitySpan(
                        text=matched_text,
                        label=label,
                        start=start,
                        end=start + len(matched_text),
                        confidence=conf,
                    )
                    spans.append(span)
                    occupied.update(span_range)
                except ValueError:
                    continue

        # Sort entities by start offset
        spans.sort(key=lambda s: s.start)
        return NERResult(
            entities=tuple(spans),
            model_version=self.MODEL_VERSION,
            needs_review=len(spans) == 0,
        )
