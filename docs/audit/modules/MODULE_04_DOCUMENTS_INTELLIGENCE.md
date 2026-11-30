# Module 4 Audit Report: Documents & Document Intelligence

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security, Upload Validation, Path Safety, Prompt Safety, Concurrency, Correctness)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Scope & Files Reviewed

- **API Routers:** `backend/api/documents.py`, `backend/api/classification.py`, `backend/api/ner.py` (plus cross-check of `backend/api/auth.py` avatar routes and `backend/document_intelligence/router.py`)
- **Documents Package (`backend/documents/` — all 11 files):** `__init__.py`, `chunker.py`, `document_text_extractor.py`, `language_detector.py`, `normalizer.py`, `ocr_engine.py`, `processing_service.py`, `processor.py`, `storage.py`, `text_extractor.py`, `validator.py`
- **Document Intelligence (`backend/document_intelligence/` — all source files):** `canonical_schema.py`, `classifier.py`, `colpali.py`, `docling_extractor.py`, `entity_extractor.py`, `evaluation.py`, `evaluation/evaluate_models.py`, `exceptions.py`, `inference_client.py`, `language_detector.py`, `layoutlmv3.py`, `llm_classifier.py`, `llm_ner.py`, `model_registry.py`, `ocr_engine.py`, `orchestrator.py`, `pipeline.py`, `provision_identifier.py`, `quality_assessor.py`, `roi_service.py`, `router.py`, `schemas.py`, `service.py`, `text_extractor.py`, `text_normalizer.py`
- **Storage Directories Checked:** `private_storage/` (contains `rois/` and uploaded artifacts), `storage/`

---

## 2. Trust Boundaries & Positive Controls

- All endpoints in `backend/api/documents.py` enforce `get_current_user` + `get_authorized_case` (`VIEWER`/`EDITOR` as appropriate) and scope queries by `Document.case_id == case_id`.
- `validate_upload_file` (`backend/documents/validator.py`) enforces extension allowlist, MIME allowlist, size cap, magic-byte prefix checks, and PIL image verification (`<= 40 MP`) for images.
- `store_upload` generates randomized UUID filenames (`uuid4().hex`) rather than trusting client filenames on disk.

---

## 3. Findings

