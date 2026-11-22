"""Open India Law Dataset Loader for Knowledge Graph Ingestion.

Parses authentic primary legal data from Vaquill-AI/open-india-law:
- Central and State Legislation provisions (down to individual sections)
- Supreme Court and 25 High Court judgment chunks
- Statutory Tribunals and Regulators decisions (CAT, ITAT, NCLT, NGT, SAT, etc.)
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Iterator, Optional

from backend.knowledge_graph.datasets.legal_corpus_loader import RawLegalRecord

logger = logging.getLogger(__name__)


class OpenIndiaLawLoader:
    """Streams and parses normalized records from Open India Law corpus."""

    def __init__(self, data_dir: Optional[Path | str] = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else Path("data/open_india_law")

    def parse_legislation_record(self, row: dict[str, Any]) -> RawLegalRecord:
        """Parse an enactment section provision record from Open India Law."""
        act_id = str(row.get("act_id", "act_unknown"))
        sec_num = str(row.get("section_number", "")).strip()
        sec_title = row.get("section_title") or ""
        act_title = row.get("title") or act_id

        doc_id = f"statute:{act_id.lower()}_sec_{sec_num.lower()}" if sec_num else f"statute:{act_id.lower()}"
        title_en = f"{act_title} - Section {sec_num}" if sec_num else act_title
        if sec_title:
            title_en += f" ({sec_title})"

        state = row.get("state", "central")
        authority = f"Legislature of India ({state.title()})" if state != "central" else "Parliament of India"

        year_val = row.get("year")
        try:
            year = int(year_val) if year_val is not None else 1950
        except (ValueError, TypeError):
            year = 1950

        metadata = {
            "act_id": act_id,
            "chapter": row.get("chapter"),
            "section_title": sec_title,
            "state": state,
            "act_status": row.get("act_status", "in_force"),
            "section_status": row.get("section_status", "in_force"),
            "amendment_count": row.get("amendment_count", 0),
            "source_url": row.get("source_url"),
            "source_publisher": row.get("source_publisher", "India Code"),
            "license": "CC BY 4.0",
        }

        return RawLegalRecord(
            doc_id=doc_id,
            title_en=title_en,
            title_hi=row.get("title_hi", ""),
            content_text=row.get("text", ""),
            source_type="STATUTE",
            language=row.get("language", "en"),
            year=year,
            court_or_authority=authority,
            act_code=act_id,
            section_number=sec_num,
            metadata=metadata,
        )

    def parse_judgment_chunk(self, row: dict[str, Any]) -> RawLegalRecord:
        """Parse a judicial decision or chunk record from Supreme/High Courts."""
        case_id = str(row.get("case_id", "case_unknown"))
        chunk_id = str(row.get("chunk_id", case_id))
        doc_id = f"judgment:{chunk_id.lower()}"

        court = row.get("court") or (
            "Supreme Court of India"
            if row.get("court_type") == "supreme_court"
            else "High Court of Judicature"
        )

        year_val = row.get("year")
        try:
            year = int(year_val) if year_val is not None else 2024
        except (ValueError, TypeError):
            year = 2024

        citation = row.get("citation")
        title_en = row.get("title") or f"{court} Decision ({year})"

        metadata = {
            "case_id": case_id,
            "chunk_index": row.get("chunk_index", 0),
            "total_chunks": row.get("total_chunks", 1),
            "court_type": row.get("court_type", "court"),
            "bench": row.get("bench"),
            "judges": row.get("judges", []),
            "disposition": row.get("disposition"),
            "acts_referenced": row.get("acts_referenced", []),
            "cases_cited": row.get("cases_cited", []),
            "source_url": row.get("pdf_url") or row.get("source_url"),
            "source_publisher": row.get("source_publisher", court),
            "license": "CC BY 4.0",
        }

        return RawLegalRecord(
            doc_id=doc_id,
            title_en=title_en,
            title_hi=row.get("title_hi", ""),
            content_text=row.get("text", row.get("text_original", "")),
            source_type="JUDGMENT",
            language=row.get("language_code", "en").lower(),
            year=year,
            court_or_authority=court,
            citation=citation,
            metadata=metadata,
        )

    def parse_tribunal_record(self, row: dict[str, Any], forum: str = "TRIBUNAL") -> RawLegalRecord:
        """Parse a tribunal/regulator matter order or reasoned decision."""
        case_id = str(row.get("case_id", "tribunal_unknown"))
        doc_id = f"tribunal:{case_id.lower()}"

        bench = row.get("bench") or ""
        court_authority = f"{forum} {bench}".strip() if bench else forum

        year_val = row.get("year")
        try:
            year = int(year_val) if year_val is not None else 2023
        except (ValueError, TypeError):
            year = 2023

        title_en = row.get("title") or f"{forum} Case {row.get('case_number', case_id)}"

        metadata = {
            "case_id": case_id,
            "case_number": row.get("case_number"),
            "forum": forum,
            "bench": bench,
            "judges": row.get("judges", []),
            "decision_date": row.get("decision_date"),
            "doc_type": row.get("doc_type", "order"),
            "is_judgment": row.get("is_judgment", False),
            "source_url": row.get("source_pdf_url") or row.get("source_url"),
            "source_publisher": forum,
            "license": "CC BY 4.0",
        }

        return RawLegalRecord(
            doc_id=doc_id,
            title_en=title_en,
            title_hi="",
            content_text=row.get("text", f"Order in {case_id} by {court_authority}"),
            source_type="TRIBUNAL",
            language="en",
            year=year,
            court_or_authority=court_authority,
            citation=row.get("citation"),
            metadata=metadata,
        )

    def stream_jsonl(self, file_path: Path | str) -> Iterator[dict[str, Any]]:
        """Stream JSON lines iteratively to maintain a minimal memory footprint."""
        path = Path(file_path)
        if not path.is_file():
            logger.warning("Dataset file %s does not exist", path)
            return

        with path.open("r", encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if stripped:
                    try:
                        yield json.loads(stripped)
                    except json.JSONDecodeError as err:
                        logger.debug("Skipping unparseable JSON line in %s: %s", path, err)
