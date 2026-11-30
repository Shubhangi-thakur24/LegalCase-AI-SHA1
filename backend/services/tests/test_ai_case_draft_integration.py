from unittest.mock import patch
from backend.schemas.ai_case import AICaseDraftRequest
from backend.services.ai_case_draft import generate_case_draft


class MockLLM:
    def __init__(self):
        self.call_count = 0

    async def generate_with_messages(self, messages, **kwargs):
        self.call_count += 1
        return '{"title": "State vs Raman", "case_type": "Criminal", "facts": "Stated facts", "parties": "State vs Raman", "legal_issues": "Bail", "court_name": "Delhi High Court", "case_number": null, "filing_date": null, "incident_date": null, "missing_fields": [], "warnings": []}'


def _step_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Did not complete synchronously")


def test_generate_case_draft_uses_llm_factory():
    mock_llm = MockLLM()
    with patch("backend.rag.llm.llm_factory.LLMFactory.create", return_value=mock_llm):
        req = AICaseDraftRequest(source_text="Accused Raman seeks regular bail under BNSS 483 in FIR 123/2026.")
        res = _step_coro(generate_case_draft(req))
        assert res.title == "State vs Raman"
        assert mock_llm.call_count == 1
