from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import re
from typing import Any, Optional

from backend.legal_sources.adapters.base import (
    FetchedDocument,
    LegalSourceAdapter,
    SourceDocumentRef,
    safe_filename,
)
from backend.legal_sources.schemas import (
    ContentAccess,
    HealthStatus,
    LegalStatus,
    SearchFilters,
    SearchPage,
    SourceDescriptor,
    SourceDocumentContent,
    SourceDocumentDetail,
    SourceDocumentSummary,
    SourceHealth,
    SourceType,
)


from dotenv import load_dotenv

_project_root = Path(__file__).resolve().parents[3]
load_dotenv(_project_root / ".env")
load_dotenv(_project_root / "backend" / ".env")

OPEN_INDIA_LAW_CAVEAT = (
    "Primary text sourced via Open India Law (CC BY 4.0) from official government "
    "repositories. Verify statutory amendments and certified court copies against "
    "official gazettes or court registries before filing."
)

HF_PARTITION_MAP: dict[str, str] = {
    "central_acts": "hf://datasets/vaquill/open-india-law/in_central_legislation.parquet",
    "supreme_court": "hf://datasets/vaquill/open-india-law/in_supreme-court_judgments.parquet",
    "delhi": "hf://datasets/vaquill/open-india-law/in_delhi_judgments.parquet",
    "bombay": "hf://datasets/vaquill/open-india-law/in_bombay_judgments.parquet",
    "madhya_pradesh": "hf://datasets/vaquill/open-india-law/in_madhya-pradesh_judgments.parquet",
    "allahabad": "hf://datasets/vaquill/open-india-law/in_allahabad_judgments.parquet",
    "madras": "hf://datasets/vaquill/open-india-law/in_madras_judgments.parquet",
    "calcutta": "hf://datasets/vaquill/open-india-law/in_calcutta_judgments.parquet",
    "karnataka": "hf://datasets/vaquill/open-india-law/in_karnataka_judgments.parquet",
    "kerala": "hf://datasets/vaquill/open-india-law/in_kerala_judgments.parquet",
}


