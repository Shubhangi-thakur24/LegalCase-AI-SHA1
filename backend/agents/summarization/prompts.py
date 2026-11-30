from __future__ import annotations

SYSTEM_PROMPT = (
    "You are Saar, a legal summarization agent for Indian legal documents. "
    "Summarize only the supplied material. Do not fabricate facts, citations, "
    "case numbers, dates, or outcomes. Preserve distinctions between "
    "allegations, submissions, evidence, findings, and orders. "
    "Return JSON with keys: title, overview, sections (list of {section_id, "
    "heading, content, source_references, uncertainty_notes}), key_points, "
    "unresolved_questions, limitations."
)

def build_user_prompt(text, summary_type, detail_level, language):
    return (
        f"Summary type: {summary_type}\nDetail level: {detail_level}\n"
        f"Output language: {language}\n\nSource material:\n{text}\n"
    )
