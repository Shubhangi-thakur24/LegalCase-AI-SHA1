# Module 8 Audit Report: ML Pipelines, Local Model Serving & Utility Scripts

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security, Deserialization, Path Safety, SSRF, Concurrency, Script Hygiene)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Scope & Files Reviewed

- **`backend/llm_stub_server.py`**
- **`ml/`:** `ml/models/legal_ner/{baseline_metadata,config,tokenizer_config}.json`, binary header check on `training_args.bin` (`50 4B 03 04` ZIP/pickle)
- **`backend/ml/` (all Python/JSON source & test files):** `common/`, `classification/`, `embeddings/`, `ner/`, `precedents/`
- **`scripts/` (all 14 Python files):** `__init__.py`, `audit_all_agents.py`, `bharat_tiny_llm.py`, `check_db.py`, `check_qdrant_cloud.py`, `claude.py`, `dequantize_bharat.py`, `inspect_qdrant_collections.py`, `patch_auth_flow.py`, `test_ai_case_draft_api.py`, `test_bharat.py`, `test_bharat_gguf.py`, `test_qdrant_integration.py`, `test_qdrant_service.py`

---

## 2. Findings

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M8-01** | Security / Path Traversal | `backend/ml/ner/inference/cloud_loader.py:153-159, 183-189, 232-240` | **Unsanitized S3/GCS/Azure object keys allow `../` directory traversal outside cache dir.** `rel_path = key[len(prefix):].lstrip("/")` is joined straight onto `dest` without `.resolve()` confinement. A malicious bucket/container object key overwrites arbitrary files writable by the backend. | Resolve `local_file = (dest.resolve() / rel).resolve()` and enforce `local_file.is_relative_to(dest.resolve())`. |
| **M8-02** | Security / RCE | `scripts/dequantize_bharat.py:71, 113`, `scripts/bharat_tiny_llm.py:50` | **`trust_remote_code=True` executes arbitrary Python from model directory/repo** (without `local_files_only=True`). | Remove `trust_remote_code=True` (Qwen2 is natively supported) and pass `local_files_only=True`. |

### Medium

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M8-03** | Security / Deserialization | `ml/models/legal_ner/training_args.bin`, `backend/ml/ner/inference/predictor.py:111-114`, `cloud_loader.py:95` | **Pickle-backed `training_args.bin` on disk; `LocalNERPredictor` omits `use_safetensors=True`; `cloud_loader` demands `pytorch_model.bin`.** | Delete `training_args.bin`, pass `use_safetensors=True` in `LocalNERPredictor`, and support/prefer `model.safetensors`. |
| **M8-04** | Security / SSRF | `backend/ml/{embeddings,precedents,ner}/inference/remote_predictor.py` (`39-52`, `37-50`, `23-39`) | **Missing URL scheme/userinfo/host validation, redirect disabling, and outbound auth headers** (unlike `classification/inference/remote_predictor.py:53-72`). | Share `_validate_endpoint_url` across all 4 remote predictors with `follow_redirects=False` and bounded response size. |
| **M8-05** | Security Regression | `scripts/patch_auth_flow.py:4-178` | **Untracked in-place patch script weakens COOP to `unsafe-none` and injects login/OAuth email enumeration (404/409).** | Delete `scripts/patch_auth_flow.py`. |
| **M8-06** | Concurrency | `backend/ml/ner/inference/predictor.py:81-138` | **`LocalNERPredictor._load_model()` executes outside `self._lock`.** Concurrent calls race to load ~1.1 GB weights simultaneously. | Use double-checked locking with `self._lock` inside `_load_model()`. |
| **M8-07** | Bug / OOM | `backend/ml/ner/inference/cloud_loader.py:203-240` | **Unreachable `azure://` branch (`scheme in ("az", "azure")` catches both), unused `account_url`, and `downloader.readall()` buffers >1 GB weights in RAM.** | Separate `"az"` vs `"azure"` URI handling, remove dead `account_url` check, and stream chunks to disk. |
| **M8-08** | Correctness | `backend/ml/ner/inference/cloud_loader.py:90-97, 129-130` | **`_is_cached_valid()` requires `pytorch_model.bin`, breaking `.safetensors` models like `ml/models/legal_ner`.** | Accept either `model.safetensors` or `pytorch_model.bin`. |

### Low & Informational

| ID | Category | Location | Finding | Smallest Effective Fix |
|---|---|---|---|---|
| **M8-09** | Portability | `scripts/dequantize_bharat.py:12`, `bharat_tiny_llm.py:23`, `test_bharat_gguf.py:5-7` | Hardcoded Windows user/drive paths (`C:\Users\HP\...`, `D:\AI-Models\...`). | Read paths from env vars or `argparse`. |
| **M8-10** | Dev Stub | `backend/llm_stub_server.py:10, 23-42, 61-94, 100` | Unauthenticated stub (binds `127.0.0.1:11434`), unbounded message echo, ignores `stream=True`, overwrites prior user messages, unused `json` & `ChatCompletionResponse`. | Bound `messages`/`content`, reject `stream=True`, clean dead code. |
| **M8-11** | Broken Scripts | `scripts/claude.py:6,14,23`, `bharat_tiny_llm.py:22,89-109`, `test_bharat.py:11-12`, `check_db.py:9-16`, `inspect_qdrant_collections.py:10-19`, `audit_all_agents.py` | Wrong `.env` path & KodeKloud test prompt in `claude.py`; broken import & `rfind("assistant:")` spoofing in `bharat_tiny_llm.py`; swallowed errors (`exit 0`) in `test_bharat.py`; unclosed DB pool on error in `check_db.py`; aborts on 1st missing Qdrant collection; mocked LLMs in `audit_all_agents.py`. | Fix or delete stale scratch scripts (`claude.py`), wrap `dispose()` in `finally`, re-raise failures. |
| **M8-12** | Validation | `backend/ml/ner/inference/remote_predictor.py:24,27,111`, `ner/src/schemas.py:13-35,53-57` | `inference_url=""` falls back to env; `timeout_seconds` accepts `bool`/`NaN`/`inf`; overlapping NER spans pass `< previous_start`; `EntitySpan` accepts `bool`; `NERResult` has no `__post_init__`. | Fix `is not None`, `isfinite`/non-bool checks, `entity.start < previous_end`, and add `NERResult.__post_init__`. |
| **M8-13** | Correctness | `backend/ml/ner/inference/predictor.py:156-269` | Sliding-window stride emits partial truncated entity spans alongside full spans across 512-token boundaries. | Merge/deduplicate overlapping spans across windows. |
| **M8-14** | Hygiene | `backend/ml/common/model_metadata.py.bak`, `ner.json` vs `ml/models/legal_ner/config.json` | Leftover `.bak` file; 18 labels in `ner.json` vs 14 entity types in trained checkpoint. | Remove `.bak` file and reconcile label config. |

