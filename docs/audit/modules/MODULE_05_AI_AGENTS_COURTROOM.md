# Module 5 Audit Report: AI Agents & Courtroom Services

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security, Agent Isolation, Prompt Safety, LLM Parsing, STT/Audio Uploads, Concurrency & Correctness)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Scope & Files Reviewed

- **Courtroom API & Services (`backend/api/courtroom.py`, `backend/services/` — all 15 files):**
  - `ai_case_draft.py`, `case_analysis_service.py`, `case_chat.py`, `case_chat_factory.py`, `courtroom_audit.py`, `courtroom_qa.py`, `courtroom_report.py`, `ecourts_factory.py`, `important_facts.py`, `legal_research_factory.py`, `live_legal_sources.py`, `stt.py`, `tests/test_case_chat_bilingual.py`
- **AI Agents (`backend/agents/` — all 52 files):**
  - Core: `base.py`, `context.py`, `enums.py`, `orchestrator.py`, `registry.py`, `schemas.py`
  - Packages: `case_retrieval/`, `citation_verification/`, `document_classification/`, `document_intelligence/`, `hearing_evaluator/`, `judge/`, `legal_entity/`, `legal_research/`, `opposing_counsel/`, `orchestrator/`, `similar_case/`, `summarization/`, `witness/`

---

## 2. Trust Boundaries & Positive Controls

- **Verified Clean (Audio / Subprocess):** Neither `backend/services/stt.py` nor `backend/api/courtroom.py` invokes `ffmpeg`, local `whisper`, `subprocess`, or temp audio files on disk; audio uploads are bounded in memory (`whisper_max_audio_mb`) and sent via `httpx.AsyncClient`.
- **Courtroom Session Ownership:** `courtroom.py` validates `get_authorized_case` and filters `CourtroomSession.user_id == user.id`.

---

