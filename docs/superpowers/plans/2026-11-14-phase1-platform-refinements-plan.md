# Phase 1: Core Platform Refinements Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Phase 1 essential reliability and UI/UX refinements: fix password reset email & delivery preview, fix the Hindi language toggle, unblock legal research connectors by replacing custom bot user-agents with standard browser headers, build a procedural visual case timeline with genuine legal milestones, and implement 3-tier case workspace security.

**Architecture:**
1. `backend/api/auth.py` & `backend/core/email.py`: Auto-enable delivery preview in non-production when SMTP is unconfigured; log reset links prominently.
2. `frontend/src/components/layout/Topbar.tsx`: Fix corrupted `??????` Hindi label to `हिन्दी` and improve toggle responsiveness.
3. `backend/web_research/connectors/*.py`: Upgrade headers to modern standard browser headers and add DuckDuckGo open legal search fallback.
4. `frontend/src/utils/caseTimeline.ts` & `CaseTimelinePage.tsx`: Build a rich visual procedural timeline featuring Filing, Registration, Hearings, Interim Orders, and Disposition stages.
5. `backend/database/models/case.py` & `frontend/src/pages/app/NewCasePage.tsx`: Add and enforce 3-tier workspace security (`PRIVATE`, `RESTRICTED`, `PUBLIC`).

**Tech Stack:** FastAPI, Python 3.11, PostgreSQL, React 19, TypeScript 5.9, Tailwind CSS 4, `lucide-react`, GSAP.

---

### Task 1: Fix Password Reset Delivery & Fallback Preview

**Files:**
- Modify: `backend/api/auth.py`
- Modify: `backend/core/email.py`
- Test: Verify password reset request via Python test script and check response contains delivery preview link

- [x] **Step 1: Update `_is_delivery_preview_enabled()` in `backend/api/auth.py`**
Enable delivery preview whenever environment is not production and SMTP is unconfigured, or when explicitly requested.
- [x] **Step 2: Add high-visibility reset link logging in `backend/core/email.py`**
Log the exact generated password reset link to terminal logs when SMTP is absent so the link is never lost.
- [x] **Step 3: Verify with automated test**
Run a test requesting `/api/v1/auth/forgot-password` and assert `delivery.link` is returned and valid.
- [x] **Step 4: Commit**
`git commit -m "fix(auth): auto-enable delivery preview and log reset link when smtp is unconfigured"` (commit `36ec600`)

---

### Task 2: Fix Language Toggle Button (`हिन्दी`)

**Files:**
- Modify: `frontend/src/components/layout/Topbar.tsx`
- Test: Build check via `npm --prefix frontend run build`

- [x] **Step 1: Fix Hindi label in `Topbar.tsx`**
Replace `??????` with `हिन्दी` and ensure proper font and mobile responsiveness.
- [x] **Step 2: Verify build**
Run: `npm --prefix frontend run build` (Clean build: 2,172.71 kB)
- [x] **Step 3: Commit**
`git commit -m "fix(ui): correct devanagari hindi label in language toggle"` (commit `a8a1533`)

---

### Task 3: Unblock Open Legal Research Connectors

**Files:**
- Modify: `backend/web_research/connectors/indian_kanoon.py`
- Modify: `backend/web_research/connectors/india_code.py`
- Modify: `backend/web_research/connectors/supreme_court.py`
- Test: Test connectors with Python script

- [x] **Step 1: Replace bot user-agents with modern browser headers**
In `indian_kanoon.py`, `india_code.py`, and `supreme_court.py`, replace `LegalCase AI Research Bot` with standard Chrome/Edge browser headers.
- [x] **Step 2: Verify connector live search execution**
Run Python test to verify connectors query without 403 blocks.
- [x] **Step 3: Commit**
`git commit -m "fix(research): use standard browser headers on open legal connectors to prevent 403 blocks"` (commit `26859da`)

---

### Task 4: Procedural Visual Case Timeline Upgrade

**Files:**
- Modify: `frontend/src/utils/caseTimeline.ts`
- Modify: `frontend/src/pages/app/CaseTimelinePage.tsx`
- Test: Build check via `npm --prefix frontend run build`

- [x] **Step 1: Enhance `buildCaseTimeline` in `caseTimeline.ts`**
Extract real legal procedural dates: `filingDate`, `incidentDate`, `registrationDate`, `firstHearingDate`, `nextHearingDate`, `decisionDate`, order filings.
- [x] **Step 2: Upgrade `CaseTimelinePage.tsx` with visual stage markers**
Render a connected timeline track with stage icons (`Landmark`, `FileText`, `Calendar`, `Scale`) and status indicators.
- [x] **Step 3: Verify build**
Run: `npm --prefix frontend run build` (Clean build: 2,177.22 kB)
- [x] **Step 4: Commit**
`git commit -m "feat(timeline): build procedural visual case timeline with legal milestone stages"` (commit `e478feb`)

---

### Task 5: Three-Level Case Workspace Security

**Files:**
- Modify: `backend/database/models/case.py`
- Modify: `backend/schemas/case.py`
- Modify: `backend/api/cases.py`
- Modify: `backend/core/case_permission.py`
- Modify: `frontend/src/api/types.ts`
- Modify: `frontend/src/api/cases.ts`
- Modify: `frontend/src/components/legal/Badges.tsx`
- Modify: `frontend/src/components/cases/CaseManualCreationForm.tsx`
- Modify: `frontend/src/components/layout/CaseWorkspaceLayout.tsx`
- Test: Test DB column migration + frontend build check + permission unit verification

- [x] **Step 1: Add `security_level` to `Case` model and database**
Added `security_level: Mapped[str] = mapped_column(String(20), default="PRIVATE", server_default="PRIVATE")`. PostgreSQL column verified.
- [x] **Step 2: Expose `security_level` in case schemas and API**
Accept `security_level` in `CaseCreate`, `CaseUpdate`, and serialize in `CaseResponse`. Enforced RBAC and public read in `get_authorized_case`.
- [x] **Step 3: Build 3-tier security selector in `CaseManualCreationForm.tsx`**
Provided 3 interactive tier cards with real Lucide icons (`Lock`, `Users`, `Globe`):
  - `PRIVATE`: Solo Advocate / Chamber (Strictly confidential; only owner has access)
  - `RESTRICTED`: Chamber Team / Firm (Collaborators with assigned roles)
  - `PUBLIC`: Open Legal Docket (Publicly accessible docket matter across the workspace)
- [x] **Step 4: Verify build & commit**
Run: `npm --prefix frontend run build` (Clean build: 2,182.14 kB, 0 errors).
Permission suite: 5/5 tests passed.
`git commit -m "feat(security): enforce 3-tier case workspace security levels"` (commit `08eee61`)
