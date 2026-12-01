# Minimal Legal Dashboard Frontend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform the legal dashboard frontend into an uncluttered, high-speed workspace featuring a unified omnibar, conditional alert strip, responsive 2-column active case card grid with 1-click action buttons, GSAP-powered micro-interactions, and real `lucide-react` icons, completely pruning the history timeline and permanent document queue.

**Architecture:** Refactor `frontend/src/pages/app/DashboardPage.tsx` to adopt the minimal Variation 2 layout. Extract a clean, reusable `DashboardCaseCard` equipped with GSAP entrance staggering and micro-interaction states that honors `prefers-reduced-motion`. Prune dead activity and document sidebar clutter.

**Tech Stack:** React 19, TypeScript 5.9, Tailwind CSS 4, GSAP (`gsap`), `lucide-react`, Vite 7.

**Spec:** `docs/superpowers/specs/2026-11-14-minimal-dashboard-frontend-design.md`

## Global Constraints
- **Strict UI Icon Standard:** Use *only* standard icons from `lucide-react` (`FileText`, `Scale`, `MessageSquare`, `AlertTriangle`, `Plus`, `Search`). Absolutely no emojis, AI-generated icons, or custom SVG blobs in place of UI icons.
- **Motion & Accessibility:** Micro-interactions and choreographed entrances powered by GSAP (`gsap`) must strictly honor `prefers-reduced-motion`.
- **Net Code Deletion (Ponytail Philosophy):** Strip verbose wrappers and unnecessary widgets. Leave the dashboard simpler, faster, and more maintainable.
- **Routing Stability:** All shortcuts must route directly to valid existing paths (`/cases/:id/documents`, `/cases/:id/analysis`, `/cases/:id/chat`, `/cases/new`, `/documents`, `/research`).

## Review Focus
1. **Empty Search Result Handling:** When an advocate types in the omnibar and matches 0 active cases, a clean empty state with a reset search button and a direct link to "Search Public Legal Sources" (`/research?q=...`) must appear.
2. **Reduced Motion Grace:** When `prefers-reduced-motion: reduce` is active on the user's OS, all GSAP entrance animations must immediately resolve without delay or transition jank.
3. **Responsive Grid Layout:** On mobile viewports (`< 768px`), the 2-column grid must cleanly stack to a single column with full-width touch targets.
4. **Conditional Alert Visibility:** If 0 documents are in `failed` or `needs_review` state, the alert strip must consume exactly 0 vertical pixels (`null`).
5. **Real Icon Integrity:** Every button and indicator must render a genuine `lucide-react` SVG icon.

---

### Task 1: Install GSAP and Create Motion Animation Hook

**Files:**
- Modify: `frontend/package.json`
- Create: `frontend/src/hooks/useDashboardMotion.ts`
- Test: Build check via `npm --prefix frontend run build`

**Interfaces:**
- Consumes: `gsap` library
- Produces: `useDashboardMotion()` returning `{ containerRef, animateEntrance }` with reduced-motion bypass.

- [ ] **Step 1: Install `gsap` dependency in `frontend/package.json`**
Install `gsap` using `npm --prefix frontend install gsap` (or updating `package.json`).

- [ ] **Step 2: Create `frontend/src/hooks/useDashboardMotion.ts`**
Implement `useDashboardMotion`:
```typescript
import { useEffect, useRef } from "react";
import gsap from "gsap";

export function useDashboardMotion(itemSelector = ".case-card", dependencies: unknown[] = []) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion) {
      gsap.set(itemSelector, { opacity: 1, y: 0 });
      return;
    }

    const elements = containerRef.current.querySelectorAll(itemSelector);
    if (!elements || elements.length === 0) return;

    gsap.fromTo(
      elements,
      { opacity: 0, y: 14 },
      {
        opacity: 1,
        y: 0,
        duration: 0.35,
        stagger: 0.05,
        ease: "power2.out",
        clearProps: "transform,opacity",
      }
    );
  }, dependencies);

  return { containerRef };
}
```

- [ ] **Step 3: Verify TypeScript compilation**
Run: `npm --prefix frontend run build`  
Expected: PASS

- [ ] **Step 4: Commit**
```bash
git add frontend/package.json frontend/package-lock.json frontend/src/hooks/useDashboardMotion.ts
git commit -m "feat(dashboard): add gsap and useDashboardMotion hook"
```

---

### Task 2: Build `DashboardCaseCard` Component with Real UI Icons