## 3. Findings

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M5-01** | LLM Parsing / Crash | `backend/agents/base.py:23-63`, `opposing_counsel/agent.py:64-68`, `judge/agent.py:70-74`, `witness/agent.py:62-65`, `hearing_evaluator/agent.py:62-69` | **All 4 courtroom agents catch `json.JSONDecodeError`, but `extract_json_payload()` raises `ValueError`.** When an LLM returns non-JSON prose, `ValueError` escapes unhandled and crashes courtroom turns (HTTP 424) instead of executing fallback handling. | Catch `(json.JSONDecodeError, ValueError)` in all 4 agents (and request JSON mode where supported). |
| **M5-02** | LLM Parsing / Crash | `opposing_counsel/agent.py:71-98`, `judge/agent.py:77-94`, `hearing_evaluator/agent.py:72-98`, `similar_case/agent.py:69-78,106` | **Unvalidated LLM JSON field types crash agents or corrupt strings.** `EvidenceRef(**e)` (`extra="forbid"`), `int(...)` casts on `score`, and `list(str)` (which splits strings into characters) raise `ValidationError`/`TypeError`/`ValueError` on unexpected LLM fields. | Type-check dicts/lists/numbers defensively, filter extra keys before strict schema construction, and wrap parsing in `ValidationError`/`ValueError`/`TypeError` handlers. |
| **M5-03** | Correctness / Crash | `backend/agents/summarization/validator.py:231-250, 271-282, 296-301, 369-370`, `summarization/agent.py:107-121, 147-177` | **Fatal `TypeError` (`raw[: keys[0]]`), inverted ref-limit check, & empty-ref bypass in `SaarAgent`.** `validate_saar_response()` crashes on any non-empty JSON object; `SaarAgent._validate_source_references` accepts hallucinated `["P1", "P99"]` refs whenever the source lacks `P\d+` markers. | Fix `_orphan_json_fragments` (`raw_decode`), fix inverted `len(seen_references) > total_refs` and `list(str)` bugs in `validator.py`, and reject non-empty refs when `available_references` is empty. |
| **M5-04** | Security / Prompt Injection & DoS | `backend/api/courtroom.py:527-580, 668`, `hearing_evaluator/agent.py:19-28,54-56`, `important_facts.py:222-224`, `ai_case_draft.py:106-108`, `summarization/prompts.py:29` | **Prompt injection, XML breakout, and unbounded `previous_hearing` growth.** Courtroom sends the entire `rounds` array (with all agents' `structured_data`) every turn without turn caps or untrusted-data framing in `TulaAgent`; `important_facts` and `ai_case_draft` allow `</source_document>`/`</source_text>` tag breakout. | Cap session turns and pass bounded turn summaries; add untrusted-data system instructions to `TulaAgent`/`SaarAgent`; escape/strip closing boundary tags. |
| **M5-05** | Architecture / Correctness | `backend/agents/orchestrator.py:1-16` vs `orchestrator/__init__.py`, `orchestrator/agent.py:29-65`, `case_analysis_service.py:317-374` | **`SutradharAgent` leaves `WorkflowResult.analysis` empty & hides errors; `orchestrator.py` is shadowed dead code.** `orchestrator/` package shadows `orchestrator.py`; `SutradharAgent` never populates `analysis`, producing empty case analysis reports, and discards sub-agent errors/statuses. | Remove dead `orchestrator.py`, propagate sub-agent errors/partial status in `SutradharAgent`, and populate `WorkflowResult.analysis`. |
| **M5-06** | Concurrency / Resource Leak | `backend/api/courtroom.py:500-506, 525-585, 645-670`, `witness/agent.py:41`, `huggingface_api_provider.py:88-99`, `llm_provider.py:46-51` | **DB `FOR UPDATE` locks held across 3 sequential LLM calls; unclosed LLM clients; `SakshiAgent` hardcodes `OpenAICompatibleLLM`.** Exhausts DB pool under load, leaks `httpx`/`AsyncOpenAI` sockets per turn, and breaks `SakshiAgent` on non-OpenAI providers. | Use `LLMFactory.create()` in `SakshiAgent`; share/close LLM clients; release DB transaction/lock while awaiting external LLM calls. |

### Medium

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M5-07** | Authz / Isolation | `backend/agents/case_retrieval/agent.py:286, 296-300`, `legal_research/agent.py:347` | **Fallback to unverified `agent_input.case_id` & missing case owner check in `MilaanAgent._docket_query`.** Could leak `case_number`/`court_name` to eCourts if `context.case_id` is omitted. | Require `context.case_id` (or match check) and verify ownership/`CaseAccess` in `_docket_query`. |
| **M5-08** | Isolation / Defense-in-Depth | `backend/agents/legal_research/agent.py:627, 642-668, 780-800` | **`Khoj` does not re-verify `case_id`/`document_id` on retrieved vector/graph passages** (unlike `CaseChatService`). | Filter returned passages by `plan["case_id"]` and `plan["document_ids"]` inside `Khoj._retrieve`. |
| **M5-09** | Path Traversal | `document_intelligence/agent.py:140,239`, `document_classification/agent.py:600`, `legal_entity/agent.py:170`, `document_intelligence/pipeline.py:116` | **Agents/pipeline open `storage_path` without upload-root confinement.** | Verify `Path(storage_path).resolve().is_relative_to(STORAGE_DIR.resolve())`. |
| **M5-10** | Trust Boundary | `backend/api/courtroom.py:553` | **Courtroom persists LLM-reported `verification_status` directly.** Prompt injection or hallucination can record `"verified"` citations without verification. | Hardcode `"verification_status": "requires_verification"` (store model output separately). |
| **M5-11** | Error Handling / Config | `backend/services/important_facts.py:195-206, 245-248, 298-305`, `ai_case_draft.py:65, 77` | **`important_facts` crashes with `AttributeError` on JSON list & reads `os.getenv` directly; `ai_case_draft` crashes on `None` `raw_url`.** | Validate `isinstance(parsed, dict)`, catch `AttributeError`, guard `raw_url`, and use `get_settings()` / `LLMFactory`. |
| **M5-12** | Upload Validation | `backend/api/courtroom.py:103-108, 125`, `backend/services/stt.py:169-171, 183` | **Omitted `Content-Type` bypasses audio MIME allowlist; no magic bytes; raw `filename` forwarded; `UploadFile` not closed.** | Reject missing/empty `Content-Type`, validate audio magic bytes, sanitize `Path(filename).name`, and close `audio` in `finally`. |
| **M5-13** | DoS / Logic Bug | `backend/agents/document_classification/agent.py:307-326, 644-680, 740-764` | **Unbounded `max_attempts`/`retry_delay` options & unreachable ambiguity warning (`elif`).** | Cap retry attempts/delays and change `elif` (`line 759`) to `if`. |
| **M5-14** | Concurrency | `backend/services/case_chat_factory.py:16-85`, `legal_research_factory.py:20-52` | **Initialization race on lazy `EmbeddingService` creation.** Concurrent startup requests double-load embedding weights in RAM. | Guard factory initialization with a `threading.Lock` or initialize during `lifespan`. |
| **M5-15** | Correctness / Contracts | `case_analysis_service.py:142-144`; `courtroom.py:64-77` & `stt.py:213-239`; `legal_entity/service.py:106,342-352`; `courtroom_report.py:66` & `courtroom_qa.py:369` | Citations mislabeled as `EXTRACTED_PASSAGE`; ElevenLabs subscription check runs extra GET per request & assumes dict JSON; `PehchaanService()` with default `ner_service=None` crashes; `_evidence_register` dedup key misses partial `source_id`/`document_id` matches and non-canonical `evaluation_status` fails QA. | Preserve `citation.source_type`, guard dict check & cache plan status, require/default `ner_service`, normalize dedup keys and `evaluation_status`. |

### Low

- **`document_classification/agent.py:248` & `legal_entity/agent.py:181`:** Instance-level `_extractions` cache grows unbounded if an instance is reused across requests.
- **`courtroom_qa.py:176-181, 383-387`:** Audit log query omits `user_id` filter and attributes QA action to `session.user_id` rather than actor `user.id`.
- **`opposing_counsel/agent.py:92`, `judge/agent.py:87`, `hearing_evaluator/agent.py:83`:** Sets `result.case_id` from `document_ids[0]` instead of `context.case_id`.
- **`courtroom.py:269`:** Uses sequential `UUID(int=number)` round IDs instead of `uuid4()`.
- **`citation_verification/verifier.py:44`:** `all(...)` over `if len(tok) > 3` returns `True` when the first 5 words of `claim` are all `<= 3` chars.
- **`legal_research/agent.py:462`:** `Khoj._language` ignores `authorized_context` query when `agent_input.query` is `None`.
- **`document_intelligence/agent.py:181-185`:** Duplicate stage names appended to `completed_stages` per document.

