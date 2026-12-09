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
from backend.knowledge_graph.batch_ingestor import BatchKnowledgeGraphIngestor
from backend.knowledge_graph.datasets.open_india_law_loader import (
    OpenIndiaLawLoader,
    RawLegalRecord,
)
from backend.legal_research.open_law_service import ingest_open_law_records_batch

# Ordered official Indian legal corpus subsets (English + Hindi) targeting 1,00,000+ documents
OFFICIAL_CORPUS_SHARDS: tuple[dict[str, Optional[str]], ...] = (
    {"subset": "supreme_court", "court": None, "state": None, "regulator": None},
    {"subset": "central_acts", "court": None, "state": None, "regulator": None},
    {"subset": "high_courts", "court": "delhi", "state": None, "regulator": None},
    {"subset": "high_courts", "court": "bombay", "state": None, "regulator": None},
    {"subset": "high_courts", "court": "allahabad", "state": None, "regulator": None},
    {"subset": "high_courts", "court": "madhya-pradesh", "state": None, "regulator": None},
    {"subset": "high_courts", "court": "madras", "state": None, "regulator": None},
    {"subset": "high_courts", "court": "calcutta", "state": None, "regulator": None},
    {"subset": "high_courts", "court": "karnataka", "state": None, "regulator": None},
    {"subset": "high_courts", "court": "rajasthan", "state": None, "regulator": None},
    {"subset": "high_courts", "court": "patna", "state": None, "regulator": None},
    {"subset": "state_acts", "court": None, "state": "uttar-pradesh", "regulator": None},
    {"subset": "state_acts", "court": None, "state": "madhya-pradesh", "regulator": None},
    {"subset": "state_acts", "court": None, "state": "maharashtra", "regulator": None},
    {"subset": "tribunals", "court": "nclt", "state": None, "regulator": None},
    {"subset": "tribunals", "court": "itat", "state": None, "regulator": None},
    {"subset": "regulators", "court": None, "state": None, "regulator": "sebi"},
    {"subset": "regulators", "court": None, "state": None, "regulator": "rbi"},
)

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


async def _flush_batch(
    batch: list[RawLegalRecord],
    *,
    ingestor: BatchKnowledgeGraphIngestor,
    session_factory: Any,
    dry_run: bool,
) -> tuple[int, int, str]:
    if dry_run:
        logger.info(
            "[DRY-RUN] Validated batch of %d records (sample doc_id=%s, citation=%s)",
            len(batch),
            batch[0].doc_id,
            batch[0].citation,
        )
        return len(batch), 0, "dry_run"
    stats = await ingestor.ingest_open_law_records(
        batch,
        session_factory=session_factory,
        fallback_to_supabase=True,
        mirror_to_supabase=True,
    )
    return int(stats.get("upserted", 0)), int(stats.get("duplicates_skipped", 0)), str(stats.get("backend", "unknown"))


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
) -> dict[str, Any]:
    loader = OpenIndiaLawLoader()
    ingestor = BatchKnowledgeGraphIngestor()
    session_factory = None if dry_run else _get_session_factory()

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
    last_backend = "none"
    batch: list[RawLegalRecord] = []

    for record in stream:
        total_seen += 1
        batch.append(record)
        if len(batch) >= batch_size:
            up, sk, last_backend = await _flush_batch(
                batch, ingestor=ingestor, session_factory=session_factory, dry_run=dry_run
            )
            total_upserted += up
            total_skipped += sk
            batch.clear()

    if batch:
        up, sk, last_backend = await _flush_batch(
            batch, ingestor=ingestor, session_factory=session_factory, dry_run=dry_run
        )
        total_upserted += up
        total_skipped += sk

    return {
        "seen": total_seen,
        "upserted": total_upserted,
        "duplicates_skipped": total_skipped,
        "backend": last_backend,
    }


async def run_100k_bilingual_ingestion(
    *,
    target_count: int = 100_000,
    batch_size: int = 500,
    dry_run: bool = False,
    cases_only: bool = False,
) -> dict[str, Any]:
    """Stream bilingual official legal records to Neo4j and the searchable catalog."""
    remaining = max(1, target_count)
    totals = {"target": target_count, "seen": 0, "upserted": 0, "duplicates_skipped": 0, "backends": set()}
    shards = (
        shard for shard in OFFICIAL_CORPUS_SHARDS
        if not cases_only or shard["subset"] in {"supreme_court", "high_courts", "tribunals"}
    )
    for shard in shards:
        if remaining <= 0:
            break
        try:
            res = await run_ingestion(
                subset=shard["subset"] or "supreme_court",
                court=shard["court"],
                state=shard["state"],
                regulator=shard["regulator"],
                limit=remaining,
                batch_size=batch_size,
                dry_run=dry_run,
            )
            totals["seen"] += res["seen"]
            totals["upserted"] += res["upserted"]
            totals["duplicates_skipped"] += res["duplicates_skipped"]
            totals["backends"].add(res["backend"])
            remaining -= res["seen"]
        except Exception as exc:
            logger.warning("Skipping shard %s due to upstream/source error: %s", shard, exc)
    totals["backends"] = sorted(totals["backends"])
    return totals


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stream up to 1,00,000 Hindi & English official Indian legal documents (Neo4j -> Supabase fallback)."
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
    parser.add_argument("--all-official", action="store_true", help="Stream across official Indian shards up to --target-count")
    parser.add_argument("--cases-only", action="store_true", help="Exclude statutes and regulations when used with --all-official")
    parser.add_argument("--target-count", type=int, default=100_000, help="Target record count for --all-official (default: 100000)")
    parser.add_argument("--source-file", help="Optional local .parquet or .jsonl file path")
    parser.add_argument("--court", help="High Court or Tribunal name (e.g., madhya_pradesh, delhi, nclt)")
    parser.add_argument("--state", help="State code/name for state_acts (e.g., madhya_pradesh)")
    parser.add_argument("--regulator", help="Regulator name for regulators (e.g., sebi, rbi)")
    parser.add_argument("--limit", type=int, default=None, help="Max records to ingest")
    parser.add_argument("--batch-size", type=int, default=500, help="Streaming batch size")
    parser.add_argument("--dry-run", action="store_true", help="Validate records without DB writes")

    args = parser.parse_args()
    if args.all_official:
        summary = asyncio.run(
            run_100k_bilingual_ingestion(
                target_count=args.target_count,
                batch_size=args.batch_size,
                dry_run=args.dry_run,
                cases_only=args.cases_only,
            )
        )
    else:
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