### Critical

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M4-01** | Security / Isolation | `backend/documents/storage.py:18, 93-134`, `backend/api/auth.py:848-851, 866-881` | **Unauthenticated access to `private_storage/` via `/api/v1/auth/avatars/{filename}`.** Case documents and avatars share flat `private_storage/`. `get_avatar` has no auth dependency, no extension allowlist, and no user-avatar ownership check, allowing unauthenticated download of any known `<uuid32>.<ext>` case document. | Isolate avatars in `STORAGE_DIR / "avatars"`, require `Depends(get_current_user)` (or verify against `User.avatar_url`), and restrict `get_avatar` to `{".png", ".jpg", ".jpeg"}`. |

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M4-02** | Runtime Crash / Async | `backend/document_intelligence/llm_ner.py:373-389`, `llm_classifier.py:183-198`, `backend/documents/processing_service.py:290` | **`asyncio.run()` called inside running FastAPI event loop.** `process_stored_document` runs `orchestrator.run(...)` synchronously on the event loop; both `LLMNERClient._call_llm` and `LLMClassifier.classify` detect an active loop and still call `asyncio.run(coro)`, crashing Stages 8–9 with `RuntimeError`. | Run `await asyncio.to_thread(orchestrator.run, ...)` in `processing_service.py:290` and use a worker thread if invoking `asyncio.run` from sync wrappers. |
| **M4-03** | Correctness / Crash | `backend/document_intelligence/orchestrator.py:430-484`, `canonical_schema.py:113-114, 192-193` | **`_build_canonical` guarantees Pydantic `ValidationError` (`width=0.0, height=0.0`) & ignores `docling_result`.** Stage 5 (`CANONICAL_JSON`) always fails validation, skipping downstream Stages 7, 8, 11, and 12 and forcing `overall_status = FAILED`. | Reuse `docling_result.canonical_document` when available, populate real page dimensions from PyMuPDF (or make fallback dimensions optional), and skip empty text blocks. |
| **M4-04** | Correctness / Crash | `backend/documents/processing_service.py:289, 383-393` | **`NameError` on `roi` / `colpali` in `processing_service.py`.** Calls `roi.to_storage_dict(c)` and `colpali.to_storage_dict(e)` instead of `orchestrator.roi` and `orchestrator.colpali`, crashing as soon as canonical generation produces ROIs or ColPali crops. | Replace with `orchestrator.roi.to_storage_dict(c)` and `orchestrator.colpali.to_storage_dict(e)`. |
| **M4-05** | Correctness / 500 | `backend/api/documents.py:98-145` (line `138`) | **`UnboundLocalError` / mislabeled evidence in `_entities_and_evidence_from_canonical`.** Line 138 reads `etype` leaked from the first loop, mislabeling all evidence with the last entity's type or crashing with `UnboundLocalError` on `GET /{case_id}/documents/{document_id}`. | Compute `etype = entity.get("entity_type") or "other"` inside loop 2 (`lines 124-144`). |
| **M4-06** | Security / Prompt Injection | `backend/document_intelligence/llm_classifier.py:139-148`, `llm_ner.py:208-223` | **Sentinel tag breakout (`<<END_SOURCE_TEXT>>`) in `LLMClassifier` and `LLMNERClient`.** Untrusted document text is interpolated raw inside `<<SOURCE_TEXT>>...<<END_SOURCE_TEXT>>`, allowing adversarial documents to hijack classification labels and entity extraction. | Strip/escape sentinel tags or use randomized boundary markers / JSON-encoded payloads. |
| **M4-07** | Security / Integrity | `backend/document_intelligence/llm_ner.py:97-109, 267-285` | **`LLMNERClient._validate_and_align` skips source-text verification when `block_id` is supplied.** An injected or hallucinating LLM can emit fabricated `source_text`/`evidence_text` paired with any real `block_id`. | Verify `entity.source_text in block["text_original"]` (and `evidence_text`) even when `block_id` matches. |
| **M4-08** | Security / DoS | `backend/documents/validator.py:15-18, 105-111, 174-205`, `document_text_extractor.py:17` | **DOCX validation checks only 4-byte `PK\x03\x04` header.** Allows arbitrary ZIP files (`.zip`/`.jar`) and decompression ZIP bombs to reach `python-docx`, causing memory/CPU exhaustion. | Inspect OOXML entries (`[Content_Types].xml`, `word/document.xml`), entry count, uncompressed byte total, and compression ratio before accepting `.docx`. |
| **M4-09** | Security / DoS | `backend/documents/validator.py:11-14`, `text_extractor.py:48-59`, `processor.py:207-220,250-254`, `ocr_engine.py:165-172`, `docling_extractor.py:358`, `roi_service.py:153` | **PDF validation lacks page-count / MediaBox pixmap caps.** `extract_pdf_text` iterates all pages before truncation; `extract_scanned_pdf_text` has no `max_pages` cap; `get_pixmap(dpi=...)` never checks `page.rect` dimensions, enabling multi-GB pixmap OOM DoS from crafted PDFs. | Enforce `max_pages` inside extraction/OCR loops and validate computed pixel area against a safe cap before calling `get_pixmap()`. |
| **M4-10** | Security / DoS | `backend/document_intelligence/router.py:28-67` | **Unbounded, unvalidated upload in `document_intelligence/router.py`.** Reads entire `UploadFile` into RAM without size/MIME/magic-byte checks (currently unmounted in `main.py`, but exported). | Enforce `validate_upload_file` and size limits, or remove the dead router. |

