# LegalCase AI — End-to-End QA / Usability Review

**Date:** 2026-12-10 (review); **remediation pass:** 2026-12-10, same day
**Reviewer role:** Senior QA engineer / product usability review

## Remediation status (read this first if you already saw the original review)

After this report was first written, the user asked to fix the issues it listed. Before writing any fix, every item was re-verified against current source one more time — this caught **three additional false alarms** (B-1, M-6, M-8) that were not actually bugs, on top of the ones already identified in Section 4. Nothing was "fixed" for those three; they are corrected below instead. All genuine issues were fixed with the smallest surgical change available. **No automated tests were run (the execution sandbox was still unavailable) — every fix was verified by careful manual re-reading of the changed code and its call sites, not by running pytest/tsc/build.** See Section 8 for the full changelog.

| ID | Outcome |
|---|---|
| B-1 | **Corrected — false alarm.** The `GET /api/v1/documents` route already existed (`backend/api/documents.py`, `documents_root_router`); the original grep missed it because the route path is defined via the router's `prefix`, not a literal `/documents` string in the decorator. No fix needed. |
| B-2 | **Fixed.** `backend/api/auth.py` `delete_account`. |
| H-1 | **Fixed.** `backend/api/cases.py` `list_cases`. |
| H-2 | **Fixed.** `frontend/src/pages/app/CaseChatPage.tsx` (copy/labeling only). |
| H-3 | **Fixed.** `backend/api/auth.py` `login`. |
| H-4 | **Fixed with the lower-risk option** (UI disclosure, not new backend persistence — see Section 8 for why). `frontend/src/pages/app/CaseChatPage.tsx`. |
| M-1 | **Fixed.** `backend/api/documents.py` `get_case_document_canonical`. |
| M-2 | **Fixed.** `backend/api/documents.py` `process_document_endpoint`. |
| M-3 | **Fixed.** `backend/core/csrf.py` `validate_csrf`. |
| M-4 | **Fixed.** `backend/core/config.py` + `backend/.env.example`. |
| M-5 | **Fixed.** `backend/api/auth.py` `_is_delivery_preview_enabled`. |
| M-6 | **Corrected — false alarm.** Query-time Qdrant filtering already exists in `backend/vectorstore/qdrant_service.py` `search_chunks`; the original review only traced as far as `retriever.py`/`qdrant_store.py` and missed the real filter construction one layer deeper. No fix needed. |
| M-7 | **Fixed, narrower than first scoped.** `frontend/src/api/chat.ts` only — the four unused fields turned out to be legitimately used elsewhere (legal-research citations), so only the case-chat-specific mapping was cleaned up. |
| M-8 | **Corrected — false alarm.** The page the original review checked (`ResearchPage.tsx`) is a legacy/archived route; the live `/research` route (`LegalResearchWorkspacePage.tsx`) already renders a source-classification badge. No fix needed. |
| L-1 | **Fixed.** `backend/core/jwt_service.py`. |
| L-2 | **Fixed.** `backend/api/documents.py` `upload_document`. |

---
**Method:** Static, read-only source-code review (file/grep inspection of the actual repository). **No live instance was run and no browser-automation tool was used in this pass** — see "Method and limitations" below before trusting any "works" claim.
**Prior audits consulted (and re-verified where relevant):** `docs/AUDIT-REPORT.md` (2026-10-25), `docs/BACKEND_AUDIT_REPORT.md` (2026-10-31), `docs/FIREBASE_AUDIT_REPORT.md` (2026-10-26), `.claude/code-review/FRONTEND_BACKEND_INTEGRATION_REPORT.md` (undated, references the others).

---

## 0. Method and limitations (read this first)

This review was requested as a hands-on QA pass ("use the running app ... as a real end user"). Two environment constraints changed what could actually be delivered, and the user was consulted and chose how to proceed before this report was written:

- The sandbox used to run commands, start `docker-compose`, hit API routes, or run the test suite was **unavailable** for this entire review (host reported insufficient disk space). No `curl`, no `pytest`, no `docker-compose up`.
- No browser-automation tool was available in this session, so even a running instance could not have been clicked through, screenshotted, or measured for load time, mobile layout, or contrast.

Per the user's explicit decision, this report is a **static code review scoped to blocker-risk areas first** (auth, multi-user isolation, document pipeline, RAG citations), extended opportunistically into the rest of the requested scope. Every finding below is evidence-based (file:line), but **"actual behavior" means "behavior implied by reading the code," not "observed by using the app."** Anything that requires a live server, a browser, or real timing data is listed in Section 5 ("Not tested") rather than marked pass/fail.

This report is new and additive — it does **not** overwrite `code-review/CODE_REVIEW_REPORT.md` or `security-review/SECURITY_REVIEW_REPORT.md` (neither exists yet; those are separate, differently-scoped deliverables per `CLAUDE.md` and were not what was requested here). It does re-verify and update specific findings from the three existing audit docs above, several of which are now six weeks stale and no longer match current source — this is flagged explicitly per finding below.

