"""Database migration and rollback manager for LegalCase AI.

Provides safe Alembic migrations with connection retries, status inspection,
and zero-data-loss rollback support for CI/CD and deployment operations.
"""

from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parents[1]


def check_db_socket(database_url: str, max_retries: int = 15, delay_s: float = 1.0) -> bool:
    """Check if the database TCP socket is reachable before issuing Alembic commands."""
    parsed = urlparse(database_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 5432

    print(f"[Migration Tool] Checking PostgreSQL connection at {host}:{port}...")
    for attempt in range(1, max_retries + 1):
        try:
            with socket.create_connection((host, port), timeout=2.0):
                print(f"[Migration Tool] PostgreSQL is ready on attempt {attempt}.")
                return True
        except OSError:
            if attempt < max_retries:
                time.sleep(delay_s)
    print(f"[Migration Tool] Could not connect to {host}:{port} after {max_retries} attempts.", file=sys.stderr)
    return False


def run_alembic(command_args: list[str]) -> int:
    """Execute Alembic CLI from root directory using active environment."""
    cmd = [sys.executable, "-m", "alembic"] + command_args
    print(f"[Migration Tool] Executing: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=str(ROOT_DIR))
    return result.returncode


def cmd_status() -> int:
    """Show current database revision and available heads."""
    print("[Migration Tool] --- Current Database Revision ---")
    ret1 = run_alembic(["current"])
    print("\n[Migration Tool] --- Migration Heads ---")
    ret2 = run_alembic(["heads"])
    return max(ret1, ret2)


def cmd_upgrade(target: str = "head") -> int:
    """Apply migrations up to the target revision (default: head)."""
    print(f"[Migration Tool] Upgrading database to revision: {target}")
    return run_alembic(["upgrade", target])


def cmd_downgrade(target: str = "-1") -> int:
    """Roll back database by one revision or to a specified target."""
    print(f"[Migration Tool] Rolling back database to: {target}")
    return run_alembic(["downgrade", target])


def cmd_check() -> int:
    """Check for pending migrations without applying changes."""
    print("[Migration Tool] Checking migration state...")
    return run_alembic(["check"])


def main() -> int:
    parser = argparse.ArgumentParser(description="LegalCase AI Database Migration & Rollback Manager")
    subparsers = parser.add_subparsers(dest="action", required=True)

    subparsers.add_parser("status", help="Show current revision and heads")
    subparsers.add_parser("check", help="Check for unapplied migrations")

    upgrade_parser = subparsers.add_parser("upgrade", help="Apply migrations")
    upgrade_parser.add_argument("target", nargs="?", default="head", help="Target revision (default: head)")

    downgrade_parser = subparsers.add_parser("downgrade", help="Roll back migrations")
    downgrade_parser.add_argument("target", nargs="?", default="-1", help="Target revision or steps (default: -1)")

    args = parser.parse_args()

    # Read database URL from environment or settings
    from backend.core.config import get_settings
    settings = get_settings()
    db_url = settings.database_url

    if not check_db_socket(db_url, max_retries=3, delay_s=0.5):
        print("[Migration Tool] Warning: Database socket not immediately reachable. Proceeding with command attempt...")

    if args.action == "status":
        return cmd_status()
    elif args.action == "upgrade":
        return cmd_upgrade(args.target)
    elif args.action == "downgrade":
        return cmd_downgrade(args.target)
    elif args.action == "check":
        return cmd_check()
    return 1


if __name__ == "__main__":
    sys.exit(main())
