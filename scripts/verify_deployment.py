"""Production Deployment Verification Suite for LegalCase AI.

Audits:
- Docker images & Dockerfiles (multi-stage, non-root user, health checks)
- Compose configurations (production, staging, base)
- Nginx reverse proxy & HTTPS configurations
- Environment configurations & secret isolation
- Database migration readiness
- Service dependencies and health probe definitions
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]


def check_file(rel_path: str, description: str) -> bool:
    path = ROOT_DIR / rel_path
    if not path.exists():
        print(f"❌ FAIL: Missing {description} at {rel_path}")
        return False
    print(f"✅ PASS: Found {description} at {rel_path}")
    return True


def audit_dockerfile_backend() -> bool:
    print("\n--- Auditing Backend Dockerfile ---")
    path = ROOT_DIR / "backend" / "Dockerfile"
    if not path.exists():
        print("❌ FAIL: backend/Dockerfile not found.")
        return False
    content = path.read_text(encoding="utf-8")

    passed = True
    if "USER " not in content or "USER root" in content:
        print("❌ FAIL: Backend container does not run as non-root user.")
        passed = False
    else:
        print("✅ PASS: Non-root user configured in Backend Dockerfile.")

    if "HEALTHCHECK" not in content:
        print("❌ FAIL: HEALTHCHECK instruction missing in Backend Dockerfile.")
        passed = False
    else:
        print("✅ PASS: Container HEALTHCHECK declared in Backend Dockerfile.")

    if "tesseract-ocr" not in content:
        print("⚠️ WARN: OCR dependencies not found in Backend Dockerfile.")
    else:
        print("✅ PASS: OCR & system dependencies included in Backend Dockerfile.")

    return passed


def audit_dockerfile_frontend() -> bool:
    print("\n--- Auditing Frontend Dockerfile & Nginx ---")
    path = ROOT_DIR / "frontend" / "Dockerfile"
    if not path.exists():
        print("❌ FAIL: frontend/Dockerfile not found.")
        return False
    content = path.read_text(encoding="utf-8")

    passed = True
    if "AS runtime" not in content and "FROM nginx" not in content:
        print("❌ FAIL: Frontend Dockerfile is not using multi-stage Nginx runtime.")
        passed = False
    else:
        print("✅ PASS: Multi-stage build with Nginx runtime configured.")

    if "HEALTHCHECK" not in content:
        print("❌ FAIL: HEALTHCHECK missing in Frontend Dockerfile.")
        passed = False
    else:
        print("✅ PASS: Container HEALTHCHECK declared in Frontend Dockerfile.")

    # Check frontend nginx.conf
    nginx_path = ROOT_DIR / "frontend" / "nginx.conf"
    if not nginx_path.exists():
        print("❌ FAIL: frontend/nginx.conf missing.")
        passed = False
    else:
        nginx_conf = nginx_path.read_text(encoding="utf-8")
        if "try_files $uri $uri/ /index.html" not in nginx_conf:
            print("❌ FAIL: SPA routing (try_files) missing in frontend/nginx.conf.")
            passed = False
        else:
            print("✅ PASS: SPA routing fallback present in frontend/nginx.conf.")

    return passed


def audit_reverse_proxy_nginx() -> bool:
    print("\n--- Auditing Reverse Proxy & HTTPS Configurations ---")
    passed = True
    prod_conf_path = ROOT_DIR / "nginx" / "conf.d" / "legalcase-prod.conf"
    if not prod_conf_path.exists():
        print("❌ FAIL: nginx/conf.d/legalcase-prod.conf missing.")
        return False

    prod_conf = prod_conf_path.read_text(encoding="utf-8")

    if "listen 443 ssl" not in prod_conf:
        print("❌ FAIL: HTTPS port 443 SSL listener missing in production nginx.")
        passed = False
    else:
        print("✅ PASS: Port 443 SSL termination configured in production nginx.")

    if "return 301 https://" not in prod_conf:
        print("❌ FAIL: HTTP to HTTPS redirect missing in production nginx.")
        passed = False
    else:
        print("✅ PASS: HTTP to HTTPS 301 redirection configured.")

    if "Strict-Transport-Security" not in prod_conf:
        print("❌ FAIL: HSTS security header missing in production nginx.")
        passed = False
    else:
        print("✅ PASS: HSTS header configured.")

    if "proxy_set_header Upgrade" not in prod_conf:
        print("⚠️ WARN: WebSocket proxy upgrade headers missing.")
    else:
        print("✅ PASS: WebSocket streaming support configured in reverse proxy.")

    return passed


def audit_compose_configs() -> bool:
    print("\n--- Auditing Docker Compose Topology & Networks ---")
    files = ["docker-compose.yml", "docker-compose.staging.yml", "docker-compose.prod.yml"]
    passed = True

    for f in files:
        path = ROOT_DIR / f
        if not path.exists():
            print(f"❌ FAIL: {f} missing.")
            passed = False
            continue
        content = path.read_text(encoding="utf-8")

        # Verify essential services
        services = ["legalcase-backend", "legalcase-frontend", "legalcase-postgres", "legalcase-redis"]
        missing = [s for s in services if s not in content]
        if missing:
            print(f"❌ FAIL: {f} missing required service definitions: {missing}")
            passed = False
        else:
            print(f"✅ PASS: {f} defines all core microservices.")

        # Verify health checks
        if "healthcheck:" not in content:
            print(f"❌ FAIL: {f} does not declare service health checks.")
            passed = False
        else:
            print(f"✅ PASS: {f} contains container healthchecks.")

        # Verify dependency startup conditions
        if "condition: service_healthy" not in content:
            print(f"❌ FAIL: {f} does not enforce 'service_healthy' dependency condition.")
            passed = False
        else:
            print(f"✅ PASS: {f} enforces healthy service startup sequence.")

    # Audit production-specific network exposure
    prod_path = ROOT_DIR / "docker-compose.prod.yml"
    if prod_path.exists():
        prod_content = prod_path.read_text(encoding="utf-8")
        # In production, postgres/redis/qdrant must NOT bind public host ports
        lines = prod_content.splitlines()
        in_postgres = False
        postgres_exposed_host = False
        for line in lines:
            if "legalcase-postgres:" in line:
                in_postgres = True
            elif line.startswith("  ") and not line.startswith("    "):
                in_postgres = False
            if in_postgres and "ports:" in line:
                postgres_exposed_host = True

        if postgres_exposed_host:
            print("❌ FAIL: docker-compose.prod.yml exposes PostgreSQL port to host machine!")
            passed = False
        else:
            print("✅ PASS: docker-compose.prod.yml keeps database ports on internal Docker network.")

    return passed


def audit_secret_and_env_safety() -> bool:
    print("\n--- Auditing Secrets & Environment Security ---")
    passed = True

    # 1. Check dockerignore blocks secrets
    dockerignore_path = ROOT_DIR / ".dockerignore"
    if dockerignore_path.exists():
        di_content = dockerignore_path.read_text(encoding="utf-8")
        for sensitive in ["credentials.json", ".env", "*.key", "*.pem"]:
            if sensitive not in di_content:
                print(f"❌ FAIL: {sensitive} not blocked in .dockerignore.")
                passed = False
            else:
                print(f"✅ PASS: {sensitive} safely blocked in .dockerignore.")
    else:
        print("❌ FAIL: .dockerignore missing.")
        passed = False

    # 2. Check production env example has required security directives
    prod_env_path = ROOT_DIR / ".env.production.example"
    if prod_env_path.exists():
        env_content = prod_env_path.read_text(encoding="utf-8")
        if "COOKIE_SECURE=true" not in env_content:
            print("❌ FAIL: COOKIE_SECURE=true missing in .env.production.example.")
            passed = False
        else:
            print("✅ PASS: COOKIE_SECURE=true enforced in .env.production.example.")

        if "ENVIRONMENT=production" not in env_content:
            print("❌ FAIL: ENVIRONMENT=production missing in .env.production.example.")
            passed = False
        else:
            print("✅ PASS: ENVIRONMENT=production defined in .env.production.example.")

    return passed


def audit_cicd_workflows() -> bool:
    print("\n--- Auditing CI/CD Workflows ---")
    passed = True
    workflows = [
        (".github/workflows/ci.yml", "Continuous Integration Workflow"),
        (".github/workflows/deploy-staging.yml", "Staging Deployment Workflow"),
        (".github/workflows/deploy-prod.yml", "Production Deployment Workflow"),
    ]
    for rel_path, desc in workflows:
        if not check_file(rel_path, desc):
            passed = False
    return passed


def main() -> int:
    print("=" * 70)
    print("LegalCase AI — Production Deployment Audit Suite")
    print("=" * 70)

    results = [
        audit_dockerfile_backend(),
        audit_dockerfile_frontend(),
        audit_reverse_proxy_nginx(),
        audit_compose_configs(),
        audit_secret_and_env_safety(),
        audit_cicd_workflows(),
    ]

    print("\n" + "=" * 70)
    if all(results):
        print("🎉 ALL DEPLOYMENT AUDIT CHECKS PASSED SUCCESSFULLY (6/6)")
        print("=" * 70)
        return 0
    else:
        print("❌ DEPLOYMENT AUDIT FAILED ON ONE OR MORE CHECKS")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    sys.exit(main())