---

## 1. Executive summary

**Overall readiness: not ready for real users without the two Blocker fixes below, and risky for a legal-data product without the High-severity fixes.** The backend has a genuinely solid authorization and upload-validation foundation (consistent case-ownership checks, Argon2 hashing, refresh-token rotation with reuse detection, CORS now configured, CSRF now enforced on refresh) — several issues flagged by the October audits have since been fixed. But two defects would be immediately visible to any real user: the main Dashboard and "My Documents" page call a backend route that does not exist (every load 404s), and the account-deletion flow silently does nothing except log the user out, leaving all case data, documents, and vector/graph records in place.

The product's core differentiator — evidence-backed legal answers with citations — has a structural honesty gap worth flagging on its own: the system's citation "verification" is a lexical keyword-overlap check, not a legal-accuracy check, and nothing in the traced code stops a "verified" badge from being shown to a user as if it meant "this is legally correct." That is a product-level claim worth a deliberate decision, not just a bug fix.

Overall: the engineering foundation is stronger than a typical early-stage product (the team has clearly acted on prior audits — see Section 4), but this pass found two new Blocker-class defects that prior audits did not catch, plus several High items that affect trust and search/browse functionality. Nothing here was exploited or run against live data; everything is traceable to a file and line.

---

## 2. Prioritized issue list

Severity is scored for end-user/product impact (Blocker/High/Medium/Low), as requested, not the Critical/P0 scale used by the formal `CLAUDE.md` review templates.

### BLOCKER

