# LLD-03: Document Ingestion & Intelligence Pipeline

**Maps to Audit Findings:** `M4-01..M4-20`, `M8-01`, `M8-03`, `M8-06..M8-08`

---

## 1. Upload & Validation Pipeline (Fail-Fast Before Storage)

All upload paths (`POST /cases/{case_id}/documents`, `/documents/batch`, `legal_sources` import, and `document_intelligence/router.py` if retained) must pass a **single shared async-safe validator**:

| File Type | Allowed Extensions / MIME | Structural & Bomb Limits |
|---|---|---|
| **PDF** | `.pdf` / `application/pdf` | `%PDF-` header; open via `pymupdf` in `asyncio.to_thread` to verify valid PDF catalog; `page_count <= 300`; per-page `get_pixmap(dpi)` check: `(rect.width * dpi / 72) * (rect.height * dpi / 72) <= 40_000_000` px (clamp DPI or reject). |
| **DOCX** | `.docx` / `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | `PK\x03\x04` header + `zipfile.ZipFile` inspection in thread: require `[Content_Types].xml` and `word/document.xml`; reject encrypted/non-OOXML ZIPs; `entry_count <= 2000`; `sum(info.file_size) <= 100 MB`; compression ratio `<= 100:1`. |
| **Images** | `.png`, `.jpg`, `.jpeg` / `image/png`, `image/jpeg` | Magic bytes + `PIL.Image.open` + `verify()` in `asyncio.to_thread`; `width * height <= 40_000_000` px. |
| **Plain Text** | `.txt` / `text/plain` | Valid UTF-8 / UTF-16 decode check (reject binary payloads); `size <= 20 MB`. |

### Storage Isolation & Path Confinement
- `store_bytes`: Fix double-dot bug (`f"{uuid4().hex}{ext}"` where `ext` already starts with `.`).
- Partition storage layout:
  - Case documents: `STORAGE_DIR / "documents" / str(case_id) / f"{doc_id}{ext}"`
  - ROI crops: `STORAGE_DIR / "rois" / str(case_id) / str(doc_id) / f"{roi_id}.png"`
  - User avatars: `STORAGE_DIR / "avatars" / f"{uuid4().hex}{ext}"`
- **Mandatory Confinement Helper (`resolve_storage_path`):** Every reader (`processing_service`, `pipeline`, `orchestrator`, `roi_service`, `agents`) must resolve `Path(storage_path).resolve()` and assert `.is_relative_to(STORAGE_DIR.resolve())`.

---

## 2. Asynchronous Document Processing State Machine

```mermaid
stateDiagram-v2
    [*] --> UPLOADED : "File validated & persisted"
    UPLOADED --> QUEUED : "POST /process (or batch intake)"
    QUEUED --> EXTRACTING : "Worker picks job"
    EXTRACTING --> OCR_FALLBACK : "Empty/low-quality native text"
    EXTRACTING --> CANONICALIZING : "Native/Docling text OK"
    OCR_FALLBACK --> CANONICALIZING : "Bounded Tesseract (timeout=30s, single image_to_data call)"
    CANONICALIZING --> ENRICHING : "Valid CanonicalDocument (width>0, height>0)"
    ENRICHING --> INDEXING : "LLM/Local Classifier + NER + ROIs + Embeddings"
    INDEXING --> PROCESSED : "DB chunks + Qdrant + Neo4j committed"
    INDEXING --> REVIEW_REQUIRED : "Low OCR/NER quality threshold"
    EXTRACTING --> FAILED : "Corrupt / Bomb / Timeout"
    CANONICALIZING --> FAILED : "Schema error"
    ENRICHING --> REVIEW_REQUIRED : "Optional LLM enrichment degraded"
```

### Worker Execution Rules (No `asyncio.run()` in FastAPI)
1. **API Handler (`POST /cases/{case_id}/documents/{doc_id}/process`):**
   - Validates `EDITOR` role, sets `status="QUEUED"`, enqueues `process_document_job(case_id, doc_id)` to Redis, returns `202 Accepted` (or runs synchronously only in explicitly configured test/inline mode via `await asyncio.to_thread(...)`).
2. **Async-Safe LLM Calls Inside `LLMNERClient` & `LLMClassifier`:**
   - Convert `_call_llm` and `classify` to native `async def` when used by async orchestrators, OR when invoked from a sync worker thread, ensure **no event loop is running on that thread** (never call `asyncio.run()` on FastAPI's event loop thread!).
3. **Batch Upload Atomicity:**
   - Validate each file once (no double `validate_upload_file` inside `store_upload`).
   - Check `if total_bytes + size > max_batch_bytes:` *before* adding `size` to `total_bytes`.
   - On DB commit failure, clean up stored files on disk in `except`.

---

## 3. Canonical Schema, Docling & Metadata Contracts

- **Fix Stage 5 (`_build_canonical`):**
  - If `docling_result` succeeded, use `docling_result.canonical_document` rather than discarding it.
  - When falling back to PyMuPDF/OCR pages, populate real `width`/`height` from `page.rect` (defaulting to `1.0` for plain `.txt` files where pixel dimensions do not exist, or making dimensions `Optional[float] = Field(default=None, gt=0)` for non-visual text).
  - Never emit empty `Block` objects (`text_original=""`).
- **Fix `DoclingExtractor` Handle Lifetime:** Render any OCR-fallback page pixmaps *while* `with pymupdf.open(...) as pdf:` is still open; compute table column count from cells instead of `len(int)`.
- **Fix `processing_service.py` Bugs:**
  - Use `orchestrator.roi.to_storage_dict(c)` and `orchestrator.colpali.to_storage_dict(e)`.
  - Do **not** spread `Document.processing_metadata` (which contains full page text) into every `DocumentChunk.metadata_` row; store only `{filename, chunking_method, extraction_method, page_number, chunk_metadata}` per chunk.
  - Fix `_entities_and_evidence_from_canonical` in `backend/api/documents.py:138` to bind `etype` inside the evidence loop.

---

## 4. Prompt-Injection & ML Loader Hardening

- **LLM Classifier & LLM NER Delimiters:** Escape/strip `<<SOURCE_TEXT>>` and `<<END_SOURCE_TEXT>>` (or wrap document chunks inside JSON with randomized boundary tokens `<<DOC_{nonce}>>`).
- **Mandatory Grounding Check (`LLMNERClient._validate_and_align`):** Even when `block_id` is returned, verify `entity.source_text in block["text_original"]` and `entity.evidence_text in block["text_original"]`; reject hallucinated/injected entities.
- **Batch Offset Integrity:** Advance `offset += len(batch)` dynamically in `LLMNERClient.extract_entities` so blocks `[20:40]` are never dropped on character-budget truncation.
- **ML Predictor & Cloud Loader Hardening:**
  - `LocalNERPredictor`: use double-checked locking around `_load_model()`, pass `use_safetensors=True`, and merge overlapping spans across 512-token stride windows.
  - `CloudModelLoader`: canonicalize S3/GCS/Azure keys and enforce `local_file.is_relative_to(dest.resolve())`; accept `model.safetensors` or `pytorch_model.bin`; stream Azure blobs in chunks; delete `ml/models/legal_ner/training_args.bin` and `backend/ml/common/model_metadata.py.bak`.

