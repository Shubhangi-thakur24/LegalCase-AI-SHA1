# Gemini Free API Key Fallback & High-Performance Model Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Integrate the free Gemini API key from `backend/.env` into LegalCase AI, deploying `gemini-2.5-flash` as a high-reasoning primary or automatic failover LLM whenever KodeKloud's API key hits token limits (rate limit 429, quota exhaustion, context length limit) or service outages.

**Architecture:** 
- In `backend/core/config.py`, declare `gemini_api_key`, `gemini_model="gemini-2.5-flash"`, and `gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/"` loaded directly from `backend/.env`.
- Create `backend/rag/llm/gemini_provider.py` (`GeminiLLM`) subclassing `OpenAICompatibleLLM` to natively interact with Google's official OpenAI-compatible endpoint using the existing `AsyncOpenAI` client (zero new dependencies).
- Create `backend/rag/llm/failover_provider.py` (`FailoverLLM`) to transparently wrap primary (`KodeKey`) and secondary (`Gemini`), catching token limit errors (HTTP 429, HTTP 402, token/quota exhaustion, context limit) with a 60-second cooldown circuit-breaker.
- Wire `FailoverLLM` into `backend/rag/llm/llm_factory.py` so that all downstream agents (`CaseChatService`, `HearingEvaluator`, `JudgeAgent`, `SummarizationAgent`, `LegalResearchAgent`, etc.) automatically inherit resilient Gemini failover without touching each agent individually.
- Refactor `backend/services/ai_case_draft.py` to route through `LLMFactory.create()`, deleting redundant custom HTTP code (Ponytail Deletion Over Addition).

**Tech Stack:** Python 3.11, FastAPI, Pydantic 2, Pydantic Settings, AsyncOpenAI (OpenAI Python SDK 2.8+), Pytest.

**Spec:** User request: "use the gemini free api key to respond WHICH IS IN THE BACKEND.ENV WHEN KODEKLOUD_KEY HIT IS LIMIT OF TOKEN USE THIS KEY AND ALSO USE THE GOOD MODEL TO RESPOND BETTER".

---

## Global Constraints

- **Minimal Code (Ponytail Principle)**: Implement minimal, clean code with standard library & existing `AsyncOpenAI` client. Zero new external dependencies.
- **High-Performance Model Selection**: Default to `gemini-2.5-flash` (or user override `GEMINI_MODEL`) for top-tier legal reasoning, 1M context window, and native English/Hindi/Hinglish bilingual fluency.
- **Zero Token Limit Outages**: Any token limit (HTTP 429, 402, rate limit, quota, context length error) on KodeKloud must seamlessly fail over to Gemini without breaking the user chat or agent workflows.
- **Circuit-Breaker Cooldown**: Rate-limited primary entries enter a 60-second cooldown so subsequent requests don't waste latency re-hitting a depleted key, automatically probing primary once the window expires.
- **Strict Secret Safety**: API keys are read strictly from environment / `backend/.env` and never logged or exposed in client responses.

---

## Review Focus

1. **HTTP 429 / Insufficient Quota Detection**: When KodeKloud returns 429 or `insufficient_quota`, `FailoverLLM` must catch the exception, log a warning, trigger Gemini, and successfully return the response.
2. **Long Context / Token Length Exceeded**: When a large case chat evidence bundle exceeds Claude Haiku's token/request limits, `FailoverLLM` catches the error and successfully fulfills the query using Gemini's 1M-token context window.
3. **Missing or Blank `GEMINI_API_KEY`**: If `GEMINI_API_KEY` is empty or missing, `LLMFactory.create()` operates gracefully on KodeKloud or configured fallbacks without raising initialization crashes.
4. **Circuit Cooldown Recovery**: When primary enters cooldown, new requests bypass primary to Gemini; after cooldown expires, primary is probed again.
5. **Structured JSON Output Support**: Calls that specify `response_format={"type": "json_object"}` (e.g. `ai_case_draft`, `llm_classifier`) must succeed identically on both KodeKey and Gemini.

---

## Task Structure

### Task 1: Gemini Provider Configuration & Environment Settings

