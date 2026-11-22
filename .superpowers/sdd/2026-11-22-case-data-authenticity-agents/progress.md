# SDD ledger — plan: docs/superpowers/plans/2026-11-22-case-data-authenticity-agents.md

## Pre-flight Conflict Scan

| Task Pair / Task | What is produced vs consumed / Check | Finding & Ruling |
|---|---|---|
| Task 1 & Task 2 | Task 1 expands Case metadata; Task 2 cleans analysis fallbacks. Both touch UI pages. | Clean. No shared property conflicts. |
| Task 1 & Task 3 | Task 1 updates CaseResponse/CaseSummary; Task 3 updates Courtroom turn payload & apiClient. | Clean. Distinct endpoints and models. |
| Task 1 & Task 4 | Task 1 renders case list metadata; Task 4 adds animations to lists and tabs. | Clean. Composable layout & motion wrappers. |
| Task 2 & Task 3 | Task 2 removes simulated tags; Task 3 hooks real backend courtroom API. | Synergistic. Task 3 provides the real backend for Task 2. |
| Task 3 & Task 4 | Task 3 returns multi-agent rounds; Task 4 animates round entrance. | Clean. Task 4 consumes rounds array. |
| Task 1 Self | Schema definitions match test expectations. | Clean. |
| Task 2 Self | Evidence assertion aligns with zero-provision expectation. | Clean. |
| Task 3 Self | Agent activity record aligns with savepoint nested transactions. | Clean. |
| Task 4 Self | Framer motion exports align with existing Motion.tsx helpers. | Clean. |

## Progress

- [x] Task 1: Rich Case Data Display Expansion
- [x] Task 2: Content Authenticity & Synthetic Tag Elimination
- [x] Task 3: Agent-Services Live Integration (Courtroom, Ingestion, and eCourts)
- [x] Task 4: Fluid Animations & Micro-Interactions