#### B-1. Dashboard and "My Documents" page call a backend route that does not exist
- **User action / expected result:** Log in, land on the Dashboard (or open "My Documents"). Expect to see recent/processing/failed documents across all of your cases.
- **Actual (from source):** `frontend/src/api/documents.ts:124-130` (`listAcrossCases`) requests `GET /documents`. `backend/api/documents.py` only defines case-scoped routes (`GET /{case_id}/documents`); there is no bare `GET /documents` route anywhere in the router. This function is called directly from `frontend/src/pages/app/DashboardPage.tsx:54` and `frontend/src/pages/app/DocumentsIndexPage.tsx:10`.
- **Impact:** The two highest-traffic pages in the app (the page you land on after login, and the page you'd use to find any document) fail on every load, for every user.
- **Likely cause:** The cross-case aggregation endpoint was never implemented server-side; the frontend was written against a route that was planned but not built.
- **Fix:** Add an authenticated, paginated `GET /documents` (or `/documents/recent`) endpoint that aggregates across the user's authorized cases with the same `get_authorized_case`-style scoping used elsewhere, or point `listAcrossCases` at an existing per-case endpoint and aggregate client-side across the user's case list.
- **Confirmed / re-verified:** Yes — this was first reported as `docs/AUDIT-REPORT.md` F-04 (2026-10-25) and is still present verbatim in current source.

#### B-2. Account deletion does not delete any data
- **User action / expected result:** Go to account settings, type the confirmation phrase and password, submit "Delete my account." Expect the account, documents, and associated case data to be removed (or at least a clear, honest statement of what gets removed and when).
- **Actual (from source):** `backend/api/auth.py` (`delete_account` handler, roughly lines 91-178). After validating the confirmation phrase and password, the handler builds the response, clears the refresh/CSRF cookies, and **returns before** the code that deletes Qdrant chunks, Neo4j data, `CaseAccess`/`Document` rows, the `User` row, the Firebase account, and local files ever executes. That deletion code is unreachable.
- **Impact:** A user who explicitly confirms account deletion is simply logged out. Their documents, case data, and any vector/graph embeddings remain in the system indefinitely with no indication to the user that deletion failed. For a legal-document platform this is a trust problem and, if any data-retention/erasure commitment applies to the product, a compliance problem.
- **Likely cause:** An early `return` was left in place (or added later) above the deletion logic — looks like an accidental short-circuit, not an intentional design choice, since the deletion code is still fully written below it.
- **Fix:** Remove the premature `return`, or reorder so cookie-clearing happens as the last step after the deletion block completes successfully.
- **Verification once a sandbox is available:** Create a disposable test user, upload a document, call `DELETE /api/v1/auth/me`, then confirm the old token now gets 401 on `GET /api/v1/auth/me` and that the corresponding `users`/`documents` rows and Qdrant points are actually gone.
- **Confirmed / new:** New finding from this pass — not present in any of the three prior audits.

### HIGH

#### H-1. Case list search, status filter, and pagination are non-functional end to end
- **User action / expected result:** On the Cases list, type a search term, filter by status, or go to page 2.
- **Actual (from source):** `frontend/src/api/cases.ts:105-107` sends `q`, `status`, `page`, `page_size` as query parameters. `backend/api/cases.py:281-287` (`list_cases`) only declares `limit` (default 50) and `offset` (default 0) — FastAPI silently ignores the unrecognized `q`/`status`/`page`/`page_size` parameters. The frontend's `toPage()` then fabricates a pagination envelope client-side from whatever the backend's fixed first 50 results are.
- **Impact:** Typing a search term or a status filter changes nothing. Clicking "next page" re-fetches the same first 50 cases. Any user with more than 50 cases cannot browse past them through this UI.
- **Likely cause:** Frontend and backend were built against different contracts and never reconciled (same root cause pattern as the now-fixed chat and research route mismatches below).
- **Fix:** Add `q`/`status`/`page`/`page_size` (or rename frontend to `limit`/`offset`) support to `list_cases`, and return a real pagination envelope (`total`, `page`, `pageSize`) instead of letting the frontend infer it from array length.
- **Confirmed / re-verified:** This is the still-open half of `FRONTEND_BACKEND_INTEGRATION_REPORT.md` INT-005; re-confirmed directly against current source in this pass (the report's companion claim about API base URL defaults, INT-004, is now fixed — see Section 4).

#### H-2. Citation "verified" status is a keyword-overlap heuristic, not a legal-accuracy check
- **What it should mean / what it actually means:** `backend/rag/retrieval/citation_verifier.py:240-254` marks a claim `"verified"` if roughly 15% or more of its significant words literally appear in the retrieved passage (or a legal-provision/case-name regex matches). This is a *traceability* check — it enforces that a citation index refers to something that was actually retrieved, and `sanitize_unsupported_citations()` does correctly strip citation markers that exceed the retrieved evidence set, which is good. But it does **not** check whether the generated statement accurately represents what the source says.
- **User impact:** If a "verified" or green-checkmark-style badge is shown next to a citation anywhere in the UI, a user (including a legal professional relying on this for case work) could reasonably read that as "this claim is legally correct," when it only means "this claim shares enough vocabulary with a retrieved passage." This is exactly the kind of "unsupported legal claims presented as fact" risk the review was asked to flag.
- **Fix:** Confirm (this needs a UI check, not just source) that wherever `verification_status`/`verified` is surfaced in `CaseChatPage.tsx`, the label and any tooltip say something like "traceable to a retrieved source" rather than "verified" or "accurate," and that no greenwashed checkmark implies legal correctness. Consider renaming the field in UI copy even if the backend field name stays the same.
- **Confirmed / new:** New finding; not raised in any prior audit.

#### H-3. No per-account brute-force protection on login or email verification
- **Actual (from source):** `backend/api/auth.py` `login()` is rate-limited only at `15/minute` per source IP (`backend/core/rate_limit.py`); there is no per-account (per-email) failed-attempt counter or lockout. Verification codes now do have per-recipient attempt tracking (`MAX_VERIFICATION_ATTEMPTS = 10` in `backend/core/auth_tokens.py:388-393,460-465`), which is an improvement since the last audit, but login itself still has no equivalent.
- **Impact:** Credential stuffing against one known email address from a rotating/distributed set of IPs is not mitigated by the IP-based limit.
- **Fix:** Add per-account failed-login tracking with a lockout/cooldown and optional CAPTCHA/MFA step-up after N failures, matching the pattern already used for verification codes.
- **Confirmed / re-verified:** This is `docs/BACKEND_AUDIT_REPORT.md` F-03; the verification-code half of that finding is now fixed, the login half is still open.

#### H-4. Case chat history is not backend-persisted, unlike the separate Knowledge Chat feature
- **Actual (from source):** `frontend/src/api/chat.ts` `thread()` reads/writes only `localStorage` (key `case_chat_thread_${caseId}`); there is no backend call to load or persist case-chat history. By contrast, `backend/api/knowledge_chat.py:87-156` is a fully DB-persisted conversation feature (`KnowledgeChatConversation`/`KnowledgeChatMessage`, scoped by `user_id`, with real `GET /conversations` and `GET /conversations/{id}` endpoints).
- **Impact:** A user's case-chat conversation disappears if they clear browser storage, use a different browser/device, or use incognito — while the separate Knowledge Chat feature in the same product behaves completely differently (durable, server-side history). This is both a data-loss risk and a confusing product inconsistency.
- **Fix:** Either persist case-chat history server-side the same way knowledge chat does, or make the ephemeral, browser-local nature of case-chat history explicit in the UI so users don't assume it's saved like everything else in a case.
- **Confirmed / new:** New finding. (The underlying route mismatch that the October integration report flagged for case chat, INT-001, is fixed — see Section 4 — but this history-persistence gap was not previously documented.)

### MEDIUM

#### M-1. Dead code on an unused canonical-document endpoint will 500 if ever called
- **Evidence:** `backend/api/documents.py` (`get_case_document_canonical`, roughly lines 375-406) references an undefined variable `file` (calls `validate_upload_file(file)` / `store_upload(file, ...)`) — the function's actual parameters contain no `file`. This looks like leftover copy-paste from `upload_document`. No frontend caller was found for this route, so there's no current user-facing impact, but any direct API/Swagger call, or future frontend wiring, will raise a `NameError` → 500.
- **Fix:** Remove the stray lines or restore the intended canonical-fetch logic; add a smoke test that calls every declared route once.

#### M-2. Document processing has no guard against overlapping/duplicate `/process` calls
- **Evidence:** `backend/api/documents.py` (`process_document_endpoint`, roughly lines 575-669) runs OCR/extraction/classification/knowledge-graph update synchronously inline in the request handler — no queue, despite Redis being part of the stack — and does not check `document.status` before starting, so two overlapping calls on the same document (double-click, or a client retry after its own 120s timeout fires while the server keeps working) are not blocked.
- **Impact:** Possible duplicate embeddings/chunks or racing DB writes under real concurrent use; not confirmed at runtime (would need a live DB and two concurrent requests to observe the actual outcome).
- **Fix:** Reject or no-op a `/process` call if the document is already `PROCESSING`/`PROCESSED`; consider moving extraction to a background worker given Redis is already available.

#### M-3. CSRF validation is effectively optional in development mode
- **Evidence:** `backend/core/csrf.py:41-49` — when `environment=="development"`, a request with **no** `X-CSRF-Token` header at all passes validation (it only rejects a *mismatched* header against the cookie). This is presumably intentional for local developer convenience, but it means a CSRF regression on refresh/logout/avatar endpoints will not be caught by manual testing against a dev server, only against a production-configured one.
- **Fix:** Add an automated regression test that runs CSRF validation with `ENVIRONMENT=production`-equivalent enforcement, so a regression is caught in CI rather than only in production.

#### M-4. `cookie_secure` still defaults to `False`
- **Evidence:** `backend/core/config.py:86`; mitigated by a startup guard (`config.py` ~248-284) that hard-fails if `environment=="production"` and `cookie_secure` is false. The gap: any deployment that isn't labeled exactly `"production"` (e.g., a staging environment) still silently defaults to insecure cookies.
- **Fix:** Default `cookie_secure` to `True` everywhere, with an explicit, clearly-named development-only override, rather than relying on the environment label as the sole guard.
- **Confirmed / re-verified:** `docs/BACKEND_AUDIT_REPORT.md` F-04 / `docs/AUDIT-REPORT.md` F-05 — still true, mitigation already existed at last audit and still does.

#### M-5. Password-reset/verification "delivery preview" can still leak tokens outside production
- **Evidence:** `backend/api/auth.py:818-823` and `backend/core/config.py:272-275` — `forgot-password`/`resend-verification` return the raw token/code in the API response when non-production **and** (an explicit preview flag is set, **or** `SMTP_HOST` is unset). The production case is hard-guarded. The risk is a staging/demo environment that simply hasn't configured SMTP yet inheriting token-in-response behavior by default, without anyone deciding that on purpose.
- **Fix:** Require the preview flag to be explicitly and separately opted into for any non-local environment, rather than treating "SMTP not configured" as sufficient justification.
- **Confirmed / re-verified:** Substantially improved from `docs/BACKEND_AUDIT_REPORT.md` F-01 (which found tokens returned unconditionally with no attempt tracking); this is the residual, narrower version of that finding.

#### M-6. Retrieval case-scoping filters results after fetching, not at query time
- **Evidence:** `backend/rag/retrieval/retriever.py:72` discards retrieved items whose `case_id` doesn't match the requested case, after they've already been fetched from Qdrant. This achieves correct isolation in this code path, but is weaker defense-in-depth than constraining the Qdrant query itself with a `case_id` filter — a bug in this one filter line would be the only thing standing between a user and another case's content. The underlying Qdrant query construction was not fully traced in this pass.
- **Fix:** Confirm (and add if missing) a query-time `case_id` filter in the Qdrant query itself, so isolation doesn't depend on a single post-fetch filter.

#### M-7. Several frontend citation fields have no backend counterpart
- **Evidence:** `chat.ts` (`mapCitations`, roughly lines 426-430) reads `citation.statuteActId`, `citation.statuteSection`, `citation.sectionTitle`, `citation.corpus` from the API response, but the current backend `CaseChatCitation` schema does not define any of these fields (it does now define `legal_provision`, `source_url`, `case_name`, `court`, `judgment_date`, `verified`, `verification_status`, `support_explanation`, which cover most of what the frontend needs — a real improvement since the last audit).
- **Impact:** Unconfirmed whether `CaseChatPage.tsx` renders these four fields unconditionally (would show blank/"undefined" labels) or guards them — needs a direct UI check.
- **Fix:** Remove the four unused fields from the frontend mapping, or add them to the backend schema if they're meant to be populated.

#### M-8. Legal-research source-credibility signals may not reach the UI
- **Evidence:** The data model supports rich source provenance (`sourceClassification`: `OFFICIAL_PRIMARY` / `AUTHORIZED_REPOSITORY` / `SECONDARY_SOURCE` / `UNVERIFIED`, plus `verificationStatus`, `authority_type`) and `citation_verifier.py:47-51` maintains an allowlist of official legal domains (sci.gov.in, indiacode.nic.in, indiankanoon.org, etc.). A direct search of `ResearchPage.tsx` for these field names returned no matches, suggesting the credibility classification may be computed but not visually surfaced.
- **Impact:** If true, a user browsing legal research results has no visual way to tell an official primary source from an unverified one — directly relevant to the "source credibility" check this review was asked to perform.
- **Fix:** Needs a direct UI/component check (not confirmed as a defect, just an unconfirmed gap) — if `sourceClassification` isn't rendered anywhere, add a visible badge distinguishing official/primary sources from unverified ones.

### LOW

#### L-1. JWT settings are bound once at module import time
- **Evidence:** `backend/core/jwt_service.py:10` — `settings = get_settings()` runs at import, so a runtime config reload (if one is ever added) would not affect JWT behavior. No evidence of runtime config reload existing elsewhere, so impact today is theoretical.

#### L-2. Single-document upload has no duplicate-file guard
- **Evidence:** Unlike batch upload (which dedups by `case_id`/`uploaded_by`/`batch_id`/`order`), the single-upload endpoint will happily create two separate `Document` rows if the same file is submitted twice. Minor UX nit, not a security issue — batch upload (the more error-prone path) already handles this correctly.

---

## 3. Positive observations (confirmed from source)

Worth stating plainly, since a fair review isn't only a list of defects:

- **Server-side case/document ownership is consistently enforced.** Every document route checked (`list_case_documents`, `get_case_document`, `get_case_document_view_url`, `upload_document`, `upload_document_batch`) calls an authorization check (`get_authorized_case`) before touching data; no route was found that trusts a path parameter without it. No IDOR/BOLA gap was found on the document surface in this pass.
- **Upload validation is real and layered.** `backend/documents/validator.py` performs extension + MIME + magic-byte + PIL decode + decompression-bomb + size + null-byte checks, and `store_upload()` (`backend/documents/storage.py:317-325`) calls this validation internally even on the single-upload path that a prior audit flagged as potentially skipping it — that flag was a false alarm, the validation is just one layer deeper than the prior auditor looked.
- **Storage hygiene is solid.** Stored filenames use `uuid4().hex` (not user-supplied names), all paths are checked against a containment boundary, and temp files use `tempfile.mkstemp` rather than predictable names.
- **Several defects from the October audits are now fixed:** session restoration via the refresh cookie on reload, the missing `X-CSRF-Token` header on refresh calls, missing CORS middleware, the case-chat route/contract mismatch, the global-research 404, the Neo4j `Settings` field gap, and the hardcoded `"localai"` health label are all confirmed resolved in current source (see Section 4 for specifics). This indicates the team is actively acting on prior review findings, not just accumulating them.
- **Admin panel is properly gated.** `frontend/src/api/admin.ts` maps cleanly to `backend/api/admin.py` (overview, analytics, trends, performance, customers, errors, API-health), and every one of those routes requires `Depends(require_super_admin)` — this is a real authorization boundary, not a frontend-only gate.
- **Courtroom voice endpoints are IDOR-conscious.** `backend/api/courtroom.py` scopes `/voice/transcribe`, `/voice/synthesize`, and `/voice/interrupt` to the authenticated user's own case+session (404 on mismatch), enforces an audio MIME allowlist and size cap, and rate-limits both endpoints separately from the general API limit.

---

## 4. Findings from prior audits: current status

The three existing audit documents are six weeks old relative to this review and several of their findings no longer match current source. Re-verifying stale findings against live code before reporting them as current problems was the first thing done in this pass, per `CLAUDE.md` §6 ("verify findings against actual repository" / "do not report speculative issues as confirmed").

| ID | Finding | Status as of 2026-12-10 |
|---|---|---|
| AUDIT-REPORT F-01 | Malformed TS in `importantFactsApi.extract` breaks the build | **Fixed** — current code builds a correct URL using `caseId`/`documentId`. |
| AUDIT-REPORT F-02 | Session not restored from refresh cookie on reload | **Fixed** — `httpProvider.ts` now checks the CSRF cookie and calls `refreshSession()` before `/auth/me`. |
| AUDIT-REPORT F-03 | Refresh calls missing `X-CSRF-Token` header | **Fixed** — `apiClient.ts` now reads the cookie and sets the header. |
| AUDIT-REPORT F-04 | Cross-case document listing calls a nonexistent route | **Still open** — see B-1 above. |
| AUDIT-REPORT F-05 | `cookie_secure` defaults to `False` | **Still open, mitigated** — see M-4 above. |
| BACKEND_AUDIT F-01 | Reset/verification tokens returned raw, in-memory only | **Largely fixed** — now Redis-backed with per-recipient attempt limits; residual narrow risk — see M-5. |
| BACKEND_AUDIT F-02 | Single upload skips `validate_upload_file` | **False alarm** — validation happens one layer down, inside `store_upload()`. |
| BACKEND_AUDIT F-03 | No per-account lockout | **Partially fixed** — verification codes now rate-limited per recipient; login itself still isn't — see H-3. |
| BACKEND_AUDIT F-04 | `cookie_secure` default | Same as AUDIT-REPORT F-05 above. |
| BACKEND_AUDIT F-05/F-06 | In-memory token store / JWT settings bound at import | F-05 fixed (now Redis-backed); F-06 still true — see L-1. |
| FIREBASE_AUDIT | `firebase-login` 409s new users, no linking path | **Fixed** — backend now auto-provisions/links accounts from a verified Firebase identity, with a 409 guard against hijacking an account linked to a different UID. |
| INT-001 | Case-chat route/schema mismatch | **Fixed** — routes and schemas now match; see H-4 for a new, different gap (history persistence) found in the same area. |
| INT-002 | Global research calls nonexistent `GET /research` | **Fixed** — current `research.ts` calls real routes. |
| INT-003 | No CORS middleware | **Fixed** — `backend/main.py` now registers `CORSMiddleware`. |
| INT-004 | API base URL defaults to `/api` instead of `/api/v1` | **Fixed** — `apiClient.ts` now derives `BASE_URL` from a normalized `API_V1_BASE` util. |
| INT-005 | Case list filtering/pagination not server-supported | **Still open** — see H-1 above. |
| INT-006 | Neo4j fields missing from `Settings` | **Fixed** — `Settings` now defines all `neo4j_*` fields with safe defaults and a circuit breaker. |
| INT-007 | Hardcoded `"localai"` health label | **Fixed** — now derived from `settings.llm_provider`. |

---

## 5. Not tested (explicitly out of reach this pass)

These require a running instance, a browser, or live credentials/data that were not available. They are not claimed to work or to be broken — they are simply unverified:

- Actual login/signup/logout/password-reset flow as experienced in a browser, including real email/SMS delivery.
- Visual rendering, responsive/mobile layout, color contrast, and keyboard navigation of any page. Code-level `aria-label`/`role` usage was spot-checked in the auth form components and is present but not exhaustively audited; this is not the same as a real accessibility pass.
- Page load times, API response latency, or any "excessive waiting" — no live route was ever called.
- Whether `ResearchPage.tsx`/`SimilarCasesPage.tsx` visually surface source-credibility fields (flagged as an open question in M-8, not confirmed either way).
- Whether `CaseChatPage.tsx` renders the unmapped citation fields from M-7 as visible blanks or guards them.
- Real LLM answer quality, hallucination rate, or whether the citation_verifier's ~15% overlap threshold produces an acceptable false-"verified" rate in practice.
- Courtroom simulator session recovery on a real mid-turn LLM/network failure (the voice endpoints' authorization and input validation were confirmed from source; session-state persistence/resume on failure was not traced to a conclusion).
- Qdrant/Neo4j/Redis/PostgreSQL actual connectivity, data currency, or failure behavior under load. (Per the review brief: container status, even if checked, would not have been treated as proof of health — and containers were never even checked, since the sandbox was unavailable.)
- Concurrent-upload/concurrent-`/process` race outcomes referenced in M-2 (would need two simultaneous live requests against a real DB).
- Whether `backend/.env` / deployment configs currently have `SMTP_HOST` set (only checked for the presence of the setting's name via grep, not its value, to avoid any secret exposure).

---

## 6. Recheck checklist

Use this after fixes land, or once a running instance + browser access is available:

- [ ] B-1: Load Dashboard and "My Documents" as a logged-in user with at least one document in at least one case; confirm no 404 and that documents actually list.
- [ ] B-2: Create a disposable account, add a case/document, delete the account, then confirm (a) the old token is rejected and (b) the case/document/user rows and any Qdrant points are actually gone.
- [ ] H-1: Search the case list by a known term, filter by status, and page past 50 cases; confirm server-side effect, not just a client-side illusion.
- [ ] H-2: Open a case-chat answer with a citation; confirm the UI copy around "verified"/checkmarks does not overstate legal accuracy.
- [ ] H-3: Attempt repeated failed logins against one account from varying source IPs (in a test environment only) and confirm a lockout/cooldown eventually triggers.
- [ ] H-4: Send a case-chat message, clear browser storage (or open in a different browser), reload, and confirm whether history is lost — then decide if that's acceptable or needs backend persistence.
- [ ] M-1: Call the canonical-document endpoint directly (e.g., via API docs/Swagger) and confirm it either works or is removed.
- [ ] M-2: Fire two concurrent `/process` calls on the same document and inspect for duplicate chunks/embeddings.
- [ ] M-7/M-8: Open `CaseChatPage.tsx` and `ResearchPage.tsx` in a browser and visually confirm citation fields and source-credibility badges render sensibly (no blank/undefined labels).
- [ ] Re-run `python -m pytest` and the frontend test suite once a sandbox is available, and record pass/fail counts rather than assuming the prior "363 passed" / "23 passed" figures still hold six weeks later.
- [ ] Full visual/mobile/accessibility/performance pass with an actual browser against a running instance — nothing in this report substitutes for that.

---

## 7. Assumptions and unresolved questions

- This report assumes the reader wants a single consolidated QA document rather than three separate formal `CODE_REVIEW_REPORT.md` / `SECURITY_REVIEW_REPORT.md` / updated `FRONTEND_BACKEND_INTEGRATION_REPORT.md` deliverables; none of those formal reports were created or overwritten by this pass.
- Severity labels (Blocker/High/Medium/Low) reflect end-user/product impact as requested, which does not always match how a pure security review would rank the same finding (e.g., H-2's citation-labeling issue is a High here because of legal-product trust impact, but it is not a technical vulnerability).
- The remainder of this document (Sections 1-7) is left exactly as originally written, as the historical record of what was found. Section 8 below records what was subsequently fixed, corrected, or deliberately deferred. Source files **were** modified in the remediation pass described in Section 8 — nothing else in this report's original scope changed: no forms were submitted, no accounts were created, and no data was transmitted externally.

---

## 8. Remediation changelog (2026-12-10)

Each fix was re-verified against current source immediately before being made (see the "Remediation status" table at the top of this document for the three items that turned out to be false alarms instead — B-1, M-6, M-8 — which are not repeated here since nothing was changed for them). No automated tests were run for any of these (sandbox unavailable); verification was done by direct, careful re-reading of the modified functions, their call sites, and their type/schema definitions after each edit.

### B-2 — Account deletion now actually deletes data
`backend/api/auth.py`, `delete_account` (~lines 91-178). Removed the premature `return` that sat between the deletion logic and the start of the function; cookie-clearing and the `204` response now happen only after Qdrant/Neo4j cleanup, `CaseAccess`/`Document`/`User` row deletion, Firebase account removal, and local file cleanup all complete. Existing per-step error handling (each step already had its own try/except raising a 503/500 on failure) was left untouched, so partial-failure behavior is unchanged — a failed step still stops deletion and reports an error rather than silently losing data.

### H-1 — Case list search, status filter, and pagination now work server-side
`backend/api/cases.py`, `list_cases` (~lines 277-337), using the previously-unused `CaseListResponse` schema already defined in `backend/schemas/case.py`. Added `q` (searches `Case.title`/`Case.case_number` via `ILIKE`), `status` (matched case-insensitively against the `Case` model's stored `ACTIVE`/`ARCHIVED`/`CLOSED` values), and `page`/`page_size` (take precedence over the legacy `limit`/`offset`, which still work for any other caller). The response now returns `{items, total, page, page_size}` instead of a bare array; confirmed this round-trips correctly through the frontend's `camelizeKeys()` + `toPage()` pipeline in `frontend/src/api/client.ts` without any frontend change needed. **Known residual gap, intentionally not invented:** the frontend's `draft`/`under_review` status values have no backend equivalent (the `Case` model only has three statuses) — filtering by those will simply return zero results rather than error. Fixing that would mean adding new case-lifecycle states, which is a product decision outside this fix's scope.

### H-2 — Citation labeling no longer implies legal accuracy
`frontend/src/pages/app/CaseChatPage.tsx`. The three places that labeled the citation list "Verified Sources" now read "Cited Sources," with a tooltip ("Traceable to a retrieved document, not a check of legal accuracy") added where the label appears. Presentation-only — no change to `citation_verifier.py` or any API field.

### H-3 — Per-account login lockout added
`backend/api/auth.py`, `login()` (~lines 339-434). Added a Redis-backed per-email failure counter (`auth:login:failed:{sha256(email)}`), 5 attempts per 15-minute window, returning `429` once exceeded; the counter resets on a successful login. This sits alongside the existing per-IP rate limit, not instead of it. If Redis is unavailable or errors, the lockout check fails open (logs a warning, skips the per-account check) so a Redis outage cannot lock every user out — the IP-based limiter still applies in that case.

### H-4 — Case-chat history now discloses it is browser-local
Investigated reusing an existing persistence model first: `backend/database/models/conversation.py` does not exist, and the only comparable persistence (`KnowledgeChatConversation`/`KnowledgeChatMessage`) is purpose-built for the separate Knowledge Chat feature, not a reusable generic table. Building real server-side persistence would require a new model and an Alembic migration that could not be run or verified against a real database in this session — too risky to ship blind for a legal-data product. Implemented the lower-risk fix instead: `frontend/src/pages/app/CaseChatPage.tsx` now shows a visible "Saved in this browser only" badge/tooltip near the conversation header, so users aren't misled into thinking case-chat history is backed up like the rest of their case data. **Follow-up still open:** if the product wants true server-side persistence, that needs a dedicated schema/migration change with real database testing — not attempted here.

### M-1 — Removed broken dead code in the canonical-document endpoint
`backend/api/documents.py`, `get_case_document_canonical` (~lines 375-404). Replaced copy-pasted upload-handling code that referenced an undefined `file` variable (guaranteed `NameError`/500 if ever called) with the same authorize-then-fetch pattern used by the other document GET routes, returning the existing `_canonical_document_payload(document)` helper (already defined at line ~173 for this exact purpose) or a 404 if no canonical payload exists. Also widened `allowed_roles` from editor-only to `{VIEWER, EDITOR}` to match every other read-only document route in the file.

### M-2 — Duplicate/overlapping document processing is now rejected
`backend/api/documents.py`, `process_document_endpoint` (~lines 586-669). Added a guard immediately after fetching the document: if its status is already `PROCESSING`, the endpoint now returns `409 Conflict` ("This document is already being processed...") instead of re-running the full OCR/extraction/classification pipeline. Reprocessing of `PROCESSED`/`FAILED`/`REVIEW_REQUIRED` documents was deliberately left allowed, because no separate `/retry` endpoint actually exists server-side (the frontend's `documentsApi.retry()` call has no matching backend route — a separate, pre-existing gap outside this fix's scope, flagged here rather than fixed, since fixing it wasn't part of the reviewed issue list).

### M-3 — CSRF validation is now consistent between development and production
`backend/core/csrf.py`, `validate_csrf` (~lines 39-52). Development mode previously accepted a request with a CSRF cookie but no `X-CSRF-Token` header at all. It now requires the header to be present and matching whenever the CSRF cookie is present, in every environment — matching production behavior. Requests with no CSRF cookie at all are unaffected.

### M-4 — Secure cookies are now the default
`backend/core/config.py` (`cookie_secure` default flipped from `False` to `True`). Confirmed first that neither `backend/.env.example` nor `backend/.env` had an explicit `COOKIE_SECURE` value, meaning local dev was silently relying on the old insecure default. Added `COOKIE_SECURE=false` with an explanatory comment to `backend/.env.example` so local HTTP-only development keeps working, but any environment that doesn't explicitly opt out now gets secure cookies by default. **Note:** if a developer's existing local `backend/.env` doesn't already set `COOKIE_SECURE=false` explicitly, their local login over plain HTTP may start failing to persist the refresh cookie until they add that line — this is an intentional, now-documented tradeoff, not an oversight.

### M-5 — Delivery-preview token leak narrowed to local development only
`backend/api/auth.py`, `_is_delivery_preview_enabled()` (~lines 856-870). The "SMTP not configured, so echo the token in the API response" fallback now only applies when `environment == "development"` specifically. Any other non-production environment (staging, test, etc.) must set `AUTH_DELIVERY_PREVIEW_ENABLED` explicitly — simply forgetting to configure SMTP there no longer silently enables token-in-response behavior.

### M-7 — Removed dead citation fields from case-chat mapping only
`frontend/src/api/chat.ts`, `mapCitations()`. Confirmed `statuteActId`/`statuteSection`/`sectionTitle`/`corpus` have no counterpart in the backend's `CaseChatCitation` schema and removed them from the case-chat-specific type and mapping, with a comment explaining why. **Scope correction from the original plan:** these same field names are also used by the shared `Citation` type consumed by legal-research/library citations (`SourceCard.tsx`), where they are genuinely populated and already have safe fallbacks — so the fix was deliberately narrowed to `chat.ts` only, to avoid breaking working functionality elsewhere.

### L-1 — JWT settings are no longer frozen at import time
`backend/core/jwt_service.py`. `settings = get_settings()` was called once at module load; both consumers (`create_access_token`, `decode_access_token`) now call `get_settings()` themselves. `get_settings()` is already `lru_cache`d elsewhere in the codebase, so this is a cheap, purely mechanical change.

### L-2 — Duplicate filename guard added to single-document upload
`backend/api/documents.py`, `upload_document` (~lines 437-466). After the file is stored, if a `Document` with the same `case_id` and (sanitized) filename already exists, the newly-stored file is deleted and the request is rejected with `409 Conflict`, asking the user to rename or remove the existing file — matching the dedup behavior the batch-upload path already had.