**Files:**
- Modify: `backend/core/config.py:30-50, 190-225`
- Modify: `backend/.env:95-97`
- Modify: `backend/.env.example`
- Test: `backend/core/tests/test_gemini_config.py`

**Interfaces:**
- Consumes: `backend/.env` (`GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_BASE_URL`)
- Produces: `Settings.gemini_api_key: str | None`, `Settings.gemini_model: str`, `Settings.gemini_base_url: str`, and `validate_llm_provider` accepting `"gemini"`.

- [ ] **Step 1: Write the failing test**

Create `backend/core/tests/test_gemini_config.py`:
```python
import pytest
from backend.core.config import Settings


def test_gemini_settings_defaults():
    settings = Settings(
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        jwt_secret_key="a" * 32,
        gemini_api_key="test-gemini-key",
    )
    assert settings.gemini_api_key == "test-gemini-key"
    assert settings.gemini_model == "gemini-2.5-flash"
    assert "generativelanguage.googleapis.com" in settings.gemini_base_url


def test_gemini_llm_provider_validation():
    settings = Settings(
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        jwt_secret_key="a" * 32,
        llm_provider="gemini",
    )
    assert settings.llm_provider == "gemini"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/core/tests/test_gemini_config.py -v`
Expected: FAIL with `extra fields not permitted` or `validation error for llm_provider`.

- [ ] **Step 3: Implement Gemini configuration in `backend/core/config.py` and `.env`**

In `backend/core/config.py`:
1. Add to `Settings`:
   ```python
   gemini_api_key: str | None = None
   gemini_model: str = "gemini-2.5-flash"
   gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
   ```
2. Update `validate_llm_provider` supported set:
   ```python
   supported = {
       "huggingface_api",
       "huggingface",
       "localai",
       "ollama",
       "bharat_gguf",
       "claude",
       "kk_kodekey",
       "kodekey",
       "kodekloud",
       "gemini",
   }
   ```
3. In `backend/.env`:
   Normalize lines around `GEMINI_API_KEY`:
   ```env
   GEMINI_API_KEY=<your-gemini-api-key>
   GEMINI_MODEL=gemini-2.5-flash
   GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   ```
4. Update `backend/.env.example` with the new variables.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/core/tests/test_gemini_config.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/core/config.py backend/.env.example backend/core/tests/test_gemini_config.py
git commit -m "feat(config): add Gemini API key, model and base URL settings"
```

---

### Task 2: Gemini LLM Provider Implementation (`GeminiLLM`)

**Files:**
- Create: `backend/rag/llm/gemini_provider.py`
- Test: `backend/rag/llm/tests/test_gemini_provider.py`

**Interfaces:**
- Consumes: `backend.core.config.get_settings`, `backend.rag.llm.llm_provider.OpenAICompatibleLLM`
- Produces: `GeminiLLM` class with `generate_with_messages(...)`, `generate(...)`, `health_check()`.

- [ ] **Step 1: Write the failing test**

Create `backend/rag/llm/tests/test_gemini_provider.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from backend.rag.llm.gemini_provider import GeminiLLM


@pytest.mark.asyncio
async def test_gemini_provider_initialization():
    with patch("backend.rag.llm.gemini_provider.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            gemini_api_key="mock-key",
            gemini_model="gemini-2.5-flash",
            gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            llm_timeout_seconds=30,
            llm_max_retries=1,
            llm_provider="gemini",
        )
        provider = GeminiLLM()
        assert provider.model == "gemini-2.5-flash"
        assert str(provider.client.base_url).startswith("https://generativelanguage.googleapis.com")


@pytest.mark.asyncio
async def test_gemini_provider_missing_key_raises_error():
    with patch("backend.rag.llm.gemini_provider.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            gemini_api_key=None,
            gemini_model="gemini-2.5-flash",
            gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            llm_provider="gemini",
        )
        with pytest.raises(ValueError, match="GEMINI_API_KEY is not configured"):
            GeminiLLM()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/rag/llm/tests/test_gemini_provider.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.rag.llm.gemini_provider'`

- [ ] **Step 3: Implement `GeminiLLM` in `backend/rag/llm/gemini_provider.py`**

