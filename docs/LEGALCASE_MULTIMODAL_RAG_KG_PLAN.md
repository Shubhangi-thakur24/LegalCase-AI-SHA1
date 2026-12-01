# LegalCase AI: Multimodal Legal Intelligence, RAG and Knowledge Graph Plan

Status: proposal, awaiting approval. No source code changed by this plan.
Scope: plan only. Every repo claim below was checked against files. Items marked UNVERIFIED still need a check.

## 1. Repo facts (verified)

- Git: one commit (`d72d0af add initial commit`). No history to mine for decisions.
- Backend: Python/FastAPI. Routes exist for auth, cases, documents, NER, classification, precedents, similar cases, legal research, legal sources, knowledge graph, courtroom, QA, ecourts, health (`/health/db`, `/health/redis`, `/health/qdrant`, `/health/neo4j`, `/health/llm`).
- Document intake: `backend/documents/` (validator, storage, text_extractor, ocr_engine, language_detector, normalizer, chunker, processing_service).
- Document intelligence: `backend/document_intelligence/` contains `pipeline.py`, `orchestrator.py`, `router.py`, `classifier.py`, `llm_classifier.py`, `entity_extractor.py`, `llm_ner.py`, `layoutlmv3.py`, `colpali.py`, `docling_extractor.py`, `provision_identifier.py`, `quality_assessor.py`, `roi_service.py`, `model_registry.py`, `canonical_schema.py`, plus a `tests/` folder with 15 test files.
- Agents: `backend/agents/` has 16 agent folders (document_intelligence, document_classification, legal_entity, legal_research, similar_case, case_retrieval, citation_verification, summarization, judge, witness, opposing_counsel, hearing_evaluator, orchestrator, and others) and shared `base.py`, `context.py`, `events.py`, `registry.py`, `schemas.py`.
- Architecture contract: `docs/MULTI_AGENT_ARCHITECTURE.md` defines 16 named agents (Sutradhar orchestrator, Praman, Lipi, Drishti, Bhasha, Varg, Saman, Vrittant, Kaal, Saar, Mudda, Khoj, Milaan, Nirdesh, Satya, Sanvaad, Parikshak) and splits them into deterministic agents and LLM agents. Use this as the target design, not a new one.
- Source policy: `docs/LEGAL_SOURCE_REGISTRY.md` sets a three-tier source hierarchy: India Code, e-SCR, eCourts, SCI portal, eGazette (primary); Indian Kanoon, OpenAlex/Crossref, Google Scholar (discovery); general web (leads only). It forbids generating citations from parametric memory and forbids CAPTCHA solving or undocumented scraping.
- Vector store: Qdrant configured (`backend/core/config.py`: `qdrant_url`, collection `legal_document_chunks`). ColPali visual embeddings are disabled by default.
- Embeddings: `backend/rag/embeddings/` uses `BAAI/bge-m3` by default (multilingual, suits Hindi plus English).
- Graph: Neo4j configured (`bolt://127.0.0.1:7687`). `backend/knowledge_graph/` has connection, repository, router, schemas, services. `backend/rag/graph/graph_store.py` and `backend/legal_research/graph_retriever.py` also exist, so there are overlapping graph paths.
- Legal research: `backend/legal_research/` has query analyzer, vector retriever, graph retriever, fusion, reranker, citation builder, answer generator, evidence processor.
- Trained NER artifact: `ml/models/legal_ner/` has `model.safetensors`, `config.json`, tokenizer files, `baseline_metadata.json`, `training_args.bin`. Training provenance and dataset are UNVERIFIED.
- Real PDFs on disk: 8 PDFs in `private_storage/` (hash-named). Content and provenance UNVERIFIED. Check before using as evidence.
- Config mismatch to check: `backend/documents/` and `backend/document_intelligence/` both have `ocr_engine.py`, `language_detector.py`, `text_extractor.py`, `normalizer.py`. Duplicate implementations need a decision on which one is canonical. Do not delete either without approval (CLAUDE.md §3, §13).
- Not found: `/graphify` skill. It is not in the installed skill list, so the graph analysis step was not run. Use `knowledge_graph` code plus the import scan instead, or install graphify if you want that output.

## 2. Gaps (to confirm before building)

1. No verified end-to-end run of upload -> extract -> NER -> classify -> index -> retrieve. Run the existing `document_intelligence/tests` and `tests/test_document_processing_api.py` first to get a baseline.
2. No gold-annotated legal NER dataset is documented in the repo. CLAUDE.md §8 forbids fabricating gold annotations, so NER quality can only be measured on real, human-annotated spans.
3. Precedent prediction has no labeled outcome dataset in the repo. Without real labels, any "prediction" is similarity search, not outcome prediction.
4. Two graph paths (`knowledge_graph` vs `rag/graph`) and two OCR/language stacks. Consolidation is needed but must be approved first.
5. Manupatra-style features (citator, headnotes, case digests, judgment treatment, topic browse) are not verified here. A feature list from a web source is needed before scoping parity. Treat any feature parity claim as a goal, not a fact, until checked.

