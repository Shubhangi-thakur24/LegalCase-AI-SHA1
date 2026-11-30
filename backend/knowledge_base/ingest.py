"""
Legal Knowledge Base Ingestion Script

Chunks documents by section without breaking mid-paragraph,
generates embeddings, and stores in PostgreSQL + pgvector.
"""

import asyncio
import re
import json
import uuid
import hashlib
from dataclasses import dataclass
from typing import Iterator, Optional
from pathlib import Path

import asyncpg
from backend.core.config import get_settings
from backend.rag.embeddings.embedding_service import EmbeddingService


@dataclass
class SectionChunk:
    """Represents a document section chunk."""
    document_title: str
    section_number: Optional[str]
    heading: Optional[str]
    content_text: str
    metadata: dict


class DocumentChunker:
    """Chunks documents by section headers, preserving paragraph integrity."""
    
    # Regex patterns for common legal document section headers
    SECTION_PATTERNS = [
        # Numbered sections: "1.", "1.1", "Section 1", "§ 1"
        re.compile(r"^(?:section\s+)?(\d+(?:\.\d+)*)\s*[.:]\s*(.+)$", re.IGNORECASE | re.MULTILINE),
        # Roman numeral sections: "I.", "II.", "Article I"
        re.compile(r"^(?:article\s+)?([IVXLCDM]+)\s*[.:]\s*(.+)$", re.IGNORECASE | re.MULTILINE),
        # Letter sections: "(a)", "(b)", "Article A"
        re.compile(r"^\(([a-z])\)\s*(.+)$", re.IGNORECASE | re.MULTILINE),
        # Markdown headers: "## Heading"
        re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE),
        # ALL CAPS headers (common in legal docs)
        re.compile(r"^([A-Z][A-Z\s]{2,}[A-Z])\s*$", re.MULTILINE),
    ]
    
    def __init__(self, min_chunk_chars: int = 200, max_chunk_chars: int = 8000):
        self.min_chunk_chars = min_chunk_chars
        self.max_chunk_chars = max_chunk_chars
    
    def chunk_document(self, document_title: str, content: str, metadata: dict = None) -> list[SectionChunk]:
        """Split document into section chunks."""
        metadata = metadata or {}
        
        # Try to find section boundaries
        sections = self._find_sections(content)
        
        if not sections:
            # No sections found - treat as single chunk
            return [SectionChunk(
                document_title=document_title,
                section_number=None,
                heading=None,
                content_text=content.strip(),
                metadata=metadata
            )]
        
        chunks = []
        for i, (section_num, heading, start, end) in enumerate(sections):
            section_content = content[start:end].strip()
            
            # If section is too large, split by paragraphs
            if len(section_content) > self.max_chunk_chars:
                sub_chunks = self._split_by_paragraphs(section_content)
                for j, sub_chunk in enumerate(sub_chunks):
                    chunks.append(SectionChunk(
                        document_title=document_title,
                        section_number=f"{section_num}.{j+1}" if section_num else str(j+1),
                        heading=heading if j == 0 else f"{heading} (cont.)",
                        content_text=sub_chunk,
                        metadata={**metadata, "parent_section": section_num, "sub_chunk": j+1}
                    ))
            else:
                chunks.append(SectionChunk(
                    document_title=document_title,
                    section_number=section_num,
                    heading=heading,
                    content_text=section_content,
                    metadata={**metadata, "section_index": i}
                ))
        
        return chunks
    
    def _find_sections(self, content: str) -> list[tuple[Optional[str], Optional[str], int, int]]:
        """Find section boundaries in document."""
        best_sections = []
        best_score = 0
        
        for pattern in self.SECTION_PATTERNS:
            matches = list(pattern.finditer(content))
            if len(matches) >= 2:  # Need at least 2 sections to be valid
                sections = []
                for i, match in enumerate(matches):
                    start = match.start()
                    end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
                    section_num = match.group(1) if match.lastindex and match.lastindex >= 1 else None
                    heading = match.group(2) if match.lastindex and match.lastindex >= 2 else match.group(0)
                    sections.append((section_num, heading.strip(), start, end))
                
                # Score based on number of sections and regularity
                score = len(sections) * 10
                if score > best_score:
                    best_score = score
                    best_sections = sections
        
        return best_sections
    
    def _split_by_paragraphs(self, text: str) -> list[str]:
        """Split text by paragraphs, respecting min/max chunk sizes."""
        # Split on double newlines (paragraph breaks)
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        
        chunks = []
        current_chunk = []
        current_length = 0
        
        for para in paragraphs:
            para_len = len(para)
            
            # If single paragraph exceeds max, split it by sentences
            if para_len > self.max_chunk_chars:
                if current_chunk:
                    chunks.append("\n\n".join(current_chunk))
                    current_chunk = []
                    current_length = 0
                # Split long paragraph by sentences
                sentences = re.split(r"(?<=[.!?])\s+", para)
                sent_chunk = []
                sent_length = 0
                for sent in sentences:
                    if sent_length + len(sent) > self.max_chunk_chars and sent_chunk:
                        chunks.append(" ".join(sent_chunk))
                        sent_chunk = [sent]
                        sent_length = len(sent)
                    else:
                        sent_chunk.append(sent)
                        sent_length += len(sent)
                if sent_chunk:
                    chunks.append(" ".join(sent_chunk))
                continue
            
            # Check if adding this paragraph exceeds max
            if current_length + para_len > self.max_chunk_chars and current_chunk:
                chunks.append("\n\n".join(current_chunk))
                current_chunk = [para]
                current_length = para_len
            else:
                current_chunk.append(para)
                current_length += para_len
        
        if current_chunk:
            chunks.append("\n\n".join(current_chunk))
        
        # Merge chunks that are too small
        merged = []
        for chunk in chunks:
            if merged and len(merged[-1]) + len(chunk) < self.max_chunk_chars:
                merged[-1] = merged[-1] + "\n\n" + chunk
            else:
                merged.append(chunk)
        
        return merged


