from __future__ import annotations

import argparse
import asyncio
import logging
import os
from pathlib import Path
import re
import sys
from typing import Optional

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT / "backend" / ".env")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.ext.asyncio import async_sessionmaker
import backend.database.session as _db_session


def _get_session_factory():
    for attr in (
        "async_session_factory",
        "AsyncSessionLocal",
        "async_session_maker",
        "async_session",
        "SessionLocal",
    ):
        factory = getattr(_db_session, attr, None)
        if callable(factory):
            return factory
    engine = getattr(_db_session, "engine", None) or getattr(_db_session, "async_engine", None)
    if engine is not None:
        return async_sessionmaker(engine, expire_on_commit=False)
    raise ImportError("Could not locate an async session factory or engine in backend.database.session")
from backend.knowledge_graph.datasets.open_india_law_loader import (
    OpenIndiaLawLoader,
    RawLegalRecord,
)
from backend.legal_research.open_law_service import ingest_open_law_records_batch

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingest_open_india_law")


def resolve_hf_dataset_filename(
    subset: str,
    *,
    court: Optional[str] = None,
    state: Optional[str] = None,
    regulator: Optional[str] = None,
) -> str:
    sub = subset.strip().lower()
    if sub == "central_acts":
        return "in_central_legislation.parquet"
    if sub == "state_acts":
        st = (state or "madhya-pradesh").strip().lower().replace("_", "-")
        return f"in_{st}_legislation.parquet"
    if sub == "regulators":
        reg = (regulator or "sebi").strip().lower().replace("_", "-")
        return f"in_{reg}_regulations.parquet"
    if sub == "supreme_court":
        return "in_supreme-court_judgments.parquet"
    if sub == "high_courts":
        ct = (court or "madhya-pradesh").strip().lower().replace("_", "-")
        return f"in_{ct}_judgments.parquet"
    if sub == "tribunals":
        forum = (court or "nclt").strip().lower().replace("_", "-")
        return f"in_{forum}_cases.parquet"
    raise ValueError(f"Unsupported subset: {subset!r}")


async def run_ingestion(
    *,
    subset: str,
    source_file: Optional[str] = None,
    court: Optional[str] = None,
    state: Optional[str] = None,
    regulator: Optional[str] = None,
    limit: Optional[int] = None,
    batch_size: int = 500,
    dry_run: bool = False,
) -> dict[str, int]:
    loader = OpenIndiaLawLoader()

    if source_file:
        path = Path(source_file)
        if not path.exists():
            raise FileNotFoundError(f"Local source file not found: {source_file}")
        if path.suffix.lower() == ".jsonl":
            stream = loader.iter_jsonl(path, subset=subset, limit=limit)
        else:
            stream = loader.iter_parquet(
                path, subset=subset, batch_size=batch_size, limit=limit
            )
    else:
        hf_filename = resolve_hf_dataset_filename(
            subset, court=court, state=state, regulator=regulator
        )
        os.environ["HF_HUB_OFFLINE"] = "0"
        try:
            import huggingface_hub.constants
            huggingface_hub.constants.HF_HUB_OFFLINE = False
        except ImportError:
            pass
        logger.info("Streaming %s from Hugging Face vaquill/open-india-law", hf_filename)
        stream = loader.iter_hf_file(
            hf_filename, subset=subset, batch_size=batch_size, limit=limit
        )

    total_seen = 0
    total_upserted = 0
    total_skipped = 0
    batch: list[RawLegalRecord] = []

    for record in stream:
        total_seen += 1
        batch.append(record)
        if len(batch) >= batch_size:
            if dry_run:
                logger.info(
                    "[DRY-RUN] Validated batch of %d records (sample doc_id=%s, citation=%s)",
                    len(batch),
                    batch[0].doc_id,
                    batch[0].citation,
                )
                total_upserted += len(batch)
            else:
                async with _get_session_factory()() as session:
                    stats = await ingest_open_law_records_batch(session, batch)
                    total_upserted += stats["upserted"]
                    total_skipped += stats["duplicates_skipped"]
            batch.clear()

    if batch:
        if dry_run:
            logger.info(
                "[DRY-RUN] Validated final batch of %d records (sample doc_id=%s, citation=%s)",
                len(batch),
                batch[0].doc_id,
                batch[0].citation,
            )
            total_upserted += len(batch)
        else:
            async with _get_session_factory()() as session:
                stats = await ingest_open_law_records_batch(session, batch)
                total_upserted += stats["upserted"]
                total_skipped += stats["duplicates_skipped"]

    return {
        "seen": total_seen,
        "upserted": total_upserted,
        "duplicates_skipped": total_skipped,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stream Open India Law provisions, judgments, and tribunal records into Legal Library."
    )
    parser.add_argument(
        "--subset",
        default="central_acts",
        choices=[
            "central_acts",
            "state_acts",
            "regulators",
            "supreme_court",
            "high_courts",
            "tribunals",
        ],
    )
    parser.add_argument("--source-file", help="Optional local .parquet or .jsonl file path")
    parser.add_argument("--court", help="High Court or Tribunal name (e.g., madhya_pradesh, delhi, nclt)")
    parser.add_argument("--state", help="State code/name for state_acts (e.g., madhya_pradesh)")
    parser.add_argument("--regulator", help="Regulator name for regulators (e.g., sebi, rbi)")
    parser.add_argument("--limit", type=int, default=None, help="Max records to ingest")
    parser.add_argument("--batch-size", type=int, default=500, help="Streaming batch size")
    parser.add_argument("--dry-run", action="store_true", help="Validate records without DB writes")

    args = parser.parse_args()
    summary = asyncio.run(
        run_ingestion(
            subset=args.subset,
            source_file=args.source_file,
            court=args.court,
            state=args.state,
            regulator=args.regulator,
            limit=args.limit,
            batch_size=args.batch_size,
            dry_run=args.dry_run,
        )
    )
    logger.info("Ingestion complete: %s", summary)


if __name__ == "__main__":
    main()