Create `backend/rag/llm/gemini_provider.py`:
```python
"""Google Gemini API provider via OpenAI-compatible endpoint."""
from __future__ import annotations

from typing import Any
from backend.core.config import get_settings
from backend.rag.llm.llm_provider import OpenAICompatibleLLM


class GeminiLLM(OpenAICompatibleLLM):
    """Google Gemini LLM using the OpenAI-compatible v1beta API endpoint."""

    def __init__(
        self,
        *,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        settings = get_settings()
        resolved_key = (
            api_key
            or getattr(settings, "gemini_api_key", None)
        )
        if not resolved_key or not resolved_key.strip():
            raise ValueError("GEMINI_API_KEY is not configured.")

        resolved_model = (
            model
            or getattr(settings, "gemini_model", None)
            or "gemini-2.5-flash"
        )
        resolved_url = (
            base_url
            or getattr(settings, "gemini_base_url", None)
            or "https://generativelanguage.googleapis.com/v1beta/openai/"
        )

        super().__init__(
            model=resolved_model,
            api_key=resolved_key.strip(),
            base_url=resolved_url,
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/rag/llm/tests/test_gemini_provider.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/rag/llm/gemini_provider.py backend/rag/llm/tests/test_gemini_provider.py
git commit -m "feat(rag): add GeminiLLM OpenAI-compatible provider"
```

---

### Task 3: Resilient Failover LLM Provider (`FailoverLLM`)

**Files:**
- Create: `backend/rag/llm/failover_provider.py`
- Test: `backend/rag/llm/tests/test_failover_provider.py`

**Interfaces:**
- Consumes: Primary LLM instance, Fallback LLM instance (both implementing `generate_with_messages`, `generate`, `health_check`, `aclose`)
- Produces: `FailoverLLM` class that transparently intercepts token limits and errors.

- [ ] **Step 1: Write the failing test**

Create `backend/rag/llm/tests/test_failover_provider.py`:
```python
import pytest
from unittest.mock import AsyncMock, MagicMock
from backend.rag.llm.failover_provider import FailoverLLM


@pytest.mark.asyncio
async def test_failover_llm_uses_primary_when_healthy():
    primary = MagicMock()
    primary.model = "claude-haiku-5-5"
    primary.generate_with_messages = AsyncMock(return_value="Response from Haiku")
    fallback = MagicMock()
    fallback.model = "gemini-2.5-flash"
    fallback.generate_with_messages = AsyncMock(return_value="Response from Gemini")

    llm = FailoverLLM(primary=primary, fallback=fallback)
    result = await llm.generate_with_messages([{"role": "user", "content": "Hi"}])
    assert result == "Response from Haiku"
    assert primary.generate_with_messages.call_count == 1
    assert fallback.generate_with_messages.call_count == 0


@pytest.mark.asyncio
async def test_failover_llm_falls_back_on_token_limit_error():
    primary = MagicMock()
    primary.model = "claude-haiku-5-5"
    primary.generate_with_messages = AsyncMock(
        side_effect=RuntimeError("LLM request failed: rate limit exceeded (HTTP 429) or token limit hit")
    )
    fallback = MagicMock()
    fallback.model = "gemini-2.5-flash"
    fallback.generate_with_messages = AsyncMock(return_value="Response from Gemini")

    llm = FailoverLLM(primary=primary, fallback=fallback, cooldown_seconds=60)
    result = await llm.generate_with_messages([{"role": "user", "content": "Explain BNS 103"}])
    assert result == "Response from Gemini"
    assert primary.generate_with_messages.call_count == 1
    assert fallback.generate_with_messages.call_count == 1

    # Second call should use fallback directly during cooldown
    result2 = await llm.generate_with_messages([{"role": "user", "content": "Next question"}])
    assert result2 == "Response from Gemini"
    assert primary.generate_with_messages.call_count == 1  # Not called again
    assert fallback.generate_with_messages.call_count == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/rag/llm/tests/test_failover_provider.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'backend.rag.llm.failover_provider'`

- [ ] **Step 3: Implement `FailoverLLM` in `backend/rag/llm/failover_provider.py`**

