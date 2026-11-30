# Hybrid legal research

The authenticated `POST /api/v1/cases/{case_id}/web-research` endpoint combines case-scoped Khoj retrieval (Qdrant vectors, lexical search, and Neo4j graph context) with live legal web sources. The stream endpoint is `/api/v1/cases/{case_id}/web-research/stream`. Private cases are blocked from external search.

## Configuration

Set `WEB_SEARCH_ENABLED=true` and `TAVILY_API_KEY` in the backend environment to enable Tavily search and extraction. The connector registry also keeps the existing official-source connectors and DuckDuckGo fallback. Keep provider keys in deployment secrets or the ignored backend `.env`; never place them in frontend configuration or source control.

Answer generation uses the existing `LLMFactory`. Set `LLM_PROVIDER=kk_kodekey`, `KODEKEY_API_KEY`, `KODEKEY_BASE_URL`, and `KODEKEY_MODEL` to make the KodeKloud KodeKey endpoint primary. Gemini can remain configured as a provider fallback; a Gemini key is not required for KodeKey generation. The factory also accepts legacy `KLOUDKEY_API_KEY` and `KODECLOUD_API_KEY` aliases.

Qdrant and Neo4j use the existing LegalCase settings and services. Supabase-hosted Postgres uses the existing SQLAlchemy session and `audit_logs` table; each successful case research request records bounded source metadata, verification status, URLs, and evidence excerpts for auditability. No schema migration is needed.

## Evidence and citations

Local retrieval and connector searches run concurrently; page extraction and citation checks are bounded and concurrent. Duplicate URLs are removed, official Indian legal domains are classified as primary sources, and other sources remain labeled as legal databases or third-party material. Search rank, page access, and keyword overlap are heuristics; none proves that a decision is binding, current, or legally correct. Generated answers cite retrieved source labels, disclose gaps, and treat fetched page text as untrusted content.

## Setup

1. Add the Tavily and KodeKey credentials to the backend secret store or ignored backend `.env`.
2. Set `LLM_PROVIDER=kk_kodekey` and `WEB_SEARCH_ENABLED=true`.
3. Ensure the existing Postgres/Supabase, Qdrant, and Neo4j services are available. Neo4j may remain disabled; retrieval reports degraded availability.
4. Restart the backend and call the authenticated case web-research endpoint. Research requests for `PRIVATE` cases are intentionally rejected before external content is sent.
