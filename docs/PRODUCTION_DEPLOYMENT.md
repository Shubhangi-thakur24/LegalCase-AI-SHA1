# Production deployment

Production API containers keep `RUN_MIGRATIONS=false`. Apply the schema with the dedicated Alembic one-shot service before starting the new application version:

```sh
docker compose -f docker-compose.prod.yml --profile tools run --rm legalcase-migration
docker compose -f docker-compose.prod.yml up -d --build
```

The first command exits nonzero on an Alembic failure; deploy automation must stop there. Alembic records completion in `alembic_version`. A PostgreSQL advisory lock serializes migration runs across deployment runners. Current migrations add nullable `users.pending_email`, `knowledge_chat_conversations`/`knowledge_chat_messages`, and indexed API metrics; downgrade removes these additions and the captured telemetry/chat records, so take a database backup before rollback.

The always-running Docker Compose deployment starts one dedicated news worker independently of browser sessions:

```sh
docker compose -f docker-compose.prod.yml up -d legalcase-news-worker
```

It reuses the API image, database settings and existing Tavily/Gemini services. PostgreSQL advisory locking prevents duplicate refreshes if another worker is accidentally started. Set `LEGAL_NEWS_REFRESH_INTERVAL_SECONDS` (default `300`). The API's in-process scheduler is disabled in production Compose. The worker's container health check verifies its process remains alive; refresh successes and failures are logged without credentials.

For a host that sleeps or suspends workers, configure that provider's external scheduler to POST `/api/v1/legal-news/scheduled-refresh` every five minutes with `X-Scheduler-Token`. Set a long random `LEGAL_NEWS_SCHEDULER_TOKEN` in the backend environment and scheduler secret store. Do not place it in frontend configuration. The endpoint rejects requests when no secret is configured, is rate limited, and shares the advisory lock with the worker.

No live production migration or scheduler invocation is run by this repository change. Verify the target schema backup and deployment secrets in the deployment environment before release.
