"""Self-learning episodic and versioned procedural memory for Khoj."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_PRIVATE_PATTERN = re.compile(
    r"\b(?:FIR|Case\s*No|CR\.?\s*No|v\.|vs\.|@|\d{10})\b",
    re.IGNORECASE,
)

DEFAULT_PLAYBOOK_TEMPLATES: dict[str, str] = {
    "supreme_court": "{issue} Supreme Court of India",
    "high_court": "{issue} High Court India",
    "new_codes_2024_2026": "{issue} BNS BNSS BSA 2024 2025 2026",
    "bare_act": "{issue} bare act section India",
}

DEFAULT_SOURCE_WEIGHTS: dict[str, float] = {
    "indiankanoon.org": 1.0,
    "indiacode.nic.in": 1.0,
    "sci.gov.in": 1.1,
}


def scrub_shared_template(template: str) -> str:
    """Reject templates lacking `{issue}` or containing case-private identifiers."""
    cleaned = (template or "").strip()
    if not cleaned or "{issue}" not in cleaned:
        return ""
    if _PRIVATE_PATTERN.search(cleaned):
        return ""
    return cleaned[:160]


class ResearchLearningStore:
    """Three-tier memory: verified public URLs, scoped trajectories, versioned playbooks."""

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        allowed_root: str | Path | None = None,
        min_samples_for_promotion: int = 3,
    ) -> None:
        self._min_samples = max(1, min_samples_for_promotion)
        self._memory_conn: sqlite3.Connection | None = None

        if str(db_path) == ":memory:":
            self._db_path: str | Path = ":memory:"
            self._memory_conn = sqlite3.connect(":memory:")
            self._memory_conn.row_factory = sqlite3.Row
        else:
            target = Path(db_path).resolve()
            if allowed_root is not None:
                root = Path(allowed_root).resolve()
                if root not in target.parents and target != root:
                    raise ValueError(
                        f"Storage containment violation: {target} outside {root}"
                    )
            target.parent.mkdir(parents=True, exist_ok=True)
            self._db_path = target

        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_conn is not None:
            return self._memory_conn
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS research_trajectories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    domain_tag TEXT NOT NULL,
                    query_hash TEXT NOT NULL,
                    attempt_num INTEGER NOT NULL,
                    outcome TEXT NOT NULL,
                    critique_codes_json TEXT NOT NULL,
                    evidence_count INTEGER NOT NULL,
                    citation_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    signal_value REAL NOT NULL,
                    reason_code TEXT NOT NULL,
                    domain_tag TEXT NOT NULL,
                    source_domain TEXT NOT NULL,
                    suggested_template TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS overruled_authorities (
                    url TEXT PRIMARY KEY,
                    marked_at TEXT NOT NULL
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
            conn.commit()
        finally:
            if self._memory_conn is None:
                conn.close()

    def is_overruled(self, url: str) -> bool:
        if not url:
            return False
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT 1 FROM overruled_authorities WHERE url = ?",
                (url.strip(),),
            ).fetchone()
            return row is not None
        finally:
            if self._memory_conn is None:
                conn.close()

    def mark_overruled(self, url: str) -> None:
        cleaned = (url or "").strip()
        if not cleaned:
            return
        now = datetime.now(timezone.utc).isoformat()
        conn = self._connect()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO overruled_authorities (url, marked_at) VALUES (?, ?)",
                (cleaned, now),
            )
            conn.commit()
        finally:
            if self._memory_conn is None:
                conn.close()

    def log_trajectory(
        self,
        *,
        trace_id: str,
        case_id: str,
        domain_tag: str,
        query: str,
        attempt_num: int,
        outcome: str,
        critique_codes: list[str],
        evidence_count: int,
        citation_count: int,
    ) -> None:
        query_hash = hashlib.sha256(query.encode("utf-8")).hexdigest()[:16]
        now = datetime.now(timezone.utc).isoformat()
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO research_trajectories (
                    trace_id, case_id, domain_tag, query_hash, attempt_num,
                    outcome, critique_codes_json, evidence_count,
                    citation_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    case_id,
                    domain_tag,
                    query_hash,
                    attempt_num,
                    outcome,
                    json.dumps(critique_codes),
                    evidence_count,
                    citation_count,
                    now,
                ),
            )
            conn.commit()
        finally:
            if self._memory_conn is None:
                conn.close()

    def get_active_playbook(self, domain_tag: str) -> dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT version, query_templates_json, source_weights_json, notes
                FROM procedural_playbooks
                WHERE domain_tag = ? AND is_active = 1
                ORDER BY version DESC LIMIT 1
                """,
                (domain_tag,),
            ).fetchone()
        finally:
            if self._memory_conn is None:
                conn.close()

        if not row:
            return {
                "version": 0,
                "query_templates": dict(DEFAULT_PLAYBOOK_TEMPLATES),
                "source_weights": dict(DEFAULT_SOURCE_WEIGHTS),
                "notes": "default_baseline",
            }

        return {
            "version": int(row["version"]),
            "query_templates": json.loads(row["query_templates_json"]),
            "source_weights": json.loads(row["source_weights_json"]),
            "notes": row["notes"],
        }

    def record_feedback(
        self,
        *,
        trace_id: str,
        case_id: str,
        source_type: str,
        signal_value: float,
        reason_code: str,
        domain_tag: str = "general_india_law",
        source_domain: str = "",
        suggested_template: str = "",
        overruled_url: str = "",
    ) -> dict[str, Any]:
        clamped = max(-1.0, min(1.0, float(signal_value)))
        safe_template = scrub_shared_template(suggested_template)
        now = datetime.now(timezone.utc).isoformat()

        if overruled_url:
            self.mark_overruled(overruled_url)

        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO feedback_events (
                    trace_id, case_id, source_type, signal_value, reason_code,
                    domain_tag, source_domain, suggested_template, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    case_id,
                    source_type,
                    clamped,
                    reason_code,
                    domain_tag,
                    source_domain,
                    safe_template,
                    now,
                ),
            )
            aggregates = conn.execute(
                """
                SELECT source_domain, COUNT(*) AS cnt, AVG(signal_value) AS avg_signal
                FROM feedback_events
                WHERE domain_tag = ? AND source_domain != ''
                GROUP BY source_domain
                """,
                (domain_tag,),
            ).fetchall()
            conn.commit()
        finally:
            if self._memory_conn is None:
                conn.close()

        promoted_version = self._maybe_promote(
            domain_tag=domain_tag,
            aggregates=[dict(r) for r in aggregates],
            safe_template=safe_template,
            reason_code=reason_code,
        )
        return {
            "domain_tag": domain_tag,
            "template_accepted": bool(safe_template),
            "promoted_version": promoted_version,
        }

    def _maybe_promote(
        self,
        *,
        domain_tag: str,
        aggregates: list[dict[str, Any]],
        safe_template: str,
        reason_code: str,
    ) -> int | None:
        eligible = [r for r in aggregates if int(r["cnt"]) >= self._min_samples]
        if not eligible and not safe_template:
            return None

        active = self.get_active_playbook(domain_tag)
        new_weights = dict(active["source_weights"])
        changed = False

        for row in eligible:
            domain = str(row["source_domain"])
            avg_signal = float(row["avg_signal"])
            updated = round(max(0.1, min(2.0, 1.0 + avg_signal * 0.5)), 3)
            if abs(new_weights.get(domain, 1.0) - updated) >= 0.05:
                new_weights[domain] = updated
                changed = True

        new_templates = dict(active["query_templates"])
        if safe_template and safe_template not in new_templates.values():
            new_templates[f"learned_{len(new_templates) + 1}"] = safe_template
            changed = True

        if not changed:
            return None

        return self.promote_playbook(
            domain_tag=domain_tag,
            query_templates=new_templates,
            source_weights=new_weights,
            notes=f"auto_promoted:{reason_code}",
        )

    def promote_playbook(
        self,
        *,
        domain_tag: str,
        query_templates: dict[str, str],
        source_weights: dict[str, float],
        notes: str,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        conn = self._connect()
        try:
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
                    now,
                ),
            )
            conn.commit()
            return next_version
        finally:
            if self._memory_conn is None:
                conn.close()

    def rollback_playbook(self, domain_tag: str, target_version: int) -> bool:
        conn = self._connect()
        try:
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
            conn.commit()
            return True
        finally:
            if self._memory_conn is None:
                conn.close()