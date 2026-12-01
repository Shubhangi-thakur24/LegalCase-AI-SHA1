from __future__ import annotations

import argparse
import asyncio
import importlib
import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT / "backend" / ".env", override=False)

CRITICAL_MODULES = [
    "backend.main",
    "backend.core.config",
    "backend.core.production_guard",
    "backend.api.health_ready",
    "backend.api.library_content",
    "backend.api.library_media",
    "backend.api.personal_library",
    "backend.legal_research.open_law_service",
    "backend.legal_sources.registry",
    "backend.legal_sources.adapters.open_india_law",
    "backend.knowledge_graph.nlp.citation_extractor",
    "backend.knowledge_graph.datasets.open_india_law_loader",
]


def verify_imports() -> None:
    for mod_name in CRITICAL_MODULES:
        importlib.import_module(mod_name)
    print(f"[OK] Imported {len(CRITICAL_MODULES)} critical backend modules cleanly.")


def verify_config() -> None:
    from backend.core.production_guard import is_production_env, validate_production_settings

    warnings = validate_production_settings()
    mode = "PRODUCTION" if is_production_env() else "DEVELOPMENT/STAGING"
    print(f"[OK] Configuration validated in {mode} mode (warnings={len(warnings)}).")


async def verify_http_endpoints() -> None:
    import httpx
    from backend.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        live = await client.get("/api/v1/health/live")
        assert live.status_code == 200, f"/live failed: {live.status_code} {live.text}"
        assert "X-Request-ID" in live.headers, "Missing X-Request-ID security header"
        assert live.headers.get("X-Content-Type-Options") == "nosniff"
        print("[OK] GET /api/v1/health/live -> 200 OK with security headers.")

        ready = await client.get("/api/v1/health/ready")
        assert ready.status_code in (200, 503), f"/ready unexpected status: {ready.status_code}"
        print(f"[OK] GET /api/v1/health/ready -> {ready.status_code} ({ready.json().get('status')}).")

        search = await client.get("/api/v1/library/content/open-law/search?q=bail&limit=5")
        assert search.status_code == 200, f"/open-law/search failed: {search.status_code} {search.text}"
        print("[OK] GET /api/v1/library/content/open-law/search -> 200 OK.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify LegalCase backend production readiness.")
    parser.add_argument("--quick", action="store_true", help="Skip ASGI HTTP endpoint probes.")
    args = parser.parse_args()

    verify_imports()
    verify_config()
    if not args.quick:
        asyncio.run(verify_http_endpoints())
    print("\nALL BACKEND PRODUCTION CHECKS PASSED.")


if __name__ == "__main__":
    main()