from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
from typing import Any, Iterator, Optional

from backend.knowledge_graph.nlp.citation_extractor import extract_citations


CC_BY_4_ATTRIBUTION = (
    "Vaquill AI / Open India Law (CC BY 4.0); primary legal text sourced from official "
    "Indian government repositories (India Code, Supreme Court of India, High Courts, Tribunals)."
)

_RE_YEAR_IN_TEXT = re.compile(r"\b(19[5-9]\d|20[0-2]\d)\b")


@dataclass
class RawLegalRecord:
    """Normalized record consumed by LegalCase AI's Knowledge Graph builder."""

    doc_id: str
    source_type: str  # "STATUTE" | "REGULATION" | "JUDGMENT" | "TRIBUNAL"
    title_en: str
    text: str
    court: Optional[str] = None
    jurisdiction: Optional[str] = None
    year: Optional[int] = None
    citation: Optional[str] = None
    act_id: Optional[str] = None
    chapter: Optional[str] = None
    section_number: Optional[str] = None
    section_title: Optional[str] = None
    judges: list[str] = field(default_factory=list)
    acts_referenced: list[str] = field(default_factory=list)
    cases_cited: list[str] = field(default_factory=list)
    source_url: Optional[str] = None
    pdf_url: Optional[str] = None
    mirror_url: Optional[str] = None
    source_publisher: Optional[str] = None
    content_mode: str = "FULL_TEXT"  # "FULL_TEXT" | "METADATA_ONLY"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sanitize_id_token(value: Any, default: str = "unknown") -> str:
    if value is None:
        return default
    cleaned = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(value).strip()).strip("_").lower()
    return cleaned or default


def _coerce_str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if v is not None and str(v).strip()]
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return []
        if raw.startswith("[") and raw.endswith("]"):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(v).strip() for v in parsed if str(v).strip()]
            except json.JSONDecodeError:
                pass
        return [part.strip() for part in re.split(r"[;|]", raw) if part.strip()]
    return [str(value).strip()]


def _validate_year(
    raw_year: Any,
    fallback_text: str = "",
    min_year: int = 1800,
    max_year: int = 2026,
) -> Optional[int]:
    if raw_year is not None:
        try:
            yr = int(str(raw_year).strip()[:4])
            if min_year <= yr <= max_year:
                return yr
        except (ValueError, TypeError):
            pass
    if fallback_text:
        match = _RE_YEAR_IN_TEXT.search(fallback_text[:800])
        if match:
            yr = int(match.group(1))
            if min_year <= yr <= max_year:
                return yr
    return None


