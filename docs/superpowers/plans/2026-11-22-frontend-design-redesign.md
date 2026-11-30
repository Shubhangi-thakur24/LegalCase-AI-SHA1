# LegalCase AI — Frontend Design Harmonization & Redesign Plan

**Date:** November 22, 2026  
**Auditor/Architect:** Principal Product Designer & Senior UI/UX Engineer  
**Goal:** Transform LegalCase AI frontend into an authoritative, cohesive, enterprise-grade legal technology platform that eliminates AI startup tropes, unifies design tokens, and elevates user workflows while preserving 100% of existing functionality, APIs, and business logic.

---

## Task 1: Design Tokens & CSS Architecture Harmonization
- **Files**: `frontend/src/index.css`, `frontend/src/components/ui/Button.tsx`
- **Actions**:
  1. Consolidate `@theme` in `index.css`: preserve warm editorial legal tokens (`--color-ivory`, `--color-paper`, `--color-courtroom`, `--color-walnut`, `--color-brass`, `--color-ink`, `--color-muted`, `--color-line`).
  2. Deprecate and purge all conflicting `kd-*` classes (lines 325–465) and bright blue `#2563EB` SaaS styles.
  3. Refactor `.btn`, `.btn-primary`, `.btn-secondary`, `.btn-ghost`: replace aggressive `uppercase tracking-[0.04em]` with clean sentence/title case, remove `translateY(-1px)` float animations and heavy drop shadows.
  4. Standardize focus visibility with `--color-brass` and accessible contrast.
- **Verification**: `npm --prefix frontend run build`

---

## Task 2: Authentication Screens Redesign
- **Files**:
  - `frontend/src/pages/LoginPage.tsx`
  - `frontend/src/pages/RegisterPage.tsx`
  - `frontend/src/components/auth/forms/LoginForm.tsx`
  - `frontend/src/components/auth/forms/RegisterForm.tsx`
- **Actions**:
  1. Refactor `LoginPage.tsx` and `RegisterPage.tsx` to use the unified warm palette instead of `kd-` styles.
  2. Replace hardcoded hex values in `LoginForm.tsx` and `RegisterForm.tsx` with standard design tokens (`border-line`, `bg-paper`, `text-ink`, `text-muted`, `bg-courtroom`, `border-brass`).
  3. Ensure Google and social login buttons match the calm editorial aesthetic with clear focus rings.
- **Verification**: `node --test frontend/tests/firebaseAuth.test.mjs` and `npm --prefix frontend run build`.

---

## Task 3: App Shell, Navigation & Layout Elevation
- **Files**:
  - `frontend/src/components/layout/Sidebar.tsx`
  - `frontend/src/components/layout/Topbar.tsx`
  - `frontend/src/components/layout/CaseWorkspaceLayout.tsx`
- **Actions**:
  1. Organize sidebar navigation into 4 logical legal groups:
     - *Matters & Documents*: Home, Cases, Documents.
     - *Legal Intelligence*: Legal Research, Legal Library.
     - *Practice & Courtroom*: Drafting Studio, Courtroom Simulator, Activity History.
     - *Account & Preferences*: Profile, Settings, Admin (when admin role).
  2. Fix topbar breadcrumb overflow on tablet/mobile by enforcing `max-w-[180px] truncate` on intermediate segments.
  3. Polish `CaseWorkspaceLayout.tsx` tabs and case header hierarchy.
- **Verification**: `npm --prefix frontend run build`.

---

## Task 4: Dashboard & Case Management Polish
- **Files**:
  - `frontend/src/pages/app/DashboardPage.tsx`
  - `frontend/src/components/dashboard/DashboardCaseCard.tsx`
  - `frontend/src/pages/app/CaseOverviewPage.tsx`
- **Actions**:
  1. Enhance `DashboardPage.tsx` with an authoritative editorial legal metrics strip (Active Matters, Requiring Attention, Today's Hearings).
  2. Redesign `DashboardCaseCard.tsx`: clean up cramped 1-click shortcuts, highlight CNR number and next hearing date with high readability.
  3. Polish `CaseOverviewPage.tsx` definition lists and metadata cards.
- **Verification**: `node --test frontend/tests/caseAnalytics.test.mjs` and `npm --prefix frontend run build`.

---

## Task 5: AI Legal Chat, Document Editor & Profile Polish
- **Files**:
  - `frontend/src/pages/app/CaseChatPage.tsx`
  - `frontend/src/components/drafting/BilingualDocumentEditor.tsx`
  - `frontend/src/pages/app/ProfilePage.tsx`
- **Actions**:
  1. In `CaseChatPage.tsx`: eliminate `COFFEE_BTN`, standardize persona selector, refine message cards.
  2. In `BilingualDocumentEditor.tsx`: unify toolbar buttons to standard heights, refine court-sheet margins (2-inch left filing margin).
  3. In `ProfilePage.tsx`: fix broken dynamic Tailwind class interpolation `h-${Math.round(size / 4)}` with safe explicit styles.
- **Verification**: `npm --prefix frontend run build`, `node --test frontend/tests/*.test.mjs`, and `python tests/run_phase1_verification.py`.
