"""Database Backup and Recovery Manager for LegalCase AI.

Provides cross-database backup procedures and non-destructive recovery
verification across PostgreSQL, Redis, Qdrant, and Neo4j.
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any

from sqlalchemy import text

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

BACKUP_DIR = Path(__file__).resolve().parents[2] / "backups"


class DatabaseBackupManager:
    """Orchestrates backup and snapshot workflows across all four databases."""

    def __init__(self, backup_dir: Path | None = None) -> None:
        self.backup_dir = backup_dir or BACKUP_DIR
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.settings = get_settings()

    async def backup_postgres_metadata(self) -> dict[str, Any]:
        """Export table row counts, schema state, and migration revision non-destructively."""
        from backend.database.session import SessionLocal

        results: dict[str, Any] = {"timestamp": time.time(), "tables": {}}
        async with SessionLocal() as session:
            # Migration head
            ver_res = await session.execute(text("SELECT version_num FROM alembic_version"))
            row = ver_res.first()
            results["alembic_version"] = row[0] if row else None

            # Table statistics
            tables = [
                "users", "cases", "documents", "document_chunks",
                "courtroom_sessions", "analyses", "conversations",
                "refresh_sessions", "audit_logs", "phone_verifications",
                "legal_source_imports", "legal_source_settings"
            ]
            for t in tables:
                try:
                    count_res = await session.execute(text(f"SELECT COUNT(*) FROM {t}"))
                    results["tables"][t] = count_res.scalar() or 0
                except Exception as exc:
                    results["tables"][t] = f"error: {exc}"

        backup_file = self.backup_dir / f"postgres_meta_{int(time.time())}.json"
        with open(backup_file, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)

        results["backup_file"] = str(backup_file)
        return results

    async def backup_redis_snapshot(self) -> dict[str, Any]:
        """Trigger non-blocking background save on Redis or dump key counts."""
        from backend.core.redis_client import create_redis_client

        client = create_redis_client()
        try:
            info = await client.info()
            # Request background save if supported
            bgsave_triggered = False
            try:
                await client.bgsave()
                bgsave_triggered = True
            except Exception as bgsave_err:
                logger.debug("Redis bgsave skipped: %s", bgsave_err)

            dbsize = await client.dbsize()
            return {
                "redis_version": info.get("redis_version"),
                "connected_clients": info.get("connected_clients"),
                "used_memory_human": info.get("used_memory_human"),
                "total_keys": dbsize,
                "bgsave_triggered": bgsave_triggered,
                "timestamp": time.time(),
            }
        finally:
            await client.aclose()

    async def backup_qdrant_collections(self) -> dict[str, Any]:
        """Verify Qdrant collections and report point counts."""
        from backend.vectorstore.qdrant_client import create_qdrant_client

        client = create_qdrant_client()
        try:
            collections = await client.get_collections()
            col_info = {}
            for col in collections.collections:
                info = await client.get_collection(col.name)
                col_info[col.name] = {
                    "points_count": getattr(info, "points_count", None),
                    "indexed_vectors_count": getattr(info, "indexed_vectors_count", None),
                    "status": getattr(info, "status", None),
                }
            return {
                "collections": col_info,
                "timestamp": time.time(),
            }
        finally:
            await client.close()

    async def backup_neo4j_summary(self) -> dict[str, Any]:
        """Verify Neo4j connectivity and report node/edge counts."""
        from backend.knowledge_graph.connection import get_neo4j_driver, is_neo4j_available

        if not is_neo4j_available():
            return {"status": "offline_or_disabled", "timestamp": time.time()}

        driver = get_neo4j_driver()
        if not driver:
            return {"status": "driver_unavailable", "timestamp": time.time()}

        database = getattr(self.settings, "neo4j_database", "neo4j")
        async with driver.session(database=database) as session:
            n_res = await session.run("MATCH (n) RETURN count(n) AS node_count")
            node_count = (await n_res.single())["node_count"]
            r_res = await session.run("MATCH ()-[r]->() RETURN count(r) AS rel_count")
            rel_count = (await r_res.single())["rel_count"]

        return {
            "node_count": node_count,
            "rel_count": rel_count,
            "status": "connected",
            "timestamp": time.time(),
        }
