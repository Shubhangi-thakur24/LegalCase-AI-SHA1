# Dedicated Onboarding, Dashboard De-duplication, eCourts Fix & Web Search Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a dedicated 2-card onboarding questionnaire (`/onboarding`) with smart skip logic and Google details display, de-duplicate the dashboard UI with enhanced GSAP micro-interactions, fix the eCourts India API `.env` path resolution, and wire live web search into the AI chat and legal research workspaces.

**Architecture:** 
1. `backend/ecourts/config.py`: Update `_ProviderEnvReader` to search `(ROOT_DIR / ".env", ROOT_DIR / "backend" / ".env")`.
2. `backend/schemas/auth.py` & `backend/api/auth.py`: Allow updating `role` and `platform_goal` via `PATCH /api/v1/auth/me`.
3. `frontend/src/pages/app/OnboardingPage.tsx`: Dedicated 2-card onboarding screen with real `lucide-react` icons, account avatar display, smart skip, and GSAP transitions.
4. `frontend/src/pages/app/DashboardPage.tsx` & `Sidebar.tsx`: Prune duplicate search and redundant navigation, adding sleek in-memory case filtering and hover elevations.
5. `frontend/src/pages/app/CaseChatPage.tsx` & `api/client.ts`: Expose live web research toggles backed by `POST /api/v1/cases/{case_id}/web-research`.

**Tech Stack:** React 19, TypeScript 5.9, Tailwind CSS 4, GSAP (`gsap`), `lucide-react`, FastAPI, Python 3.11, PostgreSQL.

**Spec:** `docs/superpowers/specs/2026-11-14-onboarding-and-platform-refinements-design.md`

---

## Global Constraints
- **Real UI Icons Only:** Use *only* standard icons from `lucide-react` (`Scale`, `Briefcase`, `GraduationCap`, `UserCheck`, `FolderOpen`, `Search`, `Landmark`, `FileText`, `Globe`). Absolutely NO AI-generated icons, emojis, or placeholder SVGs.
- **Ponytail Rule (Minimal Code & Simplicity):** Minimal necessary code lines. Do not add heavy dependencies or premature models. Reuse `user.role` and `user.organisation` in the database.
- **Motion Standards:** GSAP choreographies must respect `prefers-reduced-motion`.
- **Sandbox Compliance:** Run builds and unit verifications sandboxed. Use `BypassSandbox: true` only for external web queries or port connections.

---

### Task 1: eCourts India API Configuration Path Fix & Live Verification

**Files:**
- Modify: `backend/ecourts/config.py`
- Test: Live capability retrieval via Python script

- [x] **Step 1: Update `_ProviderEnvReader` in `backend/ecourts/config.py`**
Allow loading from both `ROOT_DIR / ".env"` and `ROOT_DIR / "backend" / ".env"`.
- [x] **Step 2: Verify eCourts API key live response**
Run a Python one-liner to verify `ECourtsClient.capabilities()` returns HTTP 200 with capabilities from `webapi.ecourtsindia.com`.
- [x] **Step 3: Commit**
`git commit -m "fix(ecourts): resolve backend/.env path in provider configuration"`

---

### Task 2: Backend Profile Patch Endpoint Extension

**Files:**
- Modify: `backend/schemas/auth.py`
- Modify: `backend/api/auth.py`
- Test: Verify with Python test script calling `PATCH /api/v1/auth/me`

- [x] **Step 1: Extend `PatchProfileRequest` in `backend/schemas/auth.py`**
Add `role: Optional[str] = None` and `platform_goal: Optional[str] = None`.
- [x] **Step 2: Update `patch_profile` in `backend/api/auth.py`**
Persist `role` to `current_user.role` (normalized to upper case e.g. `ADVOCATE`, `RESEARCHER`) and `platform_goal` to `current_user.organisation` (or metadata).
- [x] **Step 3: Verify profile patch endpoint**
Run automated test to ensure `PATCH /api/v1/auth/me` updates the user's role and returns updated `UserResponse`.
- [x] **Step 4: Commit**
`git commit -m "feat(auth): support updating user role and platform goal in patch profile"`

