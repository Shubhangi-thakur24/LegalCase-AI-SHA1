# Rollback Plan — LegalCase AI

## Trigger Conditions
Roll back immediately if any of the following occur after deployment:
- 5xx error rate exceeds 2x baseline
- P95 API latency increases by > 50%
- Client JS error rate exceeds 0.1% of sessions
- Data integrity, auth, or security regression detected

## Rollback Steps
1. **Revert application containers (< 5 minutes)**:
   ```bash
   docker compose -f docker-compose.prod.yml pull
   git revert <release-commit> --no-edit && git push
   ```
   Or redeploy the previous image tag:
   ```bash
   docker tag legalcase-frontend:<prev-version> legalcase-frontend:latest
   docker compose -f docker-compose.prod.yml up -d --no-deps legalcase-backend legalcase-frontend
   ```
2. **Database migration rollback (< 15 minutes, if schema changed)**:
   ```bash
   .venv/Scripts/python.exe -m alembic -c alembic.ini downgrade -1
   ```
3. **Verify recovery**:
   - `GET /health` returns `200 {"status": "healthy"}`
   - `GET /ready` returns `200 {"status": "ready", "database": "connected"}`
   - Auth login/refresh and core case chat/research smoke checks pass.
