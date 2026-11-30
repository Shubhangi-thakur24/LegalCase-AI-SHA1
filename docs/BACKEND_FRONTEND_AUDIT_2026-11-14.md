# Backend and Frontend Service Audit

**Date:** 2026-11-14  
**Scope:** Backend, frontend, service integrations, and local runtime availability.  
**Method:** Source review plus a read-only check for local listener ports. No services were started and no tests/build were run.

## What this repo does

LegalCase AI is a React/Vite frontend backed by a FastAPI application. The backend integrates PostgreSQL for durable records, Redis for cache/rate limits/session revocation, Qdrant for vector retrieval, Neo4j for knowledge-graph features, and configurable LLM providers. I assumed a local developer setup with one user; cloud-service availability cannot be established from source alone.

## Runtime status observed

The current environment had no listener on the expected local ports checked: frontend 5173/3000, API 8000, PostgreSQL 5432, Redis 6379, Qdrant 6333, or Neo4j 7687. This means I could not confirm any local service is running perfectly. The checked-in [operational audit](audit/SUBSYSTEMS_OPERATIONAL_AUDIT.md) (2026-11-10) also reports PostgreSQL and Redis offline, and describes Qdrant/Neo4j/LLM integrations as cloud or configuration dependent. Those cloud statuses were not live-tested during this audit.

| Service | Current evidence | Impact if unavailable |
|---|---|---|
| Frontend dev server | No listener on 5173/3000 | UI is not being served locally |
| FastAPI | No listener on 8000 | UI API calls cannot reach local backend |
| PostgreSQL | No listener on 5432; prior operational audit says offline | Login, cases, documents, and other persisted data operations fail |
| Redis | No listener on 6379; prior audit says offline | Rate limiting/session revocation/cache may degrade |
| Qdrant | No local listener on 6333; configured cloud health not checked | Semantic retrieval/case chat can fail when cloud endpoint is unreachable |
| Neo4j | No local listener on 7687; configured cloud health not checked | Knowledge graph operations may be unavailable |
| LLM providers | Not live checked | AI features depend on provider credentials, endpoint reachability, and model response format |

## Findings

### Must fix

1. **Frontend document list calls an API route that is not implemented** ([documents.ts](../frontend/src/api/documents.ts), [documents.py](../backend/api/documents.py)).  
   **Problem:** `listAcrossCases()` requests `GET /documents`; the backend router is case-scoped and does not expose that collection route. Dashboard/document-index requests therefore get a 404.  
   **Fix:** Add a paginated cross-case endpoint with case access checks, or call existing case-scoped routes.

2. **Refresh-cookie session restoration is incomplete** ([httpProvider.ts](../frontend/src/services/auth/httpProvider.ts), [useAuth.tsx](../frontend/src/hooks/useAuth.tsx)).  
   **Problem:** The app startup path calls `/auth/me` with the access token held only in memory. After a browser reload that token is gone, so the refresh cookie cannot restore the session through this path.  
   **Fix:** Restore with the refresh-cookie flow before requesting `/auth/me`.

3. **Refresh requests do not satisfy backend CSRF validation** ([httpProvider.ts](../frontend/src/services/auth/httpProvider.ts), [csrf.py](../backend/core/csrf.py)).  
   **Problem:** The backend requires an allowed Origin and matching `csrf_token` cookie/`X-CSRF-Token` header. The frontend refresh path shown in the existing audit omits that header, so token renewal is rejected with 403.  
   **Fix:** Send the readable CSRF cookie value as `X-CSRF-Token` on refresh and cover the flow with a focused test.

### Should fix

4. **Core data services are unavailable in this environment.**  
   **Problem:** PostgreSQL and Redis have no local listeners, consistent with the November 10 operational audit. Database-backed API actions fail; Redis-backed behavior degrades.  
   **Fix:** Start/configure PostgreSQL and Redis, apply migrations, then verify their health endpoints.

5. **Retrieval has a single point of failure at Qdrant.**  
   **Problem:** Existing operational audit reports case chat fails when Qdrant is unavailable and keyword search has no fallback. This was not live-tested here.  
   **Fix:** Return a clear dependency error or use the existing keyword retriever when vector search is down.

## What is working well

- The frontend important-facts URL syntax noted in the October 25 audit is corrected in the current source.
- FastAPI exposes health routes for the app, database, Redis, Qdrant, Neo4j, and LLM provider.
- Backend source includes bearer-token authentication, case access checks, and upload validation (per the existing audits).

## Verdict

**Not operationally verified.** No local frontend, API, database, or cache service was listening during this check. Fix the cross-case documents API and auth refresh path, then bring up PostgreSQL/Redis and use the health endpoints to validate the whole request flow.

**Not checked:** Cloud connectivity and credentials, live endpoint health responses, frontend build, backend tests, migrations against a running database, and full code review of the large ML/RAG/agent subsystems.