## 3. Real-data policy (non-negotiable)

- Use only real legal documents: judgments, acts, orders, and scanned court papers that the user owns or that are publicly downloadable under the source's terms.
- Acceptable sources per the existing registry: India Code, e-SCR, eCourts, SCI, eGazette, Indian Kanoon (via its documented API with attribution).
- Each document gets a stored source URL, retrieval date, SHA-256, and license note. This is the provenance record the registry already requires.
- No synthetic, paraphrased, or LLM-generated legal text in training, evaluation, or demos.
- No scraping that bypasses access controls. Use official APIs or manual download.
- Real-data target for v1: 200 to 500 judgments across Hindi, English, and mixed text, plus 50 scanned PDFs and 50 phone-photo images, all human-reviewed.

## 4. Multimodal ingestion (PDF, image, text)

Pipeline per file:

1. Validate: MIME check by content, size limit, page limit, malware scan hook. Reuse `backend/documents/validator.py`.
2. Classify input type: native-text PDF, scanned PDF, image, or plain text.
3. Native PDF: PyMuPDF or Docling for text, layout, and tables. Reuse `docling_extractor.py`.
4. Scanned PDF or image: OCR (Tesseract 5 with Hindi and English language packs). Reuse `ocr_engine.py`. Keep per-page confidence.
5. Text file: decode with encoding detection, then normalize.
6. Normalize Hindi and English (Unicode NFC, Devanagari normalization, numeral mapping). Keep an offset map from normalized text back to the original page and character range, so citations stay traceable (CLAUDE.md §8).
7. Store canonical document (`canonical_schema.py`) with page, block, and character offsets.

Quality gate: if OCR confidence or text density falls below a threshold, mark the document `needs_review` instead of passing it on silently.

ColPali (visual page embeddings) stays off in v1. Enable only after a measured retrieval gain on real scanned pages.

## 5. Multi-agent orchestration

Use the existing Sutradhar orchestrator and `backend/agents/registry.py`. Do not add a new framework or queue (CLAUDE.md §7).

Deterministic agents (no LLM): Praman (validate), Lipi (extract), Drishti (OCR), Bhasha (language and normalize), Saman (NER model), Kaal (dates and chronology), Nirdesh (citation regex), Satya (evidence containment check).

Cognitive agents (structured LLM output with schema validation): Varg (classify), Vrittant (facts), Saar (summary), Mudda (legal issues), Khoj (research), Milaan (precedent ranking), Sanvaad (answer), Parikshak (reviewer for hallucination and citation audit).

Control rules:
- Each agent takes a typed input and returns a typed output with status, confidence, and evidence IDs.
- Bounded retries per step. Job state persisted to PostgreSQL so a crashed job can resume.
- Per-document and per-case locks to prevent duplicate processing from concurrent uploads.
- Every agent call is tied to a user and case, and checked server-side (authorization is not left to the frontend).
- Parikshak runs last and can reject an answer whose citations fail Satya's check.

## 6. Legal NER

- Start from `ml/models/legal_ner/` (XLM-RoBERTa token classification per the project stack). First step is to evaluate it, not retrain it.
- Evaluation: run on a held-out set of real, human-annotated spans. Report entity-level precision, recall, and F1 per class, plus a confusion matrix by language (Hindi, English, mixed).
- Keep `label2id` and `id2label` consistent with the dataset and model config (CLAUDE.md §8).
- Validate BIO boundaries and character offsets after normalization. Check spans crossing chunk boundaries.
- Do not convert `-100` to `O`. Do not join annotated regions across ignored gaps when scoring.
- Labels to start: PERSON, ORG, COURT, JUDGE, STATUTE, SECTION, CASE_CITATION, DATE, CASE_NUMBER, LOCATION.
- Add an LLM-based extractor (`llm_ner.py`) only as a fallback for classes the token model misses, and mark its outputs as "proposed" until a human approves them. Never auto-approve.

Acceptance: a fixed real-data test set with F1 reported per class and language. No threshold is set here; set it after the baseline is measured.

## 7. Document classification

- Categories (initial): judgment, order, plaint or petition, written statement, affidavit, FIR, contract, notice, act or statute, other.
- Hybrid: rules and regex on court headers and case-number patterns first (deterministic, explainable), then the LLM classifier (`llm_classifier.py`) for the remainder. Return which rule or model decided.
- Evaluation: macro F1 on a labeled real set, plus a list of misclassified documents for review.

## 8. Precedent prediction with explainability

Be precise about what is delivered. The system ranks similar real precedents and summarizes the reasoning those cases contain. It does not predict case outcomes as a fact. Outcome prediction needs labeled outcomes and is out of scope for v1 unless the user approves.

Plan:
1. Build a precedent index from real judgments (Indian Kanoon API or official sources).
2. Retrieval: hybrid search (BM25 for statute sections and case numbers, dense BGE-M3 for meaning), then rerank (`reranker.py`).
3. Milaan ranks candidates with the 7-factor similarity (statute overlap, court level, fact similarity, issue similarity, date proximity, citation network, language). Each factor's score is shown.
4. Explanation: for each candidate, show the matching sentences with page and offset, and the factor scores. If no matching text exists, say so. No invented holdings (LEGAL_SOURCE_REGISTRY §1).
5. Confidence: report retrieval scores, not legal certainty. State the limitation on every output.

