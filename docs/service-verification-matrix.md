# LegalCase Service Verification

| Service | Route and registry | Authorization | Backend/integration | Verified here |
| --- | --- | --- | --- | --- |
| Case Chat | `/cases/:caseId/chat`; shared registry | Authenticated workspace; case access enforced by existing APIs | Existing case chat and streaming APIs | Route/build inspected; no live case request run |
| RAG & Knowledge Graph status | `/cases/:caseId/ai-services` | Case access checked before status is returned | Live Qdrant collection/count, embedding initialization, Neo4j/schema/node count, PostgreSQL chunk and document status | Code path added; live container and ingestion/retrieval checks are blocked when Docker or service credentials are unavailable |
| Legal Research | `/research`; shared registry | Authenticated workspace | Existing legal research and web research APIs; Tavily/Gemini availability depends on deployment credentials | Route/build inspected; no live provider request run |
| Legal Library | `/library`; shared registry | Authenticated workspace and existing library ownership rules | Existing catalog, search, and personal library APIs | Route/build inspected; no live database request run |
| Legal Editor | `/drafting`; shared registry | Authenticated workspace and existing document ownership rules | Existing editor document APIs | Route/build inspected; no live document write run |
| Courtroom | `/courtroom`; shared registry | Authenticated workspace and existing case permissions | Existing courtroom APIs | Route/build inspected; no live courtroom session run |
| Case Analysis | `/cases/:caseId/analysis`; shared registry | Authenticated workspace; case access enforced by existing APIs | Existing analysis APIs | Route/build inspected; no live analysis request run |
| Admin Panel | `/workspace/admin`; shared registry, omitted from search unless super-admin | Frontend route and backend admin endpoints require super-admin | Existing admin APIs plus aggregated trend endpoint | Existing admin security tests pass; no production database query run |
| Profile | `/profile`; shared registry | Authenticated user | Existing authenticated profile update API for supported professional/profile fields | Frontend build/typecheck; no account update submitted |
| Settings | `/settings`; shared registry | Authenticated user | Existing settings and account APIs | Frontend build/typecheck; no account setting changed |
| Legal News | `/dashboard#legal-news-heading`; shared registry | Cached feed is read-only; manual refresh requires super-admin and rate limit | New cached endpoint, Tavily retrieval, Gemini summaries, PostgreSQL-locked five-minute worker | URL normalization tests pass; live Tavily/Gemini/database refresh not run |

Frontend route existence, registry usage, admin gating, and compile-time integration were checked. This workspace does not establish that production credentials, the migrated production schema, or each external service are reachable; the UI retains loading, empty, error, or unavailable states for those cases.
