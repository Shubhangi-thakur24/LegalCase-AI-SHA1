# LegalCase Platform — Audited Implementation Plan

**Goal:** Complete the existing case, library, legal research, per-case chat, drafting, and reading workflows without duplicating working pages or presenting generated legal material as verified law.

## Repository Audit

The application already contains case-management, library, research, case-chat, legal-editor, and template surfaces. This plan therefore focuses on connecting those surfaces to the existing catalog and preserving the user's no-synthetic-content requirement.

The repository includes an Open India Law loader and a `library_catalog_documents` table with source, license, verification, completeness, and full-text fields. The checked-in `temp_open_india_law` directory contains coverage metadata, not the underlying legal corpus. Do not invent records to fill empty categories.

## Non-Negotiable Requirements

- Never ship embedded case summaries, statutory text, citations, headnotes, dates, or official links as verified legal material.
- Serve library and case-law results from catalog records with an accepted verification status and source URL.
- Do not turn database errors or empty search results into success-shaped static fallbacks.
- Show available full text in the app and provide only vetted official-reference links where available.
- Keep case-private documents out of public case-law search; authorize per-case retrieval before chat.
- Add books, papers, statutes, or judgments only from licensed or official sources, preserving attribution and completeness.

## Tasks

### 1. Remove embedded and inferred legal corpora — Complete

- Remove the hard-coded repository datasets and the predictor that returned fixed precedents.
- Remove derived case metadata and invented citations/URLs from case-law search.
- Make the citation drawer request acts, sections, and judgments from the library API.
- Replace static-data tests with checks that the editor uses source-backed APIs.

### 2. Make catalog queries the single source of library content — Complete

- Require `VERIFIED_OFFICIAL` or `VERIFIED_AUTHORIZED` records with a source URL.
- Use the catalog for library search, act listings/details, scholarly results, and library research.
- Remove static fallback behavior and allow query/database errors to surface.
- Report catalog completeness from stored records, not hard-coded corpus sizes.

### 3. Tighten source verification — Complete

- Match official and authorized hostnames by domain boundary, not substring.
- Allow official Indian court domains used by the catalog.
- Reject malformed, unsupported-scheme, and lookalike source URLs.

### 4. Ingest authentic content — Pending source availability

- Import only official or openly licensed source material.
- Preserve the original source URL, license, attribution, language, and completeness metadata.
- Do not claim full-text availability for metadata-only or partial records.
- Keep a category empty until verified material is available; do not generate placeholder books, cases, or Acts.

### 5. Verify user-facing workflows — In progress

- Run focused tests for verification filtering, empty-catalog behavior, and error propagation.
- Build the frontend and check that the citation drawer consumes the verified catalog.
- Verify case creation, active-matter context, case access tiers, case chat, research, templates, and in-app reading against the existing routes and APIs.
- Confirm real content availability only after authorized catalog ingestion; the codebase's local coverage directory is not a content corpus.

## Acceptance Criteria

- An empty catalog returns empty results, never fabricated legal content.
- Unverified or sourceless catalog rows are excluded.
- Case-law results come only from verified catalog judgments; private matter records are not included.
- Citation insertion uses sourced catalog text and does not label an excerpt as a judicial ratio.
- Existing feature pages remain intact and use the shared database-backed content path.
- Tests and the frontend production build pass; any missing source data is reported as a data-ingestion dependency, not concealed with synthetic results.