---

### Task 3: Dedicated Onboarding Page (`/onboarding`) with 2 Cards & Smart Skip

**Files:**
- Create: `frontend/src/pages/app/OnboardingPage.tsx`
- Modify: `frontend/src/AppRoutes.tsx`
- Modify: `frontend/src/hooks/useAuth.tsx` or auth service
- Modify: `frontend/src/components/auth/forms/LoginForm.tsx` & `RegisterForm.tsx`
- Test: Build check via `npm --prefix frontend run build`

- [x] **Step 1: Build `OnboardingPage.tsx`**
Create clean 2-card questionnaire:
  - Header showing welcome with user's Google/Email name and avatar (if available).
  - Card 1: *What describes you?* (Advocate / Lawyer, Legal Researcher / Law Student, In-House Counsel, Individual / Litigant) using `lucide-react` icons.
  - Card 2: *What will you use LegalCase AI for?* (Case Management, Precedent Research, Courtroom Simulation, Document OCR & Analysis) using `lucide-react` icons.
  - Smart logic: checks `user.role` and `user.organisation`. Skips already-answered cards. If both answered, navigates to `/dashboard`.
- [x] **Step 2: Register `/onboarding` route in `AppRoutes.tsx`**
Add `/onboarding` as an authenticated route inside or alongside `AppShell`.
- [x] **Step 3: Direct post-auth navigation to `/onboarding`**
In `LoginForm.tsx`, `RegisterForm.tsx`, and Google auth callback: if role is default `"USER"` or unassigned, navigate to `/onboarding` instead of `/dashboard`.
- [x] **Step 4: Verify build**
Run: `npm --prefix frontend run build`
- [x] **Step 5: Commit**
`git commit -m "feat(onboarding): add dedicated 2-card onboarding questionnaire with smart skip"`

---

### Task 4: Dashboard UI De-duplication & GSAP Motion Refinement

**Files:**
- Modify: `frontend/src/pages/app/DashboardPage.tsx`
- Modify: `frontend/src/components/layout/Sidebar.tsx`
- Modify: `frontend/src/hooks/useDashboardMotion.ts`
- Modify: `frontend/src/components/dashboard/DashboardCaseCard.tsx`
- Test: Build check via `npm --prefix frontend run build`

- [x] **Step 1: De-duplicate Dashboard search**
Refactor the search bar in `DashboardPage.tsx` into a clean, dedicated in-memory filter bar ("Filter active matters by title, CNR, or court...") so Topbar owns global legal research.
- [x] **Step 2: Harmonize Sidebar links**
In `Sidebar.tsx`, consolidate "Legal Content Explorer" into "Legal Research".
- [x] **Step 3: Elevate GSAP micro-interactions**
In `useDashboardMotion.ts` and `DashboardCaseCard.tsx`, add smooth card hover lift, subtle border glow, and staggered entrance transitions.
- [x] **Step 4: Verify build**
Run: `npm --prefix frontend run build`
- [x] **Step 5: Commit**
`git commit -m "refactor(dashboard): prune duplicate search, harmonize sidebar, and enhance gsap motion"`

---

### Task 5: Live Web Search & AI Browser Exploration Integration

**Files:**
- Modify: `frontend/src/pages/app/CaseChatPage.tsx`
- Modify: `frontend/src/api/chat.ts`
- Test: Build check via `npm --prefix frontend run build`

- [x] **Step 1: Wire web search toggle in `CaseChatPage.tsx`**
Add a real `lucide-react` `Globe` button ("Search Web & Precedents") allowing the user to toggle live statutory and judgment search.
- [x] **Step 2: Route chat requests to web research when enabled**
When web search is toggled ON, invoke `/api/v1/cases/{case_id}/web-research` or pass `include_web_research: true`.
- [x] **Step 3: Verify build & tests**
Run: `npm --prefix frontend run build`
- [x] **Step 4: Commit**
`git commit -m "feat(chat): integrate live web search and precedent discovery in ai case chat"`
