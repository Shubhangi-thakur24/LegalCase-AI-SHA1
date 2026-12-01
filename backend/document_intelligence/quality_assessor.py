"""Quality assessment for extracted text."""

from dataclasses import dataclass


@dataclass
class QualityAssessment:
    status: str
    is_acceptable: bool
    issues: list[str]
    metrics: dict


class QualityAssessor:
    """Assess quality of extracted text."""

    def assess(self, text: str, ocr_confidence: float | None = None) -> QualityAssessment:
        if not text or not text.strip():
            return QualityAssessment(
                status="empty",
                is_acceptable=False,
                issues=["Empty or whitespace-only text"],
                metrics={"character_count": 0},
            )

        length = len(text.strip())
        issues = []

        # This is a transparent heuristic for review, not a confidence score.
        readable_chars = sum(c.isalnum() or c.isspace() for c in text)
        readable_ratio = readable_chars / len(text)
        if readable_ratio < 0.7:
            issues.append("High ratio of non-alphanumeric characters")

        replacement_count = text.count("\ufffd")
        if replacement_count:
            issues.append("Possible text-encoding replacement characters")

        if ocr_confidence is not None:
            # Tesseract word confidence below 70 is a review flag, not a
            # calibrated probability that the extracted text is correct.
            if ocr_confidence < 70:
                issues.append("Low OCR word confidence")

        status = "review_required" if issues else "readable"
        metrics = {
            "character_count": length,
            "readable_character_ratio": round(readable_ratio, 4),
            "replacement_character_count": replacement_count,
        }
        if ocr_confidence is not None:
            metrics["ocr_word_confidence"] = ocr_confidence
        return QualityAssessment(
            status=status,
            is_acceptable=not issues,
            issues=issues,
            metrics=metrics,
        )