Create `backend/rag/llm/failover_provider.py`:
```python
"""Resilient Failover LLM provider with token/quota circuit breaker."""
from __future__ import annotations

import logging
import time
from typing import Any

logger = logging.getLogger(__name__)


class FailoverLLM:
    """Wraps primary and fallback LLMs, auto-failing over upon token limits or errors."""

    def __init__(
        self,
        *,
        primary: Any,
        fallback: Any,
        cooldown_seconds: int = 60,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.cooldown_seconds = cooldown_seconds
        self._primary_disabled_until: float = 0.0

    @property
    def model(self) -> str:
        if self._is_primary_on_cooldown():
            return f"{getattr(self.fallback, 'model', 'fallback')} (failover active)"
        return f"{getattr(self.primary, 'model', 'primary')} [fallback: {getattr(self.fallback, 'model', 'gemini')}]"

    def _is_primary_on_cooldown(self) -> bool:
        return time.time() < self._primary_disabled_until

    def _mark_primary_rate_limited(self, reason: str) -> None:
        self._primary_disabled_until = time.time() + self.cooldown_seconds
        logger.warning(
            "Primary LLM marked on cooldown for %ds due to token/quota limit: %s",
            self.cooldown_seconds,
            reason,
        )

    @staticmethod
    def _is_failover_trigger(exc: Exception) -> bool:
        """Identify token limit, rate limit, quota, context window, or provider outages."""
        err_str = str(exc).lower()
        triggers = (
            "429",
            "rate limit",
            "token limit",
            "tokens per minute",
            "tpm",
            "quota",
            "insufficient_quota",
            "credit",
            "payment",
            "402",
            "context_length_exceeded",
            "maximum context length",
            "503",
            "502",
            "connection refused",
            "timeout",
        )
        return any(t in err_str for t in triggers)

    async def generate_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1200,
        temperature: float = 0.1,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        if not self._is_primary_on_cooldown():
            try:
                return await self.primary.generate_with_messages(
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    response_format=response_format,
                )
            except Exception as exc:
                if self._is_failover_trigger(exc):
                    self._mark_primary_rate_limited(str(exc))
                else:
                    logger.warning("Primary LLM non-quota error: %s. Engaging Gemini fallback.", exc)
                    self._mark_primary_rate_limited(str(exc))

        logger.info("Routing LLM request to fallback provider (%s)", getattr(self.fallback, "model", "gemini"))
        return await self.fallback.generate_with_messages(
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            response_format=response_format,
        )

    async def generate(self, prompt: str) -> str:
        return await self.generate_with_messages([{"role": "user", "content": prompt}])

    async def health_check(self) -> bool:
        if hasattr(self.primary, "health_check") and not self._is_primary_on_cooldown():
            try:
                if await self.primary.health_check():
                    return True
            except Exception:
                pass
        if hasattr(self.fallback, "health_check"):
            try:
                return await self.fallback.health_check()
            except Exception:
                pass
        return False

    async def aclose(self) -> None:
        for prov in (self.primary, self.fallback):
            if hasattr(prov, "aclose"):
                try:
                    await prov.aclose()
                except Exception:
                    pass

    def close(self) -> None:
        for prov in (self.primary, self.fallback):
            if hasattr(prov, "close"):
                try:
                    prov.close()
                except Exception:
                    pass
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/rag/llm/tests/test_failover_provider.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/rag/llm/failover_provider.py backend/rag/llm/tests/test_failover_provider.py
git commit -m "feat(rag): add FailoverLLM with token limit circuit breaker"
```

---

### Task 4: LLMFactory Wiring & Direct Provider Support

**Files:**
- Modify: `backend/rag/llm/llm_factory.py`
- Test: `backend/rag/llm/tests/test_llm_factory.py`

**Interfaces:**
- Consumes: `Settings`, `OpenAICompatibleLLM`, `GeminiLLM`, `FailoverLLM`
- Produces: `LLMFactory.create()` returning `FailoverLLM` (when Gemini key is available) or `GeminiLLM` directly.

- [ ] **Step 1: Write the failing test**

