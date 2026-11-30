from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SafeSQLiteMemoryStore:
    """Persistent 3-tier memory: Semantic (public law), Episodic (scoped), Procedural (versioned)."""

    def __init__(self, db_path: str | Path, allowed_root: str | Path) -> None:
        root = Path(allowed_root).resolve()
        target = Path(db_path).resolve()
        if root not in target.parents and target != root:
            raise ValueError(f"Storage containment violation: {target} outside {root}")
        target.parent.mkdir(parents=True, exist_ok=True)
        self._db_path = target
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS verified_authorities (
                    url TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    citation TEXT NOT NULL,
                    court TEXT NOT NULL,
                    decision_date TEXT NOT NULL,
                    ratio_decidendi TEXT NOT NULL,
                    favors_side TEXT NOT NULL,
                    raw_excerpt TEXT NOT NULL,
                    excerpt_hash TEXT NOT NULL,
                    source_domain TEXT NOT NULL,
                    overruled_status TEXT NOT NULL DEFAULT 'active',
                    fetched_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS research_trajectories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    domain_tag TEXT NOT NULL,
                    query_hash TEXT NOT NULL,
                    attempt_num INTEGER NOT NULL,
                    strategies_json TEXT NOT NULL,
                    verifier_codes_json TEXT NOT NULL,
                    verified_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    signal_value REAL NOT NULL,
                    reason_code TEXT NOT NULL,
                    domain_tag TEXT NOT NULL,
                    source_domain TEXT NOT NULL,
                    suggested_template TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS procedural_playbooks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    domain_tag TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    query_templates_json TEXT NOT NULL,
                    source_weights_json TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE(domain_tag, version)
                );
                """
            )

    # --- Tier 1: Semantic Memory (Public Verified Law Only) ---
    def upsert_verified_authority(self, item: dict[str, Any]) -> None:
        excerpt = str(item["raw_excerpt"]).strip()
        excerpt_hash = hashlib.sha256(excerpt.encode("utf-8")).hexdigest()
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO verified_authorities (
                    url, title, citation, court, decision_date,
                    ratio_decidendi, favors_side, raw_excerpt, excerpt_hash,
                    source_domain, overruled_status, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET
                    ratio_decidendi=excluded.ratio_decidendi,
                    raw_excerpt=excluded.raw_excerpt,
                    excerpt_hash=excluded.excerpt_hash,
                    overruled_status=excluded.overruled_status,
                    fetched_at=excluded.fetched_at
                """,
                (
                    item["url"],
                    item["title"],
                    item["citation"],
                    item.get("court", ""),
                    item.get("decision_date", ""),
                    item.get("ratio_decidendi", ""),
                    item.get("favors_side", "neutral"),
                    excerpt,
                    excerpt_hash,
                    item.get("source_domain", ""),
                    item.get("overruled_status", "active"),
                    item.get("fetched_at", now_iso),
                ),
            )

    def mark_authority_overruled(self, url: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE verified_authorities SET overruled_status = 'overruled' WHERE url = ?",
                (url,),
            )

    def list_verified_authorities(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM verified_authorities
                WHERE overruled_status = 'active'
                ORDER BY fetched_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Tier 2: Episodic Memory (Tenant-Isolated Trajectories) ---
    def log_trajectory(
        self,
        *,
        trace_id: str,
        tenant_id: str,
        case_id: str,
        domain_tag: str,
        query_text: str,
        attempt_num: int,
        strategies: dict[str, str],
        verifier_codes: list[str],
        verified_count: int,
    ) -> None:
        query_hash = hashlib.sha256(query_text.encode("utf-8")).hexdigest()[:16]
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO research_trajectories (
                    trace_id, tenant_id, case_id, domain_tag, query_hash,
                    attempt_num, strategies_json, verifier_codes_json,
                    verified_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    tenant_id,
                    case_id,
                    domain_tag,
                    query_hash,
                    attempt_num,
                    json.dumps(strategies, ensure_ascii=False),
                    json.dumps(verifier_codes),
                    verified_count,
                    now_iso,
                ),
            )

    # --- Feedback Events & Tier 3: Versioned Procedural Playbooks ---
    def record_feedback(
        self,
        *,
        trace_id: str,
        tenant_id: str,
        source_type: str,
        signal_value: float,
        reason_code: str,
        domain_tag: str,
        source_domain: str,
        suggested_template: str = "",
    ) -> None:
        clamped = max(-1.0, min(1.0, float(signal_value)))
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO feedback_events (
                    trace_id, tenant_id, source_type, signal_value, reason_code,
                    domain_tag, source_domain, suggested_template, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    tenant_id,
                    source_type,
                    clamped,
                    reason_code,
                    domain_tag,
                    source_domain,
                    suggested_template,
                    now_iso,
                ),
            )

    def get_feedback_aggregates(self, domain_tag: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT source_domain, COUNT(*) AS cnt, AVG(signal_value) AS avg_signal
                FROM feedback_events
                WHERE domain_tag = ? AND source_domain != ''
                GROUP BY source_domain
                """,
                (domain_tag,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_active_playbook(self, domain_tag: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT version, query_templates_json, source_weights_json, notes
                FROM procedural_playbooks
                WHERE domain_tag = ? AND is_active = 1
                ORDER BY version DESC LIMIT 1
                """,
                (domain_tag,),
            ).fetchone()
        if not row:
            return {
                "version": 0,
                "query_templates": {
                    "supreme_court": "{issue} Supreme Court of India",
                    "high_court": "{issue} High Court India",
                    "new_codes_2024_2026": "{issue} BNS BNSS BSA 2024 2025 2026",
                    "bare_act": "{issue} bare act section India",
                },
                "source_weights": {
                    "indiankanoon.org": 1.0,
                    "indiacode.nic.in": 1.0,
                },
                "notes": "default_baseline",
            }
        return {
            "version": int(row["version"]),
            "query_templates": json.loads(row["query_templates_json"]),
            "source_weights": json.loads(row["source_weights_json"]),
            "notes": row["notes"],
        }

    def promote_playbook(
        self,
        *,
        domain_tag: str,
        query_templates: dict[str, str],
        source_weights: dict[str, float],
        notes: str,
    ) -> int:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT COALESCE(MAX(version), 0) FROM procedural_playbooks WHERE domain_tag = ?",
                (domain_tag,),
            )
            next_version = int(cur.fetchone()[0]) + 1
            conn.execute(
                "UPDATE procedural_playbooks SET is_active = 0 WHERE domain_tag = ?",
                (domain_tag,),
            )
            conn.execute(
                """
                INSERT INTO procedural_playbooks (
                    domain_tag, version, query_templates_json,
                    source_weights_json, is_active, notes, created_at
                ) VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    domain_tag,
                    next_version,
                    json.dumps(query_templates, ensure_ascii=False),
                    json.dumps(source_weights),
                    notes,
                    now_iso,
                ),
            )
        return next_version

    def rollback_playbook(self, domain_tag: str, target_version: int) -> bool:
        with self._connect() as conn:
            exists = conn.execute(
                "SELECT 1 FROM procedural_playbooks WHERE domain_tag = ? AND version = ?",
                (domain_tag, target_version),
            ).fetchone()
            if not exists:
                return False
            conn.execute(
                "UPDATE procedural_playbooks SET is_active = 0 WHERE domain_tag = ?",
                (domain_tag,),
            )
            conn.execute(
                "UPDATE procedural_playbooks SET is_active = 1 WHERE domain_tag = ? AND version = ?",
                (domain_tag, target_version),
            )
        return True