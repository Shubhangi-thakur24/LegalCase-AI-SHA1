from __future__ import annotations

import ast
from pathlib import Path
from unittest.mock import MagicMock

from alembic import context as alembic_context
from sqlalchemy import create_engine, text

from backend.database import resilience


def _load_do_run_migrations():
    """Extract do_run_migrations from backend/alembic/env.py without executing module-level alembic code."""
    src = Path("backend/alembic/env.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn_node = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "do_run_migrations"
    )
    module = ast.Module(body=[fn_node], type_ignores=[])
    ns: dict = {"text": text, "context": alembic_context, "target_metadata": None}
    exec(compile(module, "backend/alembic/env.py", "exec"), ns)
    return ns["do_run_migrations"]


def test_do_run_migrations_commits_after_postgresql_advisory_lock(tmp_path, monkeypatch):
    """Advisory lock execution starts a SQLAlchemy 2.0 autobegin txn; migrations must still commit."""
    db_file = tmp_path / "mig_test.db"
    engine = create_engine(f"sqlite:///{db_file}")
    with engine.begin() as setup_conn:
        setup_conn.execute(text("CREATE TABLE mig_verified (id INTEGER PRIMARY KEY)"))

    do_run_migrations = _load_do_run_migrations()

    class _FakeBeginTx:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(alembic_context, "configure", MagicMock())
    monkeypatch.setattr(alembic_context, "begin_transaction", lambda: _FakeBeginTx())

    with engine.connect() as conn:
        orig_execute = conn.execute
        monkeypatch.setattr(conn.dialect, "name", "postgresql")

        def fake_execute(stmt, *args, **kwargs):
            sql = str(stmt)
            if "pg_advisory_lock" in sql or "pg_advisory_unlock" in sql:
                return orig_execute(text("SELECT 1"))
            return orig_execute(stmt, *args, **kwargs)

        monkeypatch.setattr(conn, "execute", fake_execute)
        monkeypatch.setattr(
            alembic_context,
            "run_migrations",
            lambda: conn.execute(text("INSERT INTO mig_verified (id) VALUES (42)")),
        )
        do_run_migrations(conn)

    # Verify in a fresh connection that the DML executed inside run_migrations() was committed.
    with engine.connect() as verify_conn:
        row = verify_conn.execute(text("SELECT id FROM mig_verified WHERE id = 42")).fetchone()
        assert row is not None, "Migration transaction was rolled back instead of committed!"
    engine.dispose()


def test_resilience_waits_for_postgres_readiness_not_just_tcp_port(monkeypatch):
    """ensure_database_running must not return True if TCP is open but pg_isready reports starting up."""
    monkeypatch.setattr(resilience, "check_postgres_socket", lambda host="127.0.0.1", port=5432, timeout=0.4: True)
    monkeypatch.setattr(resilience, "check_postgres_ready", lambda host="127.0.0.1", port=5432, timeout=0.5: False)
    assert resilience.ensure_database_running(host="127.0.0.1", port=5432, max_wait_seconds=0.1) is False
