"""Entity extraction for legal documents."""

import re


class LegalEntityExtractor:
    """Extract legal entities from text."""

    def extract(self, text: str) -> list[dict]:
        if not text:
            return []

        entities = []

        # Extract Indian names/court names (basic patterns)
        # Court patterns
        court_patterns = [
            r'(Supreme Court of India|High Court of [A-Za-z]+|District Court|Sessions Court)',
            r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+v\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
        ]

        for pattern in court_patterns:
            for match in re.finditer(pattern, text):
                entities.append({
                    "text": match.group(),
                    "label": "COURT" if "Court" in match.group() else "CASE_NAME",
                    "start": match.start(),
                    "end": match.end(),
                })

        # Extract sections/acts
        section_pattern = r'Section\s+\d+[A-Za-z]*\b'
        for match in re.finditer(section_pattern, text, re.IGNORECASE):
            entities.append({
                "text": match.group(),
                "label": "SECTION",
                "start": match.start(),
                "end": match.end(),
            })

        # Extract dates
        date_pattern = r'\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}'
        for match in re.finditer(date_pattern, text, re.IGNORECASE):
            entities.append({
                "text": match.group(),
                "label": "DATE",
                "start": match.start(),
                "end": match.end(),
            })

        return entities