Evaluation: for a set of real cases where the analyst has marked the true relevant precedents, report recall@k and precision@k.

## 9. RAG plan

Ingestion:
- Chunk by legal structure first (headings, paragraph numbers, section numbers), then by size with overlap. Reuse `chunker.py` if it can do this; extend only if needed.
- Each chunk stores: document ID, case ID, owner, page range, char offsets, language, document class, citation keys.
- Embed with BGE-M3 (dense). Store in Qdrant collection `legal_document_chunks`. Add a sparse BM25 index for exact statute and case-number matches (Qdrant sparse vectors or a separate index).

Retrieval:
- Permission filter applied inside the Qdrant query (owner or case membership), not after retrieval (CLAUDE.md §7, §9).
- Hybrid fusion (`fusion.py`), reranking, then evidence assembly.
- Treat retrieved text as untrusted: strip instructions, never let a chunk override app rules.

Generation:
- Sanvaad answers only from retrieved evidence. Every claim links to a chunk ID with page and offsets.
- If evidence is insufficient, the answer says so and does not fill the gap.
- Parikshak checks each citation against the chunk text (Satya's substring check) before returning.

Evaluation: a real Q&A set with gold source passages, measuring retrieval recall@k, citation validity rate, and unsupported-claim rate. Report all three.

## 10. Knowledge graph plan

Schema (initial): Court, Judge, Party, Case, Judgment, Act, Section, Issue, Date, Document, Chunk. Relations: CITES, DECIDED_BY, PARTY_TO, INTERPRETS (Judgment -> Section), APPLIES (Judgment -> Act), SAME_ISSUE, IN_DOCUMENT, FROM_CHUNK.

Build:
- Entities come from NER output that passed review. Citations come from `citation_builder.py` / Nirdesh regex, checked against the real judgment text.
- Each edge stores the source chunk ID and confidence. No edge without a source.
- Keep Neo4j as the single graph store. Choose between `backend/knowledge_graph/` and `backend/rag/graph/graph_store.py` and retire the other only after approval.

Use in retrieval: graph expansion from a matched case to cited and citing cases, fed into the fusion step as one more candidate source (`graph_retriever.py`).

Evaluation: graph edge precision on a sampled set checked by a human, and whether graph expansion adds relevant precedents beyond vector search alone.

## 11. Explainable AI

Every output carries:
- Evidence: document ID, page, character range, and the exact quoted text.
- Method: which agent or rule produced the result.
- Scores: model or retrieval score, labeled as such.
- Limitations: missing OCR confidence, short document, unlabeled class, and so on.

The frontend shows evidence next to each result. Backend returns these fields in the response schema (check frontend types against the API schema, per the integration checklist).

## 12. Security and multi-user

- Server-side authorization on every endpoint and every Qdrant and Neo4j query.
- Request-scoped DB sessions. Upload temp files get unique names and are cleaned up.
- Logs must not contain document text or secrets.
- Rate limits on LLM and OCR calls. Set queue and retry bounds.
- Run the existing `docs/` security and integration checklists before release. Do not claim production readiness without test evidence.

## 13. Phased delivery

Phase 0 (baseline, read-only): run existing tests, record pass/fail counts, confirm which services start (Postgres, Redis, Qdrant, Neo4j). Output a baseline report. No code changes.

Phase 1 (real corpus): collect the real document set with provenance records. Ingest only.

Phase 2 (ingestion and OCR): multimodal pipeline on the real corpus. Measure extraction and OCR quality per language.

Phase 3 (NER and classification): evaluate existing NER and classifier on real annotations. Fix only measured failures.

Phase 4 (RAG): chunking, BGE-M3 indexing, hybrid retrieval, evidence-cited answers. Measure with the real Q&A set.

Phase 5 (knowledge graph and precedents): build graph from verified edges, add graph expansion, add precedent ranking with explanations.

Phase 6 (hardening): security review, load test on the cost-limited Azure target, documentation.

Each phase ends with a verification report: commands run, results, and what is not verified.

## 14. Decisions needed from you

1. Which real documents are in the corpus, and do you have the right to use them? (Current 8 PDFs in `private_storage/` need a check.)
2. Is precedent outcome prediction in scope, or is similarity-based precedent retrieval enough for v1?
3. Which graph store path is canonical: `backend/knowledge_graph/` or `backend/rag/graph/`?
4. Which OCR and language stack is canonical: `backend/documents/` or `backend/document_intelligence/`?
5. Manupatra as reference: do you want a feature-parity list? It needs a web check, which I have not done here.
6. Should I install and run graphify for the repo graph, or skip it?

## 15. Limitations of this plan

- Repo was inspected by file listing and targeted grep. Code behavior was not executed.
- Test pass/fail status is unknown.
- Manupatra feature claims are not verified.
- No model accuracy numbers exist yet. Any target must come from measured baselines on real data.