**Files:**
- Create: `frontend/src/components/dashboard/DashboardCaseCard.tsx`
- Test: Build check via `npm --prefix frontend run build`

**Interfaces:**
- Consumes: `CaseSummary` from `@/api/types`, `lucide-react` (`FileText`, `Scale`, `MessageSquare`, `Calendar`, `ChevronRight`)
- Produces: `DashboardCaseCard({ caseItem }: { caseItem: CaseSummary })`

- [ ] **Step 1: Create `frontend/src/components/dashboard/DashboardCaseCard.tsx`**
Implement the minimal card with:
- Case title linking to `/cases/:id`
- Court, case number, and next hearing date / active status badge
- Document count badge
- 3 clean quick-action buttons:
  - `<FileText className="h-3.5 w-3.5 text-muted" /> Documents` → `/cases/${item.id}/documents`
  - `<Scale className="h-3.5 w-3.5 text-muted" /> Analysis` → `/cases/${item.id}/analysis`
  - `<MessageSquare className="h-3.5 w-3.5 text-brass" /> AI Chat` → `/cases/${item.id}/chat`
- Micro-interactions: subtle hover elevation, active scale transition (`active:scale-[0.98]`).

- [ ] **Step 2: Verify component build**
Run: `npm --prefix frontend run build`  
Expected: PASS

- [ ] **Step 3: Commit**
```bash
git add frontend/src/components/dashboard/DashboardCaseCard.tsx
git commit -m "feat(dashboard): create DashboardCaseCard with real UI icons and action shortcuts"
```

---

### Task 3: Refactor `DashboardPage.tsx` with Omnibar, Alert Banner, and 2-Column Grid

**Files:**
- Modify: `frontend/src/pages/app/DashboardPage.tsx`
- Test: Build check via `npm --prefix frontend run build`

**Interfaces:**
- Consumes: `casesApi.list`, `documentsApi.listAcrossCases`, `useDashboardMotion`, `DashboardCaseCard`, `lucide-react` (`Search`, `Plus`, `AlertTriangle`, `X`)
- Produces: Clean, uncluttered `/dashboard` route.

- [ ] **Step 1: Implement the decluttered `DashboardPage.tsx`**
1. Top Action Header:
   - "Matters" title with active matter count pill.
   - High-contrast `+ New Case` button (`<Plus className="h-3.5 w-3.5" />`).
2. Unified Omnibar Search:
   - `<Search className="h-4 w-4 text-muted" />` icon.
   - Real-time client filter over loaded active cases.
   - Pressing Enter or clicking jump allows searching global legal research (`/research?q=...`).
3. Conditional Alert Banner:
   - Query documents with status `["failed", "needs_review"]`.
   - If found: renders `<AlertTriangle className="h-4 w-4 text-amber-600" />` with count and link to `/documents`.
   - If clean: returns `null`.
4. Responsive 2-Column Card Grid:
   - Render `filteredCases.map(item => <DashboardCaseCard key={item.id} caseItem={item} />)` inside `grid grid-cols-1 md:grid-cols-2 gap-4`.
   - Attach `containerRef` from `useDashboardMotion`.
5. Empty State:
   - Clean empty state with real `lucide-react` icons and a single `Create case` action.
6. Pruning:
   - Remove `ActivityList` and `DashboardDocumentState` imports and renderings.

- [ ] **Step 2: Verify frontend compilation and bundle**
Run: `npm --prefix frontend run build`  
Expected: PASS

- [ ] **Step 3: Commit**
```bash
git add frontend/src/pages/app/DashboardPage.tsx
git commit -m "refactor(dashboard): declutter home page to minimal 2-column card grid with omnibar"
```

---

### Task 4: Visual Polish, Verification, and Cleanup

**Files:**
- Modify/Verify: `frontend/src/pages/app/DashboardPage.tsx`
- Test: `npm --prefix frontend run build`

**Interfaces:**
- End-to-end verification of responsiveness, motion, icon integrity, and net line deletion.

- [ ] **Step 1: Run complete frontend build**
Run: `npm --prefix frontend run build`  
Expected: PASS with 0 TypeScript errors.

- [ ] **Step 2: Verify git diff for net code deletion and simplicity**
Run: `git diff --stat HEAD~3`  
Verify: More lines deleted from `DashboardPage.tsx` than added, no unused imports left behind.

- [ ] **Step 3: Commit final cleanup**
```bash
git commit --allow-empty -m "chore(dashboard): verify minimal UI and GSAP micro-interactions"
```