### Medium & Medium-High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M4-11** | Performance / Async | `processing_service.py:289-298`, `api/documents.py:654,761`, `storage.py:77-80,105`, `validator.py:119-131` | **Synchronous blocking I/O & HTTP calls in `async def` handlers.** File writes, PIL verification, full Docling/PyMuPDF orchestration, and remote ML `httpx.post` calls block the FastAPI event loop. | Offload via `await asyncio.to_thread(...)` or async HTTP clients. |
| **M4-12** | Security / Rate Limit | `backend/api/classification.py:67-76`, `backend/api/ner.py:83-92` | **Missing rate limits on `/api/v1/classification/predict` and `/api/v1/ner/extract`.** Accepts 1M-char payloads without throttling. | Add `request: Request` and `@limiter.limit("10/minute")`. |
| **M4-13** | Security / Validation | `backend/documents/validator.py:113-141` vs `151-210`, `storage.py:79` | **`validate_document_file` skips PIL `verify()` and 40MP bomb check.** Files stored via `store_bytes` (e.g. `legal_sources` import) bypass image bomb protection. | Share PIL verification & pixel-count checks across `validate_upload_file` and `validate_document_file`. |
| **M4-14** | Correctness / Bug | `backend/documents/storage.py:63, 73` | **Double-dot filenames (`<uuid>..pdf`) written by `store_bytes`.** | Change `f"{uuid.uuid4().hex}.{extension}"` to `f"{uuid.uuid4().hex}{extension}"`. |
| **M4-15** | Performance / Subprocess | `backend/documents/ocr_engine.py:71-82`, `processor.py:90-91` | **Tesseract spawned twice per image with no timeout.** Runs both `image_to_data` and `image_to_string` without `timeout=`. | Reconstruct text from `image_to_data` (dropping duplicate call) and pass `timeout=30`. |
| **M4-16** | Correctness / Data Loss | `backend/document_intelligence/llm_ner.py:329-335` | **Batch char-cap truncation drops blocks `[20:40]`.** `offset` advances by `40` even when `batch` is sliced to `20`. | Advance `offset += len(batch)` dynamically while enforcing `max_chars_per_batch`. |
| **M4-17** | Correctness / Crash | `backend/document_intelligence/orchestrator.py:121-130, 239, 305, 327, 350-355, 387-391` | **`None` LLM client crashes, `None` `EVIDENCE_ALIGNMENT` stage attribute access, and duplicate PDF rendering.** | Guard `self.llm_ner is None` / `self.llm_classifier is None`, avoid accessing uncreated stages, reuse rendered images across Stages 11–12, and skip non-PDF formats. |
| **M4-18** | Correctness / Crash | `backend/document_intelligence/docling_extractor.py:67-68, 190-196, 358, 470-471` | **PyMuPDF `Page` handles held past closed `Document`; `len(0)` `TypeError`; duplicate dict keys.** | Keep `pdf` open or reopen per fallback page, fix `columns` length computation, and deduplicate mapping keys. |
| **M4-19** | Performance / Logic | `backend/api/documents.py:463-467, 494`, `storage.py:94,126` | **Batch upload double-validates every file & inflates `total_bytes` on oversized rejections.** | Validate once and update `total_bytes` only for accepted files. |
| **M4-20** | Storage Bloat | `backend/documents/processing_service.py:324-395, 418-425` | **Full `processing_metadata` spread into every `DocumentChunk.metadata_` row + duplicated page text.** | Store only chunk-scoped metadata in `DocumentChunk.metadata_`. |

### Low

- **`backend/documents/processing_service.py:229-231`, `pipeline.py:116-120`, `orchestrator.py:153,353`, `roi_service.py:148`:** Missing `Path(storage_path).resolve().is_relative_to(STORAGE_DIR.resolve())` defense-in-depth confinement check.
- **`backend/ml/{ner,precedents}/inference/remote_predictor.py`:** Missing `_validate_endpoint` check (`http`/`https`, no userinfo).
- **`backend/api/documents.py:186-203`:** Unreachable copy-paste code after `return` referencing undefined `include_text`.
- **`backend/document_intelligence/provision_identifier.py`, `classifier.py`, `entity_extractor.py`, `evaluation.py`, `model_registry.py`, `inference_client.py`:** Legacy/duplicate modules; `provision_identifier.py` uses unbounded `re.DOTALL` `.*?`.

---

## 4. Needs Validation & Verification Status
- Run document processing & layout-aware bilingual tests (`tests/test_document_processing_api.py`, `backend/document_intelligence/tests/test_layout_aware_bilingual.py`) once PostgreSQL and Tesseract/Docling dependencies are verified in CI.