class OpenIndiaLawLoader:
    """Streaming loader adapting vaquill/open-india-law schemas into RawLegalRecord."""

    HF_REPO_ID = "vaquill/open-india-law"

    def __init__(self, include_synthetic_header_text: bool = False) -> None:
        self.include_synthetic_header_text = include_synthetic_header_text

    def _pick_text(self, row: dict[str, Any]) -> str:
        if not self.include_synthetic_header_text and row.get("text_original"):
            return str(row["text_original"]).strip()
        return str(
            row.get("text") or row.get("text_original") or row.get("content") or ""
        ).strip()

    def parse_legislation_record(
        self,
        row: dict[str, Any],
        part_index: int = 0,
        is_regulation: bool = False,
    ) -> RawLegalRecord:
        act_id = str(row.get("act_id") or row.get("instrument_id") or "unknown_act").strip()
        act_title = str(
            row.get("title") or row.get("act_title") or row.get("act_name") or act_id
        ).strip()
        sec_num = str(
            row.get("section_number") or row.get("section") or row.get("rule_number") or "0"
        ).strip()
        sec_title = str(row.get("section_title") or row.get("heading") or "").strip() or None
        chapter = str(row.get("chapter") or row.get("part") or "").strip() or None
        jurisdiction = str(
            row.get("state") or row.get("jurisdiction") or row.get("regulator") or "central"
        ).strip()
        text = self._pick_text(row)
        year = _validate_year(
            row.get("year") or row.get("enactment_year"), act_title, min_year=1800
        )

        prefix = "regulation" if is_regulation else "statute"
        doc_id = (
            f"{prefix}:{_sanitize_id_token(act_id)}"
            f"_sec_{_sanitize_id_token(sec_num, '0')}_p{part_index}"
        )

        display_title = f"{act_title} — Section {sec_num}" if sec_num != "0" else act_title
        if sec_title:
            display_title = f"{display_title}: {sec_title}"

        source_url = (row.get("source_url") or "").strip() or None
        pdf_url = (row.get("source_pdf_url") or row.get("pdf_url") or "").strip() or None
        mirror_url = (row.get("mirror_url") or "").strip() or None
        publisher = (row.get("source_publisher") or "India Code / Official Gazette").strip()

        return RawLegalRecord(
            doc_id=doc_id,
            source_type="REGULATION" if is_regulation else "STATUTE",
            title_en=display_title,
            text=text,
            court=None,
            jurisdiction=jurisdiction,
            year=year,
            citation=f"{act_title}, s. {sec_num}" if sec_num != "0" else act_title,
            act_id=act_id,
            chapter=chapter,
            section_number=sec_num,
            section_title=sec_title,
            source_url=source_url,
            pdf_url=pdf_url,
            mirror_url=mirror_url,
            source_publisher=publisher,
            content_mode="FULL_TEXT" if text else "METADATA_ONLY",
            metadata={
                "license": "CC-BY-4.0",
                "attribution": CC_BY_4_ATTRIBUTION,
                "part_index": part_index,
                "in_force": row.get("in_force", row.get("status")),
                "act_title": act_title,
            },
        )

    def parse_judgment_chunk(self, row: dict[str, Any]) -> RawLegalRecord:
        chunk_id = str(row.get("chunk_id") or row.get("id") or "").strip()
        case_id = str(
            row.get("case_id") or row.get("judgment_id") or chunk_id or "unknown_case"
        ).strip()
        if not chunk_id:
            chunk_idx = int(row.get("chunk_index", 0) or 0)
            chunk_id = f"{case_id}_{chunk_idx:03d}"

        title = str(
            row.get("title") or row.get("case_title") or row.get("parties") or case_id
        ).strip()
        court = str(row.get("court") or row.get("court_name") or "Indian Court").strip()
        court_type = str(
            row.get("court_type")
            or ("supreme_court" if "supreme" in court.lower() else "high_court")
        ).strip()
        text = self._pick_text(row)

        raw_citation = (
            row.get("citation") or row.get("neutral_citation") or ""
        ).strip() or None
        extracted = extract_citations(f"{title}\n{text[:1000]}")
        resolved_citation = raw_citation or (
            extracted[0].canonical_citation if extracted else None
        )

        year = _validate_year(
            row.get("year") or row.get("decision_year") or row.get("decision_date"),
            fallback_text=f"{resolved_citation or ''} {text[:500]}",
            min_year=1947,
        )

        judges = _coerce_str_list(
            row.get("judges") or row.get("coram") or row.get("bench")
        )
        acts_ref = _coerce_str_list(
            row.get("acts_referenced") or row.get("statutes_cited")
        )
        explicit_cases = _coerce_str_list(
            row.get("cases_cited") or row.get("precedents_cited")
        )
        extracted_cites = [
            c.canonical_citation
            for c in extracted
            if c.canonical_citation != resolved_citation
        ]
        cases_cited = list(dict.fromkeys([*explicit_cases, *extracted_cites]))

        section_type = str(row.get("section_type") or "BODY").strip()
        try:
            section_priority = int(row.get("section_priority", 50))
        except (ValueError, TypeError):
            section_priority = 50

        doc_id = f"judgment:{_sanitize_id_token(chunk_id)}"
        source_url = (row.get("source_url") or "").strip() or None
        pdf_url = (
            row.get("source_pdf_url") or row.get("pdf_url") or row.get("s3_url") or ""
        ).strip() or None
        mirror_url = (row.get("mirror_url") or "").strip() or None
        publisher = (row.get("source_publisher") or court).strip()

        return RawLegalRecord(
            doc_id=doc_id,
            source_type="JUDGMENT",
            title_en=title,
            text=text,
            court=court,
            jurisdiction="India",
            year=year,
            citation=resolved_citation,
            judges=judges,
            acts_referenced=acts_ref,
            cases_cited=cases_cited,
            source_url=source_url,
            pdf_url=pdf_url,
            mirror_url=mirror_url,
            source_publisher=publisher,
            content_mode="FULL_TEXT" if text else "METADATA_ONLY",
            metadata={
                "license": "CC-BY-4.0",
                "attribution": CC_BY_4_ATTRIBUTION,
                "case_id": case_id,
                "chunk_id": chunk_id,
                "court_type": court_type,
                "section_type": section_type,
                "section_priority": section_priority,
                "decision_date": row.get("decision_date"),
            },
        )

    def parse_tribunal_record(self, row: dict[str, Any]) -> RawLegalRecord:
        forum = str(
            row.get("forum") or row.get("tribunal") or row.get("court") or "TRIBUNAL"
        ).strip()
        bench = str(row.get("bench") or "").strip() or None
        case_no = str(
            row.get("case_number") or row.get("registration_no") or row.get("id") or "unknown"
        ).strip()
        title = str(row.get("title") or row.get("parties") or f"{forum} {case_no}").strip()
        decision_date = str(
            row.get("decision_date") or row.get("order_date") or ""
        ).strip() or None
        year = _validate_year(
            row.get("year") or decision_date, fallback_text=case_no, min_year=1950
        )
        text = self._pick_text(row)

        doc_id = f"tribunal:{_sanitize_id_token(forum)}_{_sanitize_id_token(case_no)}"
        source_url = (row.get("source_url") or "").strip() or None
        pdf_url = (
            row.get("source_pdf_url") or row.get("pdf_url") or ""
        ).strip() or None
        mirror_url = (row.get("mirror_url") or "").strip() or None

        return RawLegalRecord(
            doc_id=doc_id,
            source_type="TRIBUNAL",
            title_en=title,
            text=text,
            court=f"{forum} ({bench})" if bench else forum,
            jurisdiction="India",
            year=year,
            citation=case_no,
            judges=_coerce_str_list(row.get("members") or row.get("judges")),
            source_url=source_url,
            pdf_url=pdf_url,
            mirror_url=mirror_url,
            source_publisher=f"{forum} / Open India Law",
            content_mode="FULL_TEXT" if text else "METADATA_ONLY",
            metadata={
                "license": "CC-BY-4.0",
                "attribution": CC_BY_4_ATTRIBUTION,
                "forum": forum,
                "bench": bench,
                "case_number": case_no,
                "decision_date": decision_date,
                "is_reasoned_order": row.get("is_reasoned_order"),
            },
        )

    def parse_row(
        self,
        row: dict[str, Any],
        subset: str = "auto",
        part_counters: Optional[dict[tuple[str, str], int]] = None,
    ) -> RawLegalRecord:
        mode = subset.lower()
        if mode == "auto":
            if "act_id" in row or "section_number" in row or "instrument_id" in row:
                mode = "regulations" if "regulator" in row else "legislation"
            elif "forum" in row or "tribunal" in row:
                mode = "tribunals"
            else:
                mode = "judgments"

        if mode in {"legislation", "central_acts", "state_acts", "regulations", "regulators"}:
            act_key = str(row.get("act_id") or row.get("instrument_id") or "unknown")
            sec_key = str(row.get("section_number") or row.get("section") or "0")
            part_idx = 0
            if part_counters is not None:
                part_idx = part_counters[(act_key, sec_key)]
                part_counters[(act_key, sec_key)] += 1
            return self.parse_legislation_record(
                row,
                part_index=part_idx,
                is_regulation=mode in {"regulations", "regulators"},
            )
        if mode == "tribunals":
            return self.parse_tribunal_record(row)
        return self.parse_judgment_chunk(row)

    def iter_jsonl(
        self,
        file_path: str | Path,
        subset: str = "auto",
        limit: Optional[int] = None,
    ) -> Iterator[RawLegalRecord]:
        part_counters: dict[tuple[str, str], int] = defaultdict(int)
        count = 0
        with Path(file_path).open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                yield self.parse_row(row, subset=subset, part_counters=part_counters)
                count += 1
                if limit is not None and count >= limit:
                    break

    def iter_parquet(
        self,
        file_path: str | Path,
        subset: str = "auto",
        batch_size: int = 500,
        limit: Optional[int] = None,
    ) -> Iterator[RawLegalRecord]:
        import pyarrow.parquet as pq

        part_counters: dict[tuple[str, str], int] = defaultdict(int)
        count = 0
        pf = pq.ParquetFile(str(file_path))
        for batch in pf.iter_batches(batch_size=batch_size):
            for row in batch.to_pylist():
                yield self.parse_row(row, subset=subset, part_counters=part_counters)
                count += 1
                if limit is not None and count >= limit:
                    return

    def iter_hf_file(
        self,
        filename: str,
        subset: str = "auto",
        batch_size: int = 500,
        limit: Optional[int] = None,
    ) -> Iterator[RawLegalRecord]:
        from dotenv import load_dotenv
        from huggingface_hub import hf_hub_download
        from huggingface_hub.utils import HfHubHTTPError

        project_root = Path(__file__).resolve().parents[3]
        load_dotenv(project_root / ".env")
        load_dotenv(project_root / "backend" / ".env")

        token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_API_KEY") or None
        os.environ["HF_HUB_OFFLINE"] = "0"
        try:
            import huggingface_hub.constants
            huggingface_hub.constants.HF_HUB_OFFLINE = False
        except ImportError:
            pass

        try:
            local_path = hf_hub_download(
                repo_id=self.HF_REPO_ID,
                filename=filename,
                repo_type="dataset",
                token=token,
            )
        except HfHubHTTPError as e:
            if e.response is not None and e.response.status_code == 401:
                raise RuntimeError(
                    f"Hf download failed: authentication required. Set HF_TOKEN or HUGGINGFACE_API_KEY in .env"
                ) from e
            elif e.response is not None and e.response.status_code == 404:
                raise FileNotFoundError(
                    f"Hf dataset file not found: {filename} in {self.HF_REPO_ID}"
                ) from e
            else:
                raise RuntimeError(f"HF download failed: {e}") from e
        except ImportError:
            raise RuntimeError("huggingface_hub not installed. Run: pip install huggingface_hub")
        except Exception as e:
            raise RuntimeError(f"Unexpected error during HF download: {e}") from e

        if local_path.endswith(".jsonl"):
            yield from self.iter_jsonl(local_path, subset=subset, limit=limit)
        else:
            yield from self.iter_parquet(
                local_path, subset=subset, batch_size=batch_size, limit=limit
            )