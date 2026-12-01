# Design Specification: Minimal Legal Dashboard Frontend

**Date:** 2026-11-14  
**Topic:** Dashboard Declutter & Minimal UI (Variation 2, Approach 1)  
**Status:** Pending User Approval  

---

## 1. Intent & Why
The current Home Dashboard (`/dashboard`) is cluttered with secondary information—specifically a verbose history activity timeline occupying half the viewport, a permanent right-side document processing queue, decorative greetings, and redundant duplicate navigation links.

Advocates and legal teams need immediate, distraction-free access to their active matters and quick actions. The intent is to declutter the dashboard into a minimal, fast-scanning workspace that puts active cases front-and-center and exposes 1-click workflows (Documents, Analysis, AI Chat).

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **Minimal, Actionable Interface:** Present active cases in a responsive 2-column card grid (Variation 2) with direct shortcuts (`Documents`, `Analysis`, `AI Chat`).
- **Unified Quick Omnibar:** Top search input to filter matters or jump straight into research queries.
- **Single Primary Action:** Clean, prominent `+ New Case` button.
- **Conditional Alert Strip:** A quiet, single-line amber banner that renders *only* if any documents fail processing or need review. When all documents are fine, 0 vertical space is consumed.
- **Net Code Deletion (Ponytail Philosophy):** Simplify `DashboardPage.tsx`, eliminating unused wrappers and redundant sub-components.
- **Strict UI Icon Standard:** Use *only* standard icons from the project's official icon library (`lucide-react` — e.g. `FileText`, `Scale`, `MessageSquare`, `AlertTriangle`, `Plus`, `Search`). Absolutely no AI-generated icons, custom image blobs, or emojis in place of UI icons.
- **GSAP & UI/UX Pro Max Motion:** High-polish micro-interactions and choreographed entrances powered by GSAP (`gsap`), adhering to UI/UX Pro Max standards:
  - Staggered card entrance reveal on page load (`y: 12px -> 0`, `opacity: 0 -> 1`, `power2.out`, stagger `0.06s`).
  - Interactive hover micro-feedback on cards (`y: -2px`) and action buttons (subtle scale, responsive state transitions).
  - Smooth slide-down reveal for the conditional alert banner.
  - Strict compliance with `prefers-reduced-motion`.

### Non-Goals
- Modifying backend APIs or changing the schema of `casesApi` or `documentsApi`.
- Re-architecting the global AppShell, sidebar routes, or breadcrumbs.
- Altering the dedicated `/history` or `/documents` pages.

### Anti-Goals
- Adding complex widget customizers, draggable dashboard panels, or multi-tab layouts to the home page.
- Introducing heavy new external dependencies or abstraction layers.

---

## 3. Approaches Considered & Trade-Offs

1. **Approach 1: In-Place Streamlined Refactor (Selected)**
   - Directly refactor `frontend/src/pages/app/DashboardPage.tsx` using native components and Tailwind utility classes.
   - *Pros:* Minimum lines of code, zero boilerplate, net deletion of clutter, preserves routing stability.
   - *Cons:* None.
2. **Approach 2: Modular Component Extraction**
   - Split dashboard into multiple small files (`DashboardSearch.tsx`, `DashboardGrid.tsx`, `DashboardAlert.tsx`).
   - *Trade-off:* Over-engineered for a single ~90-line page view.
3. **Approach 3: Router Consolidation**
   - Merge `/dashboard` and `/cases` into one route.
   - *Trade-off:* High blast radius across the application shell and navigation.

---

## 4. Detailed Component Design

### 4.1 Header & Omnibar
- **Title & Primary Action:** "Active Matters" title with active matter count, alongside a high-contrast `+ New Case` button (`/cases/new`).
- **Search Omnibar:** A full-width search input with placeholder `"Search matters, citations, acts, or ask AI..."` that filters the displayed case cards in real-time and provides a quick jump to `/research?q=...`.

### 4.2 Conditional Alert Banner
- Query `documentsApi.listAcrossCases({ status: ["failed", "needs_review"], pageSize: 10 })`.
- If `attention.length > 0`: Render a sleek, amber banner (`border-l-3 border-amber-500 bg-amber-500/10`) detailing the pending item count with a direct link to `/documents`.
- If `attention.length === 0`: Render nothing (`null`).

### 4.3 Responsive Case Cards (2-Column Grid)
- Rendered in `grid grid-cols-1 md:grid-cols-2 gap-4`.
- Each card contains:
  - **Header:** Case title (bold, links to `/cases/:id`), court name, and case number.
  - **Badges/Metadata:** Hearing badge (`Hearing: <date>` or `Active`), total documents count.
  - **Quick Action Bar (Bottom):** 3 clean action buttons using standard `lucide-react` icons:
    - `<FileText className="h-3.5 w-3.5" /> Documents` → `/cases/:caseId/documents`
    - `<Scale className="h-3.5 w-3.5" /> Analysis` → `/cases/:caseId/analysis`
    - `<MessageSquare className="h-3.5 w-3.5" /> AI Chat` → `/cases/:caseId/chat`
- **Empty State:** If no active cases exist, display a clean, compact empty state with a single `Create case` button.

### 4.4 Pruned / Removed Components
- Remove `ActivityList` from the dashboard.
- Remove `DashboardDocumentState` from the dashboard.
- Remove decorative greetings and redundant multi-link text headers.

### 4.5 Motion & Micro-Interactions (GSAP + UI/UX Pro Max)
- **Dependency:** Add `gsap` to `frontend/package.json`.
- **Choreography:**
  - On mount, query container cards using `useRef` and trigger `gsap.fromTo(".case-card", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.35, stagger: 0.05, ease: "power2.out" })`.
  - Conditional alert strip entrance: `gsap.fromTo(".alert-strip", { opacity: 0, y: -8 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.out" })`.
- **Button & Card Feedback:**
  - Micro-interactions for `[Documents]`, `[Analysis]`, `[AI Chat]` button pills: subtle scale, icon transition, and active states.
  - Card hover state with smooth transform and subtle shadow elevation.
- **Accessibility:**
  - Check `window.matchMedia("(prefers-reduced-motion: reduce)").matches` to skip or immediately resolve animations for motion-sensitive users.

---

## 5. Verification & Testing
- Run existing test suites (`npm test` in `frontend`).
- Verify responsive layout on mobile, tablet, and desktop breakpoints.
- Verify conditional alert banner appears when documents fail and hides when clean.
- Verify all 3 quick-action buttons route correctly to their respective case pages.
