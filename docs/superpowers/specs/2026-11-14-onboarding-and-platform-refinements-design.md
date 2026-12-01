# Design Specification: Dedicated Onboarding, Dashboard De-duplication, eCourts Fix & Web Search

**Date:** 2026-11-14  
**Status:** Proposed (Approved Option 2)  
**Author:** Antigravity Team  

---

## 1. Intent & Purpose

Provide a streamlined, friction-free experience for legal professionals and litigants joining LegalCase AI:
- Guide new and returning users through a tailored, dedicated 2-card onboarding questionnaire (`/onboarding`) after authentication (Email or Google OAuth).
- Remove visual duplication in the dashboard navigation and topbar search to create an executive, uncluttered workspace.
- Restore live eCourts India API connectivity using the verified, active partner key without requiring replacement.
- Enable live web search and precedent exploration within the AI Chat and Research interfaces.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- **Smart Onboarding Flow (`/onboarding`)**:
  - Automatically fetch Google / Email account details (name, email, avatar).
  - Present two interactive cards:
    - **Card 1: *What describes you?*** (Advocate / Lawyer, Legal Researcher / Law Student, In-House Counsel, Individual / Litigant).
    - **Card 2: *What will you use LegalCase AI for?*** (Case Management, Precedent & Judgment Research, Courtroom Simulation, Document OCR & Analysis).
  - **Smart Skip**: Only ask questions the user has not yet answered. If both are already present, redirect directly to `/dashboard`.
- **Dashboard De-duplication**:
  - Eliminate duplicate search inputs (Topbar global search vs Dashboard filter omnibar).
  - Harmonize Sidebar items (consolidate "Legal Research" and "Legal Content Explorer").
  - Elevate dashboard cards with refined GSAP micro-interactions (staggered entrance, hover elevation, subtle state transitions).
- **eCourts API Configuration Fix**:
  - Update `backend/ecourts/config.py` to correctly resolve `backend/.env` in addition to repo root `.env`.
  - Confirm live status via `GET /api/v1/ecourts/status`.
- **Live Web Research Integration**:
  - Connect the existing `backend/web_research` orchestrator and legal connectors (Indian Kanoon, India Code, Supreme Court, DuckDuckGo) to the frontend research and case chat views.

### Non-Goals
- Replacing the existing database schema with complex migration frameworks when existing User fields (`role`, `organisation`) cleanly accommodate the user attributes.
- Replacing the eCourts API key (current key is tested and 100% active).

### Anti-Goals
- Adding heavy third-party UI libraries or AI-generated icon sets; strictly adhere to real `lucide-react` icons and Ponytail minimal code principles.
- Trapping returning users in redundant onboarding questions.

---

## 3. Approaches Considered

| Approach | Description | Trade-offs & Selection |
|---|---|---|
| **Option 1: In-Dashboard Modal** | Display a popup modal over `/dashboard` on first login. | Less focused; can conflict with dashboard loading states and alerts. |
| **Option 2: Dedicated `/onboarding` Page (Selected by User)** | Route users to a standalone, distraction-free page with sequential or 2-card selection before reaching the dashboard. | **Selected**: Cleanest UX, executive aesthetic, allows deep focus on role and use-case selection before loading dashboard resources. |

---

## 4. Technical Architecture & Implementation

### A. Dedicated Onboarding Flow
1. **Frontend Route**: `/onboarding` in [AppRoutes.tsx](file:///c:/Users/HP/OneDrive/Desktop/LegalCase/frontend/src/AppRoutes.tsx).
2. **OnboardingPage Component**:
   - Card 1: Role Selection (`ADVOCATE`, `RESEARCHER`, `COUNSEL`, `INDIVIDUAL`).
   - Card 2: Platform Goal (`CASE_MANAGEMENT`, `PRECEDENT_RESEARCH`, `COURTROOM_SIM`, `DOCUMENT_ANALYSIS`).
   - Condition: Reads current `user.role` and `user.organisation` (used for goal) from `useAuth()`.
   - If both are set, immediately routes to `/dashboard`.
   - Once submitted, triggers `PATCH /api/v1/auth/me` and updates local auth state.
3. **Auth Redirect Hook**:
   - In `LoginForm.tsx`, `RegisterForm.tsx`, and `Navbar.tsx` / `Hero.tsx` ("Explore Platform"): after successful sign-in, check if profile is complete. If incomplete, route to `/onboarding`; otherwise, route to `/dashboard`.

### B. Backend Profile Patch
1. Update `backend/schemas/auth.py`:
   - Extend `PatchProfileRequest` to accept `role: Optional[str]` and `platform_goal: Optional[str]`.
2. Update `backend/api/auth.py`:
   - In `patch_profile`, persist `role` and `platform_goal` (stored safely in `user.role` and `user.organisation` or metadata).

### C. Dashboard De-duplication & GSAP Motion
1. **Topbar vs Dashboard Omnibar**:
   - Keep the Topbar search for global research.
   - Refactor `DashboardPage.tsx` search into a compact, dedicated "Filter active matters" input that purely filters the loaded cases list in-memory without navigating away.
2. **Sidebar Harmonization**:
   - Consolidate "Legal Research" and "Legal Content Explorer" in [Sidebar.tsx](file:///c:/Users/HP/OneDrive/Desktop/LegalCase/frontend/src/components/layout/Sidebar.tsx).
3. **Motion**:
   - Upgrade [useDashboardMotion.ts](file:///c:/Users/HP/OneDrive/Desktop/LegalCase/frontend/src/hooks/useDashboardMotion.ts) with fluid GSAP card hover lift, micro-glow borders, and staggered entrances.

### D. eCourts API Key Fix
1. In [backend/ecourts/config.py](file:///c:/Users/HP/OneDrive/Desktop/LegalCase/backend/ecourts/config.py):
   - Set `env_file=(ROOT_DIR / ".env", ROOT_DIR / "backend" / ".env")` so the client reads `ECOURTSINDIA_API_KEY` seamlessly.

### E. Web Search & AI Browser Integration
1. Connect `POST /api/v1/cases/{case_id}/web-research` to the case chat and legal research interfaces.
2. Provide a toggle in `CaseChatPage.tsx` ("Include Web & Precedent Search") to invoke live web synthesis.

---

## 5. Verification Plan

1. **Frontend Tests & Build**: Run `npm --prefix frontend run build` to ensure 0 TypeScript or bundle errors.
2. **Onboarding Verification**:
   - Test login with Google / email -> Redirects to `/onboarding`.
   - Select Card 1 and Card 2 -> Submits `PATCH /api/v1/auth/me` -> Redirects to `/dashboard`.
   - Re-login -> Detects completed profile -> Routes directly to `/dashboard`.
3. **eCourts Verification**:
   - Run python check for `ECourtsClient.capabilities()` -> Returns HTTP 200 with provider schema.
4. **Dashboard Check**:
   - Verify no duplicate search or navigation components; inspect GSAP micro-animations on case cards.
