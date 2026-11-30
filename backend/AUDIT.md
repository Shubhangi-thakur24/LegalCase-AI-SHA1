# Backend audit

What this repo does: This backend serves LegalCase AI's FastAPI API, including authentication, case and document workflows, legal research, and AI retrieval. I assumed production traffic from many users through the included Nginx proxy, with two Uvicorn workers and Redis-backed rate limits.

## Must fix

1. **Clients can choose their rate-limit identity** (`backend/core/rate_limit.py:19-27`; `nginx/conf.d/legalcase-prod.conf:65-68`)
   - **What this is:** The limiter keys anonymous requests by the first address in `X-Forwarded-For`.
   - **Problem:** Nginx appends the real address, so a caller can send `X-Forwarded-For: chosen-value`; the backend uses that caller-controlled first value. Rotating it lets one client evade per-client limits, including on authentication routes.
   - **Fix:** Parse `trusted_proxies` from settings. If `request.client.host` is not trusted, ignore forwarding headers. If it is trusted, walk `X-Forwarded-For` from right to left, skipping trusted proxy addresses; use the first untrusted address.
   - **If we skip it:** Public callers can bypass the configured request limits by changing a header.

## Should fix

2. **Rate limits become per-worker during Redis outages** (`backend/core/rate_limit.py:31-40`; `backend/Dockerfile:34`)
   - **What this is:** SlowAPI uses Redis in production, but enables an in-memory fallback; the container starts two workers.
   - **Problem:** If Redis is unavailable, each worker counts requests separately. A client split across both workers can make roughly twice the configured requests, and adding workers increases the gap.
   - **Fix:** Disable SlowAPI's in-memory fallback in production so a Redis error fails the limited request, or accept the weaker limit explicitly and alert on fallback. A shared Redis counter is the only option here that keeps the configured limit global across workers.
   - **If we skip it:** Redis failure silently weakens abuse controls exactly while the shared limit store is unavailable.

Verdict: Fix the spoofable client identity first; then decide whether production should accept weaker per-worker limits during Redis outages.

Not checked: I read the backend entry point, deployment config, authentication token/reset paths, rate-limit setup, database startup helper, and backend README. I did not read all 513 backend files, inspect every endpoint or migration, or run tests.

## Orphan file candidates

- `backend/fix_chat.py` and `backend/fix_chat2.py` have no references by filename in the repository search. Both are one-off scripts that edit `services/case_chat.py` in place; `fix_chat.py` also appears malformed. They are not normal imports or entry points. Confirm nobody uses them manually, then remove them from the backend image or delete them.

This is a candidate list, not proof of no use: manually invoked scripts and dynamically loaded modules may have no static reference. I did not delete anything.
