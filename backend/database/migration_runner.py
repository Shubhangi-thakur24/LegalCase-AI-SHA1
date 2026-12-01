"""Safe database migration runner for LegalCase AI.

Ensures that all Alembic migrations are applied up to head before the
application starts serving traffic or running seeders.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from alembic import command
from alembic.config import Config

logger = logging.getLogger(__name__)


def get_alembic_config() -> Config:
    """Locate alembic.ini from workspace root or backend directory."""
    root_dir = Path(__file__).resolve().parents[2]
    candidate_paths = [
        root_dir / "alembic.ini",
        root_dir / "backend" / "alembic.ini",
        Path("alembic.ini"),
    ]

    config_path = next((p for p in candidate_paths if p.is_file()), None)
    if not config_path:
        raise FileNotFoundError(f"Could not find alembic.ini in candidates: {candidate_paths}")

    cfg = Config(str(config_path))
    # Ensure script_location points to backend/alembic
    backend_alembic = root_dir / "backend" / "alembic"
    if backend_alembic.is_dir():
        cfg.set_main_option("script_location", str(backend_alembic))

    return cfg


def run_database_migrations() -> None:
    """Execute 'alembic upgrade head' in a safe, transactional manner."""
    try:
        cfg = get_alembic_config()
        logger.info("Verifying database schema against Alembic migration head...")
        command.upgrade(cfg, "head")
        logger.info("Database schema is fully up to date.")
    except Exception as exc:
        logger.error("Database migration check encountered an error: %s", exc)
        raise