class EmbeddingGenerator:
    """Generates embeddings using the centralized EmbeddingService (multilingual-e5-small)."""

    def __init__(self, model: str = None, dimensions: int = None):
        self.service = EmbeddingService(
            model_name=model,
            max_length=8192,
        )
        self.dimensions = dimensions or self.service.dimension

    async def generate(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        return self.service.embed_single(text)

    async def generate_batch(self, texts: list[str], batch_size: int = 100) -> list[list[float]]:
        """Generate embeddings for multiple texts in batches."""
        return self.service.embed_documents(texts)


class KnowledgeBaseIngestor:
    """Ingests document chunks into PostgreSQL + pgvector."""
    
    def __init__(self, dsn: str = None):
        settings = get_settings()
        self.dsn = dsn or settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
        self.chunker = DocumentChunker()
        self.embedder = EmbeddingGenerator()
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self):
        """Create connection pool."""
        self.pool = await asyncpg.create_pool(
            self.dsn,
            min_size=2,
            max_size=10,
        )
        # Ensure pgvector extension
        async with self.pool.acquire() as conn:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    
    async def close(self):
        """Close connection pool."""
        if self.pool:
            await self.pool.close()
    
    async def ingest_document(
        self,
        document_title: str,
        content: str,
        metadata: dict = None,
        source_file: str = None
    ) -> list[uuid.UUID]:
        """Ingest a document: chunk, embed, store."""
        if not self.pool:
            await self.connect()
        
        # Chunk document
        chunks = self.chunker.chunk_document(document_title, content, metadata or {})
        
        if source_file:
            for chunk in chunks:
                chunk.metadata["source_file"] = source_file
        
        # Generate embeddings
        texts = [c.content_text for c in chunks]
        embeddings = await self.embedder.generate_batch(texts)
        
        # Store in database
        section_ids = []
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                for chunk, embedding in zip(chunks, embeddings):
                    section_id = uuid.uuid4()
                    await conn.execute("""
                        INSERT INTO sections (id, document_title, section_number, heading, content_text, metadata_json, embedding)
                        VALUES ($1, $2, $3, $4, $5, $6, $7)
                    """, section_id, chunk.document_title, chunk.section_number, chunk.heading,
                        chunk.content_text, json.dumps(chunk.metadata), embedding)
                    section_ids.append(section_id)
        
        return section_ids
    
    async def ingest_citation(
        self,
        source_section_id: uuid.UUID,
        citing_document_title: str,
        citation_code: str = None,
        decision_date: str = None,
        summary: str = None,
        verbatim_excerpt: str = None
    ) -> uuid.UUID:
        """Store a citation relationship."""
        if not self.pool:
            await self.connect()
        
        citation_id = uuid.uuid4()
        async with self.pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO citations (id, source_section_id, citing_document_title, citation_code, decision_date, summary, verbatim_excerpt)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
            """, citation_id, source_section_id, citing_document_title, citation_code,
                decision_date, summary, verbatim_excerpt)
        
        return citation_id
    
    async def ingest_from_directory(self, directory: Path, file_pattern: str = "**/*.txt") -> dict:
        """Ingest all matching files from a directory."""
        results = {"success": [], "failed": []}
        
        for file_path in directory.glob(file_pattern):
            try:
                content = file_path.read_text(encoding="utf-8")
                metadata = {
                    "filename": file_path.name,
                    "file_path": str(file_path),
                    "file_size": file_path.stat().st_size,
                }
                section_ids = await self.ingest_document(
                    document_title=file_path.stem,
                    content=content,
                    metadata=metadata,
                    source_file=str(file_path)
                )
                results["success"].append({
                    "file": str(file_path),
                    "sections": len(section_ids)
                })
            except Exception as e:
                results["failed"].append({"file": str(file_path), "error": str(e)})
        
        return results


async def main():
    """CLI entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Ingest legal documents into knowledge base")
    parser.add_argument("source", help="File or directory to ingest")
    parser.add_argument("--pattern", default="**/*.txt", help="File pattern for directory ingestion")
    parser.add_argument("--dsn", help="PostgreSQL DSN (overrides config)")
    
    args = parser.parse_args()
    
    ingestor = KnowledgeBaseIngestor(dsn=args.dsn)
    
    try:
        source_path = Path(args.source)
        
        if source_path.is_file():
            content = source_path.read_text(encoding="utf-8")
            section_ids = await ingestor.ingest_document(
                document_title=source_path.stem,
                content=content,
                metadata={"filename": source_path.name},
                source_file=str(source_path)
            )
            print(f"Ingested {len(section_ids)} sections from {source_path}")
        elif source_path.is_dir():
            results = await ingestor.ingest_from_directory(source_path, args.pattern)
            print(f"Success: {len(results['success'])} files, Failed: {len(results['failed'])} files")
            for f in results["failed"]:
                print(f"  FAILED: {f['file']} - {f['error']}")
        else:
            print(f"Source not found: {source_path}")
    
    finally:
        await ingestor.close()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())