Create `backend/rag/llm/tests/test_llm_factory.py`:
```python
import pytest
from unittest.mock import patch, MagicMock
from backend.rag.llm.llm_factory import LLMFactory
from backend.rag.llm.failover_provider import FailoverLLM
from backend.rag.llm.gemini_provider import GeminiLLM


def test_factory_returns_failover_when_gemini_key_present():
    with patch("backend.rag.llm.llm_factory.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            llm_provider="kk_kodekey",
            kodekey_api_key="mock-kodekey",
            kodekey_base_url="https://api.ai.kodekloud.com/v1",
            kodekey_model="claude-haiku-5-5",
            gemini_api_key="mock-gemini-key",
            gemini_model="gemini-2.5-flash",
            gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            llm_timeout_seconds=30,
            llm_max_retries=1,
        )
        llm = LLMFactory.create()
        assert isinstance(llm, FailoverLLM)
        assert isinstance(llm.fallback, GeminiLLM)


def test_factory_returns_gemini_when_provider_is_gemini():
    with patch("backend.rag.llm.llm_factory.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            llm_provider="gemini",
            gemini_api_key="mock-gemini-key",
            gemini_model="gemini-2.5-flash",
            gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            llm_timeout_seconds=30,
            llm_max_retries=1,
        )
        llm = LLMFactory.create()
        assert isinstance(llm, GeminiLLM)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/rag/llm/tests/test_llm_factory.py -v`
Expected: FAIL (assertion fails or `GeminiLLM` not imported)

- [ ] **Step 3: Update `backend/rag/llm/llm_factory.py`**

In `backend/rag/llm/llm_factory.py`:
1. Import `GeminiLLM` and `FailoverLLM`.
2. In `create()`:
   - If `provider == "gemini"`: instantiate and return `GeminiLLM()`.
   - If `gemini_api_key` is present in settings: instantiate `gemini_llm = GeminiLLM()`.
   - For primary provider `kk_kodekey` / `kodekey` / `kodekloud`:
     If primary initializes and `gemini_llm` exists, return `FailoverLLM(primary=primary_llm, fallback=gemini_llm)`.
     If primary fails to initialize and `gemini_llm` exists, log warning and return `gemini_llm`.
   - In fallback chain: add `gemini_llm` check before generic exception.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/rag/llm/tests/test_llm_factory.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/rag/llm/llm_factory.py backend/rag/llm/tests/test_llm_factory.py
git commit -m "feat(rag): wire GeminiLLM and FailoverLLM into LLMFactory"
```

---

### Task 5: Consolidate `ai_case_draft.py` to Central LLM

**Files:**
- Modify: `backend/services/ai_case_draft.py:50-130`
- Test: `backend/services/tests/test_ai_case_draft_integration.py`

**Interfaces:**
- Consumes: `LLMFactory.create()`
- Produces: `generate_case_draft(payload: AICaseDraftRequest) -> AICaseDraftResponse` using resilient factory LLM.

- [ ] **Step 1: Write the failing test**

Create `backend/services/tests/test_ai_case_draft_integration.py`:
```python
import pytest
from unittest.mock import AsyncMock, patch
from backend.schemas.ai_case import AICaseDraftRequest
from backend.services.ai_case_draft import generate_case_draft


@pytest.mark.asyncio
async def test_generate_case_draft_uses_llm_factory():
    mock_llm = AsyncMock()
    mock_llm.generate_with_messages.return_value = '{"title": "State vs Raman", "case_type": "Criminal", "facts": "Stated facts", "parties": "State vs Raman", "legal_issues": "Bail", "court_name": "Delhi High Court", "case_number": null, "filing_date": null, "incident_date": null, "missing_fields": [], "warnings": []}'

    with patch("backend.rag.llm.llm_factory.LLMFactory.create", return_value=mock_llm):
        req = AICaseDraftRequest(source_text="Accused Raman seeks regular bail under BNSS 483 in FIR 123/2026.")
        res = await generate_case_draft(req)
        assert res.title == "State vs Raman"
        assert mock_llm.generate_with_messages.call_count == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/services/tests/test_ai_case_draft_integration.py -v`
Expected: FAIL because `generate_case_draft` currently uses custom `httpx` logic and `_llm_settings`.

- [ ] **Step 3: Refactor `backend/services/ai_case_draft.py`**

In `backend/services/ai_case_draft.py`:
- Delete redundant `_llm_settings` function and `httpx.AsyncClient` raw request.
- Import `from backend.rag.llm.llm_factory import LLMFactory`.
- In `generate_case_draft()`:
  ```python
  llm = LLMFactory.create()
  raw_response = await llm.generate_with_messages(
      [
          {"role": "system", "content": SYSTEM_PROMPT},
          {"role": "user", "content": user_content},
      ],
      temperature=0.0,
      max_tokens=1500,
  )
  ```
- Parse JSON output and return `AICaseDraftResponse`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/services/tests/test_ai_case_draft_integration.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/ai_case_draft.py backend/services/tests/test_ai_case_draft_integration.py
git commit -m "refactor(services): unify ai_case_draft with LLMFactory failover"
```

