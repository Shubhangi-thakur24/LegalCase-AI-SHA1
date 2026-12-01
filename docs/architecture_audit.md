# LegalCase AI Architecture Audit

## Backend
- FastAPI app (backend/main.py), routers under backend/api, services under backend/services.
- Agents: backend/agents (base, enums, schemas, context); summarization agent (Saar) with prompts, schemas, validator; document processing, courtroom, ecourts, etc.
- RAG: backend/rag (llm providers: bharat_gguf_provider, llm_factory); retrieval and vectorstore.
- Knowledge graph: backend/knowledge_graph; legal_sources; web_research.
- DB: PostgreSQL (asyncpg), Redis, Qdrant, Neo4j.
- Config: backend/core/config.py, .env.

## Frontend
- Vite + TypeScript (frontend/src), tests in frontend/tests, dist build.
- API integration likely via backend endpoints.

## Key gaps
- Saar prompts were broken (fixed).
- llama-cpp-python not installed locally, blocking real inference tests.
- Duplicate LLM_PROVIDER in .env (fixed first to bharat_gguf).
