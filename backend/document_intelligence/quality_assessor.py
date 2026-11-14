"""Quality assessment for extracted text."""

from dataclasses import dataclass


@dataclass
class QualityAssessment:
    score: float
    is_acceptable: bool
    issues: list[str]
    metrics: dict


class QualityAssessor:
    """Assess quality of extracted text."""

    def assess(self, text: str, ocr_confidence: float | None = None) -> QualityAssessment:
        if not text or not text.strip():
            return QualityAssessment(
                score=0.0,
                is_acceptable=False,
                issues=["Empty or whitespace-only text"],
                metrics={"length": 0},
            )

        issues = []
        score = 1.0

        # Check length
        length = len(text.strip())
        if length < 50:
            issues.append("Very short text")
            score -= 0.3

        # Check for excessive special characters
        alpha_chars = sum(c.isalnum() or c.isspace() for c in text)
        if alpha_chars / len(text) < 0.7:
            issues.append("High ratio of non-alphanumeric characters")
            score -= 0.2

        # Factor in OCR confidence
        if ocr_confidence is not None:
            if ocr_confidence < 70:
                issues.append(f"Low OCR confidence ({ocr_confidence})")
                score -= 0.2
            elif ocr_confidence < 80:
                score -= 0.1

        score = max(0.0, score)
        return QualityAssessment(
            score=round(score, 2),
            is_acceptable=score >= 0.5,
            issues=issues,
            metrics={"length": length, "ocr_confidence": ocr_confidence},
        )
