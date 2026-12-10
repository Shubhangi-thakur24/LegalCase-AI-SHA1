# Case Workspace RAG and Knowledge Graph Lifecycle

LegalCase currently has no separate `Project` model. A `Case` is the private workspace that owns uploaded documents and their access rules, so RAG and Knowledge Graph activation is scoped to a case workspace.

## Activation

On backend startup, the service:

1. Connects to Qdrant, loads the configured embedding model, validates or creates the configured collection, and builds the hybrid semantic and bilingual BM25 retriever.
2. Connects to Neo4j when `NEO4J_ENABLED=true` and creates the graph constraints and indexes used by document, chunk, entity, and case writes.
3. Reports readiness only after the configured RAG index and graph schema are ready. `/ready` returns `503` while these dependencies are unavailable.

Compose deployments enable Neo4j, persist its `/data` directory, persist the Hugging Face model cache, and start the document worker with the same embedding model and vector collection configuration as the API.

## Ingestion and retrieval

Documents stay case scoped. Processing extracts text, persists chunks in PostgreSQL, embeds them into Qdrant, and updates the keyword index. The graph pipeline writes extracted entities and deterministic citation/statute relationships with the owning `case_id`. The API and queue worker use the same embedding model and collection; the worker does not hardcode vector dimensions.

Case chat authorizes the case before retrieval and applies `case_id` and allowed document filters to dense and lexical results. Generation uses retrieved evidence and the existing citation/provenance checks. Graph routes apply the same case authorization.

## Status

`GET /api/v1/cases/{case_id}/ai-services` returns service status only after checking access to that case. It reports model/embedding configuration, Qdrant availability and case vector count, PostgreSQL chunk count, Neo4j connectivity/schema readiness and case node count, and document-processing counts. It does not report the combined service status as ready when Neo4j is disabled or unavailable, or when Qdrant contains fewer case chunks than PostgreSQL.

The knowledge graph page polls this endpoint and displays RAG and graph state. Empty graph data is shown separately from a healthy graph service.

## Required deployment settings

- `NEO4J_PASSWORD`: required by Compose and must match the Neo4j container and backend.
- `NEO4J_ENABLED=true`, `NEO4J_URI=bolt://legalcase-neo4j:7687`, and `NEO4J_DATABASE=neo4j`.
- `QDRANT_URL`, `QDRANT_COLLECTION_NAME`, and `EMBEDDING_MODEL` must be consistent for API and worker containers.
- The Compose named volumes retain Neo4j graph data, Qdrant vectors, and the Hugging Face model cache across restarts.

## Runtime verification boundary

Container health and the case status route prove dependency connectivity, model/collection initialization, and index consistency. They do not prove a specific legal query is grounded. Deployment verification must also ingest a synthetic, non-sensitive document into a disposable case and retrieve a known phrase with source metadata before calling RAG and graph processing operational.

The opt-in integration test for real embeddings, Qdrant hybrid retrieval, evidence grounded generation formatting, and Neo4j traversal is `backend/test_live_rag_kg_pipeline.py`. Set `LEGALCASE_RAG_KG_E2E=1` only when the configured Qdrant and Neo4j endpoints are a disposable test deployment; the test creates and removes synthetic records.
