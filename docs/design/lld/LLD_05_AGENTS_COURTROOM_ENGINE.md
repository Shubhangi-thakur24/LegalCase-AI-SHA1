# LLD-05: Multi-Agent Orchestrator & Courtroom Simulation Engine

**Maps to Audit Findings:** `M5-01..M5-18`, `M3-08..M3-13`, `M3-22..M3-28`, `M8-10`

---

## 1. Orchestration & Context Isolation Contracts

### 1.1 `AgentContext` & Authorization Rules
- **Single Orchestrator Package:** Delete shadowed dead `backend/agents/orchestrator.py`; `backend/agents/orchestrator/` (`SutradharAgent`) is canonical.
- **No Unverified `agent_input.case_id` Fallback:** Both `Khoj` and `MilaanAgent` must require `context.case_id` when case-scoped (and reject if `agent_input.case_id` disagrees with `context.case_id`). `MilaanAgent._docket_query` enforces `Case.owner_id == UUID(context.user_id)` or `CaseAccess`.
- **Post-Retrieval Filtering in `Khoj`:** Re-verify `item.case_id == plan["case_id"]` and `item.document_id in plan["document_ids"]` on every vector and graph passage returned to `Khoj._retrieve`.
- **Complete `SutradharAgent` Workflow:** Supply `ecourts_service` in `AgentContext` from worker/API, propagate sub-agent `errors` and `PARTIAL` status, and populate `WorkflowResult.analysis` so `case_analysis_service.build_report()` produces non-empty facts, issues, and relevant sections.
- **Confidentiality Boundary:** `_similar_cases_query` in `backend/api/case_chat.py` must not transmit raw confidential `document.normalized_text` to external `PRECEDENT_INFERENCE_URL` without explicit user query/opt-in.

---

## 2. LLM Output Parsing & Schema Safety State Machine

All courtroom and analysis agents (`VakilAgent`, `NyayaAgent`, `SakshiAgent`, `TulaAgent`, `SamanAgent`, `SaarAgent`) share a strict defensive parsing helper `parse_agent_json(raw, schema_cls, fallback_factory)`:

```mermaid
flowchart TD
    Raw["Raw LLM Response"] --> Extract["extract_json_payload(raw)"]
    Extract -->|"Raises ValueError / json.JSONDecodeError"| Warn["Log warning + fallback_factory()"]
    Extract -->|"Dict extracted"| Coerce["Type-Coerce Fields: ensure lists are lists (never list(str)), ints bounded, extra keys stripped"]
    Coerce --> Validate["schema_cls.model_validate(cleaned)"]
    Validate -->|"ValidationError / TypeError"| Warn
    Validate -->|"Valid"| Done["Return Typed Structured Output"]
```

### Specific Agent Fixes
1. **Catch `(json.JSONDecodeError, ValueError)`** everywhere `extract_json_payload()` is called (`Vakil`, `Nyaya`, `Sakshi`, `Tula`).
2. **Use `LLMFactory.create()` in `SakshiAgent`** instead of hardcoding `OpenAICompatibleLLM()`, and close/share LLM HTTP clients cleanly.
3. **Fix `backend/agents/summarization/validator.py`:** Replace `raw[: keys[0]]` with `json.JSONDecoder().raw_decode()`, fix inverted `len(seen_references) > total_refs`, check `isinstance(refs, list)` before iteration, remove `index` loop shadowing, and reject non-empty `source_references` in `SaarAgent` when `available_references` is empty.
4. **Preserve `SourceType`:** In `case_analysis_service.py:142-144`, use `citation.source_type` instead of hardcoding `SourceType.EXTRACTED_PASSAGE`.
5. **Fix `important_facts` & `ai_case_draft`:** Check `isinstance(parsed, dict)` + catch `AttributeError`, advance `_locate_exact_quote` cursor monotonically (`max(cursor, next_cursor)`), route both through `get_settings()` / `LLMFactory`, guard `raw_url is None`, rate-limit `POST /important-facts`, and strip/escape XML boundary tags.

---

## 3. Courtroom Session State Machine, Turn Bounds & Provenance

- **Cap Session Turns & Bounded Context:** Enforce `MAX_COURTROOM_ROUNDS = 20` per session; pass only the last `N=6` turns' condensed text summaries (never nested `structured_data`) into `previous_hearing` so multi-turn prompts stay within model `n_ctx`.
- **Untrusted-Data Framing in `TulaAgent`:** Add explicit system instructions warning that `hearing_materials` and `user_attached_source_references` are untrusted data and cannot alter rubric weights or `overall_score`.
- **Do Not Trust LLM `verification_status`:** Store `"verification_status": "requires_verification"` in `rounds[].citations[]` (saving LLM-claimed status separately if informational).
- **Consistent Evidence Register & QA:** Normalize `_evidence_register` deduplication keys when `source_id` vs `document_id` overlaps, normalize `evaluation_status` values to canonical schema literals, pass `actor_id` (`user.id`) into `build_courtroom_qa`, and use `uuid4()` for round IDs.
- **Factory Thread Safety:** Guard `case_chat_factory.py` and `legal_research_factory.py` lazy initialization with `threading.Lock` (or initialize at `lifespan` startup).

---

## 4. Audio / STT Upload Hardening (`backend/api/courtroom.py`, `backend/services/stt.py`)

| Control | Current Gap | Production LLD Requirement |
|---|---|---|
| `Content-Type` check | `if content_type and ...` skips missing/empty headers | Require non-empty `content_type in ALLOWED_AUDIO_MIME_TYPES` (`415` otherwise) |
| Magic-byte inspection | None | Verify container headers (`RIFF`/`WAVE`, `OggS`, `fLaC`, `ID3`/`0xFF 0xFB`, EBML `0x1A 0x45 0xDF 0xA3`, `ftyp` MP4/M4A) |
| Filename handling | Raw `audio.filename` forwarded to ElevenLabs | Sanitize via `Path(filename).name`, strip `\r\n`, fallback `"courtroom.webm"` |
| Subscription check | Extra `GET /v1/user/subscription` on every STT/TTS call | Cache plan status in Redis (TTL 5m) and check `isinstance(subscription, dict)` |
| Stream cleanup | `UploadFile` not explicitly closed | `await audio.close()` in `finally:` |