class OpenIndiaLawSourceAdapter(LegalSourceAdapter):
    """Adapter serving Open India Law (SC, 25 High Courts, Legislation & Tribunals)."""

    def __init__(
        self,
        descriptor: SourceDescriptor,
        *,
        enabled: bool = True,
        local_corpus_dir: Optional[str | Path] = None,
    ) -> None:
        super().__init__(descriptor)
        self.enabled = enabled
        self.local_corpus_dir = Path(
            local_corpus_dir or os.getenv("OPEN_INDIA_LAW_DIR", "data/open_india_law")
        )
        self._doc_cache: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _strip_open_prefix(source_document_id: str) -> str:
        raw = source_document_id.strip()
        if raw.startswith("open:"):
            try:
                ref = SourceDocumentRef.parse(raw)
                return ":".join(ref.parts)
            except ValueError:
                return raw[len("open:") :]
        return raw

    @staticmethod
    def _wrap_open_id(raw_id: str) -> str:
        return raw_id if raw_id.startswith("open:") else SourceDocumentRef.open(raw_id).to_identifier()

    def resolve_hf_partition(self, filters: Optional[SearchFilters] = None) -> str:
        """Select a single narrowed Parquet URI rather than scanning all 26 court files."""
        if filters:
            if filters.document_type == SourceType.REGULATION:
                if filters.subject:
                    reg = filters.subject.strip().lower().replace("_", "-")
                    return f"hf://datasets/vaquill/open-india-law/in_{reg}_regulations.parquet"
                return "hf://datasets/vaquill/open-india-law/in_sebi_regulations.parquet"

            if filters.court:
                c_key = filters.court.strip().lower().replace(" ", "-").replace("_", "-")
                for alias, uri in HF_PARTITION_MAP.items():
                    alias_norm = alias.replace("_", "-")
                    if alias_norm in c_key or c_key in alias_norm:
                        return uri
                return f"hf://datasets/vaquill/open-india-law/in_{c_key}_judgments.parquet"

            if filters.document_type in {SourceType.JUDGMENT, SourceType.COURT_ORDER}:
                return HF_PARTITION_MAP["supreme_court"]

            if filters.document_type == SourceType.LEGISLATION:
                return HF_PARTITION_MAP["central_acts"]

        return HF_PARTITION_MAP["central_acts"]

    def _search_local_files(
        self,
        query: str,
        *,
        filters: Optional[SearchFilters] = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        if not self.local_corpus_dir.exists():
            return []

        tokens = [t.lower() for t in re.findall(r"\w+", query) if len(t) > 1]
        matches: list[dict[str, Any]] = []

        for jsonl_file in sorted(self.local_corpus_dir.glob("*.jsonl")):
            with jsonl_file.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    row = json.loads(line)
                    haystack = (
                        f"{row.get('title', '')} {row.get('citation', '')} "
                        f"{row.get('text_original') or row.get('text', '')}"
                    ).lower()
                    if tokens and not all(tok in haystack for tok in tokens):
                        continue
                    if filters:
                        if filters.court and filters.court.lower() not in str(row.get("court", "")).lower():
                            continue
                        yr = row.get("year")
                        if yr is not None:
                            if filters.year and int(yr) != filters.year:
                                continue
                            if filters.year_from and int(yr) < filters.year_from:
                                continue
                            if filters.year_to and int(yr) > filters.year_to:
                                continue
                    matches.append(row)
                    if len(matches) >= limit:
                        return matches
        return matches

    async def _query_local_or_hf(
        self,
        query: str,
        *,
        filters: Optional[SearchFilters] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> list[dict[str, Any]]:
        offset = max(0, (page - 1) * page_size)
        local_rows = self._search_local_files(
            query=query,
            filters=filters,
            limit=offset + page_size,
        )
        if local_rows:
            return local_rows[offset : offset + page_size]

        partition_uri = self.resolve_hf_partition(filters)
        return await asyncio.to_thread(
            self._query_duckdb_partition,
            partition_uri,
            query,
            filters,
            page_size,
            offset,
        )

    def _query_duckdb_partition(
        self,
        partition_uri: str,
        query: str,
        filters: Optional[SearchFilters],
        limit: int,
        offset: int,
    ) -> list[dict[str, Any]]:
        try:
            import duckdb
        except ImportError as exc:
            raise RuntimeError("Open India Law search requires DuckDB.") from exc

        con = duckdb.connect(":memory:")
        try:
            hf_token = os.getenv("HF_TOKEN")
            if hf_token:
                con.execute("INSTALL httpfs; LOAD httpfs;")
                con.execute(
                    "CREATE SECRET hf_tok (TYPE HUGGINGFACE, TOKEN ?);", [hf_token]
                )

            where_clauses = ["(text ILIKE ? OR title ILIKE ?)"]
            params: list[Any] = [f"%{query}%", f"%{query}%"]
            if filters:
                if filters.year is not None:
                    where_clauses.append("year = ?")
                    params.append(int(filters.year))
                if filters.year_from is not None:
                    where_clauses.append("year >= ?")
                    params.append(int(filters.year_from))
                if filters.year_to is not None:
                    where_clauses.append("year <= ?")
                    params.append(int(filters.year_to))

            sql = f"""
                SELECT *
                FROM read_parquet('{partition_uri}')
                WHERE {' AND '.join(where_clauses)}
                LIMIT ? OFFSET ?
            """
            params.extend([int(limit), int(offset)])
            rel = con.execute(sql, params)
            cols = [desc[0] for desc in rel.description]
            return [dict(zip(cols, row)) for row in rel.fetchall()]
        except Exception as exc:
            raise RuntimeError("Open India Law dataset search failed.") from exc
        finally:
            con.close()

    def _normalize_row(self, row: dict[str, Any]) -> dict[str, Any]:
        raw_id = str(
            row.get("doc_id")
            or row.get("chunk_id")
            or (
                f"statute:{row['act_id']}_sec_{row.get('section_number', '0')}"
                if row.get("act_id")
                else row.get("case_id", "open_india_law_doc")
            )
        )
        wrapped_id = self._wrap_open_id(raw_id)

        title = str(
            row.get("title")
            or row.get("act_title")
            or row.get("case_title")
            or raw_id
        ).strip()
        if row.get("section_number") and f"Section {row['section_number']}" not in title:
            title = f"{title} — Section {row['section_number']}"
            if row.get("section_title"):
                title = f"{title}: {row['section_title']}"

        text = str(row.get("text_original") or row.get("text") or "").strip()
        source_url = (row.get("source_url") or "").strip() or None
        pdf_url = (row.get("source_pdf_url") or row.get("pdf_url") or "").strip() or None

        if row.get("act_id") or row.get("section_number"):
            src_type = SourceType.REGULATION if "regulator" in row else SourceType.LEGISLATION
        elif row.get("forum") or row.get("tribunal"):
            src_type = SourceType.COURT_ORDER
        else:
            src_type = SourceType.JUDGMENT

        access = (
            ContentAccess.FULL_TEXT_READABLE
            if text
            else ContentAccess.METADATA_ONLY
        )

        normalized = {
            **row,
            "raw_id": raw_id,
            "source_document_id": wrapped_id,
            "source_type": src_type,
            "title": title,
            "text": text,
            "source_url": source_url or pdf_url,
            "pdf_url": pdf_url,
            "content_access": access,
        }
        self._doc_cache[raw_id] = normalized
        self._doc_cache[wrapped_id] = normalized
        return normalized

    async def search(
        self,
        query: str,
        *,
        filters: Optional[SearchFilters] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> SearchPage:
        if not self.enabled:
            return SearchPage(
                source_id=self.source_id,
                provider_class=self.descriptor.provider_class,
                query=query,
                page=page,
                page_size=page_size,
                total_results=0,
                results=[],
                warnings=["Open India Law source is currently disabled."],
                retrieved_at=self._now(),
            )

        raw_rows = await self._query_local_or_hf(
            query=query,
            filters=filters,
            page=page,
            page_size=page_size,
        )

        applied: list[str] = []
        if filters:
            if filters.document_type:
                applied.append("document_type")
            if filters.court:
                applied.append("court")
            if filters.year is not None:
                applied.append("year")
            if filters.year_from is not None:
                applied.append("year_from")
            if filters.year_to is not None:
                applied.append("year_to")

        results: list[SourceDocumentSummary] = []
        for raw in raw_rows:
            norm = self._normalize_row(raw)
            excerpt = norm["text"][:320] + ("..." if len(norm["text"]) > 320 else "")
            judges = list(norm.get("judges") or [])
            provision_ref = (
                f"{norm.get('title', '')}, s. {norm['section_number']}"
                if norm.get("section_number")
                else None
            )
            results.append(
                SourceDocumentSummary(
                    source_id=self.source_id,
                    source_document_id=norm["source_document_id"],
                    provider_class=self.descriptor.provider_class,
                    source_type=norm["source_type"],
                    title=norm["title"],
                    court_or_authority=norm.get("court") or "Parliament / State Legislature",
                    document_date=str(norm["year"]) if norm.get("year") else None,
                    language=str(norm.get("language") or "en"),
                    case_reference=norm.get("citation"),
                    provision_reference=provision_ref,
                    source_url=norm["source_url"],
                    attribution=self.descriptor.attribution,
                    content_access=norm["content_access"],
                    permits_import=self.permits_import and bool(norm["text"]),
                    legal_status=LegalStatus.PENDING_VERIFICATION,
                    legal_status_note=OPEN_INDIA_LAW_CAVEAT,
                    excerpt=excerpt or None,
                    warnings=[] if norm["text"] else ["Metadata-only record; open official PDF URL."],
                    retrieved_at=self._now(),
                    upstream_authority=self.descriptor.upstream_authority,
                    judge=judges[0] if judges else None,
                    provisions=list(norm.get("acts_referenced") or []),
                )
            )

        return SearchPage(
            source_id=self.source_id,
            provider_class=self.descriptor.provider_class,
            query=query,
            page=page,
            page_size=page_size,
            total_results=len(results),
            has_more=len(results) == page_size,
            applied_filters=applied,
            results=results,
            retrieved_at=self._now(),
        )

    async def _resolve_cached_or_fetch(self, source_document_id: str) -> dict[str, Any]:
        stripped = self._strip_open_prefix(source_document_id)
        cached = self._doc_cache.get(source_document_id) or self._doc_cache.get(stripped)
        if cached:
            return cached

        rows = await self._query_local_or_hf(query=stripped, page=1, page_size=1)
        if rows:
            return self._normalize_row(rows[0])
        raise KeyError(f"Document not found in Open India Law: {source_document_id}")

    async def get_document(self, source_document_id: str) -> SourceDocumentDetail:
        norm = await self._resolve_cached_or_fetch(source_document_id)
        judges = list(norm.get("judges") or [])
        parties = list(norm.get("parties") or []) if isinstance(norm.get("parties"), list) else []
        acts_and_sections = list(norm.get("acts_referenced") or [])
        if norm.get("section_number"):
            acts_and_sections.insert(0, f"Section {norm['section_number']}")

        return SourceDocumentDetail(
            source_id=self.source_id,
            source_document_id=norm["source_document_id"],
            provider_class=self.descriptor.provider_class,
            source_type=norm["source_type"],
            title=norm["title"],
            court_or_authority=norm.get("court") or "Parliament / State Legislature",
            document_date=str(norm["year"]) if norm.get("year") else None,
            language=str(norm.get("language") or "en"),
            case_reference=norm.get("citation"),
            provision_reference=(
                f"Section {norm['section_number']}" if norm.get("section_number") else None
            ),
            source_url=norm["source_url"],
            attribution=self.descriptor.attribution,
            content_access=norm["content_access"],
            permits_import=self.permits_import and bool(norm["text"]),
            legal_status=LegalStatus.PENDING_VERIFICATION,
            legal_status_note=OPEN_INDIA_LAW_CAVEAT,
            excerpt=norm["text"][:320] if norm["text"] else None,
            retrieved_at=self._now(),
            upstream_authority=self.descriptor.upstream_authority,
            judge=judges[0] if judges else None,
            judges=judges,
            parties=parties,
            acts_and_sections=acts_and_sections,
            corpus_version="vaquill/open-india-law",
            raw_metadata={
                "license": "CC-BY-4.0",
                "act_id": norm.get("act_id"),
                "chapter": norm.get("chapter"),
                "section_number": norm.get("section_number"),
                "pdf_url": norm.get("pdf_url"),
            },
        )

    async def get_content(self, source_document_id: str) -> SourceDocumentContent:
        norm = await self._resolve_cached_or_fetch(source_document_id)
        text = norm["text"]
        if not text:
            return SourceDocumentContent(
                source_id=self.source_id,
                source_document_id=norm["source_document_id"],
                content_access=ContentAccess.METADATA_ONLY,
                text=None,
                paragraphs=[],
                pdf_reference=norm.get("pdf_url"),
                pdf_available=bool(norm.get("pdf_url")),
                warnings=["Metadata-only record; full text available via official PDF link."],
                retrieved_at=self._now(),
            )

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
        return SourceDocumentContent(
            source_id=self.source_id,
            source_document_id=norm["source_document_id"],
            content_access=ContentAccess.FULL_TEXT_READABLE,
            text=text,
            paragraphs=paragraphs or [text],
            pdf_reference=norm.get("pdf_url"),
            pdf_available=bool(norm.get("pdf_url")),
            extraction_method="open_india_law_parquet",
            retrieved_at=self._now(),
        )

    async def fetch_for_import(self, source_document_id: str) -> FetchedDocument:
        if not self.permits_import:
            raise PermissionError(
                f"Source {self.source_id!r} does not permit local reproduction."
            )

        detail = await self.get_document(source_document_id)
        content = await self.get_content(source_document_id)
        if not content.text:
            raise ValueError(
                f"Document {source_document_id!r} has no full text available for import."
            )

        lines = [f"# {detail.title}"]
        if detail.case_reference:
            lines.append(f"**Citation:** {detail.case_reference}")
        if detail.court_or_authority:
            lines.append(f"**Court / Authority:** {detail.court_or_authority}")
        if detail.document_date:
            lines.append(f"**Year:** {detail.document_date}")
        lines.append(f"\n---\n\n{content.text}")
        lines.append(f"\n---\n*Attribution: {self.descriptor.attribution}*")

        markdown_body = "\n".join(lines)
        filename = f"{safe_filename(detail.title)}.md"

        return FetchedDocument(
            filename=filename,
            content=markdown_body.encode("utf-8"),
            content_type="text/markdown",
            extraction_method="open_india_law_parquet",
            text=markdown_body,
            metadata={
                "source_id": self.source_id,
                "source_document_id": detail.source_document_id,
                "title": detail.title,
                "citation": detail.case_reference,
                "court": detail.court_or_authority,
                "source_url": detail.source_url,
                "license": "CC-BY-4.0",
                "attribution": self.descriptor.attribution,
            },
        )

    async def health_check(self) -> SourceHealth:
        if not self.enabled:
            return SourceHealth(
                source_id=self.source_id,
                status=HealthStatus.DISABLED,
                enabled=False,
                configured=True,
                last_checked_at=self._now(),
                detail="Disabled by configuration.",
            )

        has_local = self.local_corpus_dir.exists()
        return SourceHealth(
            source_id=self.source_id,
            status=HealthStatus.HEALTHY,
            enabled=True,
            configured=True,
            last_checked_at=self._now(),
            detail=(
                f"Local corpus directory active ({self.local_corpus_dir})."
                if has_local
                else "Ready for narrowed Hugging Face Parquet streaming."
            ),
        )