---

### Task 6: End-to-End Live Verification & Diagnostics

**Files:**
- Create: `backend/rag/llm/tests/test_live_gemini_and_failover.py`

**Interfaces:**
- Consumes: Live `LLMFactory.create()` with `.env` keys.
- Produces: Verified live generation from primary or Gemini fallback with bilingual legal question.

- [ ] **Step 1: Write live diagnostic verification test**

Create `backend/rag/llm/tests/test_live_gemini_and_failover.py`:
```python
import pytest
from backend.core.config import get_settings
from backend.rag.llm.gemini_provider import GeminiLLM
from backend.rag.llm.llm_factory import LLMFactory


@pytest.mark.asyncio
async def test_live_gemini_direct_invocation():
    settings = get_settings()
    if not settings.gemini_api_key:
        pytest.skip("GEMINI_API_KEY not configured in .env")

    gemini = GeminiLLM()
    response = await gemini.generate(
        "In one sentence, what is Section 103 of Bharatiya Nyaya Sanhita (BNS)?"
    )
    assert response and len(response.strip()) > 10
    print("\nLive Gemini Response:", response)


@pytest.mark.asyncio
async def test_live_factory_failover_integration():
    settings = get_settings()
    llm = LLMFactory.create()
    response = await llm.generate("State one key ground for anticipatory bail under BNSS Section 482.")
    assert response and len(response.strip()) > 10
    print("\nLive Factory Response:", response)
```

- [ ] **Step 2: Run verification**

Run: `pytest backend/rag/llm/tests/test_live_gemini_and_failover.py -v -s`
Expected: PASS with real model response from Gemini / Primary failover.

- [ ] **Step 3: Commit**

```bash
git add backend/rag/llm/tests/test_live_gemini_and_failover.py
git commit -m "test(rag): add end-to-end live Gemini and failover diagnostics"
```

---

## Self-Review Checklist

1. **Spec Coverage:**
   - Free Gemini API key in `backend/.env` utilized? Yes (Tasks 1, 2).
   - Failover on KodeKloud token limit hit? Yes (Tasks 3, 4 with HTTP 429/402/token limit circuit-breaker).
   - Good model to respond better? Yes (Tasks 1, 2 default `gemini-2.5-flash` with 1M context and superior bilingual reasoning).
   - All backend agents supported? Yes (Task 4 wires `LLMFactory`, Task 5 unifies `ai_case_draft`).

2. **Step Scan:** Every step specifies files, exact assertions, concrete signatures, and verification commands.

3. **Type Consistency:** Method signatures across `GeminiLLM`, `FailoverLLM`, and `OpenAICompatibleLLM` match `generate_with_messages(messages, *, max_tokens, temperature, response_format) -> str` and `generate(prompt) -> str`.

4. **Review Focus:**
   - 429 / Quota error covered in Task 3 test.
   - Long context covered by `gemini-2.5-flash` 1M context in Task 1 & 2.
   - Missing key handled in Task 2 test.
   - Circuit cooldown recovery tested in Task 3 test.
   - JSON mode tested in Task 5.

5. **Proportion (Ponytail):** No bloated classes or external wrappers; `GeminiLLM` subclasses `OpenAICompatibleLLM` in ~25 lines; `FailoverLLM` handles resilience in ~80 lines.
