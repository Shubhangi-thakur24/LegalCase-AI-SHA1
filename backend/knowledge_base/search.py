"""
Hybrid Search Module for Legal Knowledge Base

Combines full-text keyword search (PostgreSQL tsvector) with
cosine similarity search (pgvector) using multiple fusion strategies.
"""

import uuid
from dataclasses import dataclass
from typing import Optional
from enum import Enum

import asyncpg
from backend.core.config import get_settings
from backend.rag.embeddings.embedding_service import EmbeddingService


class SearchMode(str, Enum):
    """Search fusion strategies."""
    WEIGHTED = "weighted"          # Normalized weighted combination
    RRF = "rrf"                    # Reciprocal Rank Fusion
    KEYWORD_ONLY = "keyword_only"  # Full-text only
    SEMANTIC_ONLY = "semantic_only"  # Vector only


@dataclass
class SearchResult:
    """Unified search result."""
    id: uuid.UUID
    document_title: str
    section_number: Optional[str]
    heading: Optional[str]
    content_text: str
    metadata_json: dict
    keyword_rank: float = 0.0
    cosine_similarity: float = 0.0
    combined_score: float = 0.0
    rrf_score: float = 0.0


class HybridSearcher:
    """Hybrid search combining keyword and semantic search."""
    
    def __init__(
        self,
        dsn: str = None,
        embedding_model: str = None,
        embedding_dimensions: int = None,
        default_top_k: int = 10,
        keyword_weight: float = 0.4,
        semantic_weight: float = 0.6,
    ):
        settings = get_settings()
        self.dsn = dsn or settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
        self.default_top_k = default_top_k
        self.keyword_weight = keyword_weight
        self.semantic_weight = semantic_weight
        
        # Centralized multilingual-e5 EmbeddingService
        self.embedding_service = EmbeddingService(
            model_name=embedding_model,
            max_length=8192,
        )
        self.embedding_model = self.embedding_service.model_name
        self.embedding_dimensions = embedding_dimensions or self.embedding_service.dimension
        
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self):
        """Create connection pool."""
        self.pool = await asyncpg.create_pool(
            self.dsn,
            min_size=2,
            max_size=10,
        )
    
    async def close(self):
        """Close connection pool."""
        if self.pool:
            await self.pool.close()
    
    async def _generate_query_embedding(self, query: str) -> list[float]:
        """Generate embedding for search query."""
        return self.embedding_service.embed_query(query)
    
    async def search(
        self,
        query: str,
        top_k: int = None,
        mode: SearchMode = SearchMode.WEIGHTED,
        keyword_weight: float = None,
        semantic_weight: float = None,
        min_keyword_rank: float = 0.0,
        min_similarity: float = 0.0,
        document_titles: list[str] = None,
        section_numbers: list[str] = None,
    ) -> list[SearchResult]:
        """
        Perform hybrid search.
        
        Args:
            query: Search query text
            top_k: Number of results to return
            mode: Search fusion strategy
            keyword_weight: Weight for keyword scores (0-1)
            semantic_weight: Weight for semantic scores (0-1)
            min_keyword_rank: Minimum keyword rank threshold
            min_similarity: Minimum cosine similarity threshold
            document_titles: Filter by document titles
            section_numbers: Filter by section numbers
        
        Returns:
            List of SearchResult objects
        """
        if not self.pool:
            await self.connect()
        
        top_k = top_k or self.default_top_k
        kw_weight = keyword_weight if keyword_weight is not None else self.keyword_weight
        sem_weight = semantic_weight if semantic_weight is not None else self.semantic_weight
        
        # Generate query embedding
        query_embedding = await self._generate_query_embedding(query)
        
        # Build filter conditions
        filters = []
        params = [query, query_embedding, top_k, kw_weight, sem_weight, min_keyword_rank, min_similarity]
        param_idx = 8  # Starting index for filter params
        
        if document_titles:
            placeholders = ", ".join([f"${i}" for i in range(param_idx, param_idx + len(document_titles))])
            filters.append(f"document_title IN ({placeholders})")
            params.extend(document_titles)
            param_idx += len(document_titles)
        
        if section_numbers:
            placeholders = ", ".join([f"${i}" for i in range(param_idx, param_idx + len(section_numbers))])
            filters.append(f"section_number IN ({placeholders})")
            params.extend(section_numbers)
            param_idx += len(section_numbers)
        
        where_clause = ""
        if filters:
            where_clause = "AND " + " AND ".join(filters)
        
        # Choose search function based on mode
        if mode == SearchMode.RRF:
            sql = f"""
                SELECT * FROM hybrid_search_sections_rrf($1, $2, $3, 60)
                WHERE 1=1 {where_clause}
            """
        elif mode == SearchMode.KEYWORD_ONLY:
            sql = f"""
                SELECT 
                    id, document_title, section_number, heading, content_text, metadata_json,
                    ts_rank_cd(search_vector, plainto_tsquery("english", $1)) AS keyword_rank,
                    0 AS cosine_similarity,
                    ts_rank_cd(search_vector, plainto_tsquery("english", $1)) AS combined_score
                FROM sections
                WHERE search_vector @@ plainto_tsquery("english", $1)
                  AND ts_rank_cd(search_vector, plainto_tsquery("english", $1)) >= $6
                  {where_clause}
                ORDER BY keyword_rank DESC
                LIMIT $3
            """
        elif mode == SearchMode.SEMANTIC_ONLY:
            sql = f"""
                SELECT 
                    id, document_title, section_number, heading, content_text, metadata_json,
                    0 AS keyword_rank,
                    1 - (embedding <=> $2) AS cosine_similarity,
                    1 - (embedding <=> $2) AS combined_score
                FROM sections
                WHERE embedding IS NOT NULL
                  AND 1 - (embedding <=> $2) >= $7
                  {where_clause}
                ORDER BY cosine_similarity DESC
                LIMIT $3
            """
        else:  # WEIGHTED (default)
            sql = f"""
                SELECT * FROM hybrid_search_sections($1, $2, $3, $4, $5, $6, $7)
                WHERE 1=1 {where_clause}
            """
        
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)
        
        results = []
        for row in rows:
            results.append(SearchResult(
                id=row["id"],
                document_title=row["document_title"],
                section_number=row["section_number"],
                heading=row["heading"],
                content_text=row["content_text"],
                metadata_json=row["metadata_json"],
                keyword_rank=row.get("keyword_rank", 0.0),
                cosine_similarity=row.get("cosine_similarity", 0.0),
                combined_score=row.get("combined_score", 0.0),
                rrf_score=row.get("rrf_score", 0.0),
            ))
        
        return results
    
    async def search_by_section(
        self,
        document_title: str,
        section_number: str,
    ) -> Optional[SearchResult]:
        """Retrieve a specific section by document title and section number."""
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT id, document_title, section_number, heading, content_text, metadata_json,
                       0 AS keyword_rank, 0 AS cosine_similarity, 0 AS combined_score
                FROM sections
                WHERE document_title = $1 AND section_number = $2
            """, document_title, section_number)
        
        if row:
            return SearchResult(
                id=row["id"],
                document_title=row["document_title"],
                section_number=row["section_number"],
                heading=row["heading"],
                content_text=row["content_text"],
                metadata_json=row["metadata_json"],
            )
        return None
    
    async def get_citations_for_section(self, section_id: uuid.UUID) -> list[dict]:
        """Get all citations pointing to a section."""
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT id, citing_document_title, citation_code, decision_date, summary, verbatim_excerpt
                FROM citations
                WHERE source_section_id = $1
                ORDER BY decision_date DESC NULLS LAST
            """, section_id)
        
        return [dict(row) for row in rows]
    
    async def get_sections_citing(self, document_title: str) -> list[dict]:
        """Get all sections cited by a document."""
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT c.*, s.document_title as source_document, s.section_number, s.heading
                FROM citations c
                JOIN sections s ON c.source_section_id = s.id
                WHERE c.citing_document_title = $1
                ORDER BY c.decision_date DESC NULLS LAST
            """, document_title)
        
        return [dict(row) for row in rows]


# Convenience function for simple usage
async def hybrid_search(
    query: str,
    top_k: int = 10,
    mode: SearchMode = SearchMode.WEIGHTED,
    **kwargs
) -> list[SearchResult]:
    """Convenience function for one-off searches."""
    searcher = HybridSearcher()
    try:
        return await searcher.search(query, top_k=top_k, mode=mode, **kwargs)
    finally:
        await searcher.close()


if __name__ == "__main__":
    import asyncio
    import argparse
    
    parser = argparse.ArgumentParser(description="Hybrid search legal knowledge base")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--top-k", type=int, default=10, help="Number of results")
    parser.add_argument("--mode", choices=[m.value for m in SearchMode], default="weighted", help="Search mode")
    parser.add_argument("--kw-weight", type=float, default=0.4, help="Keyword weight")
    parser.add_argument("--sem-weight", type=float, default=0.6, help="Semantic weight")
    
    args = parser.parse_args()
    
    async def run():
        results = await hybrid_search(
            args.query,
            top_k=args.top_k,
            mode=SearchMode(args.mode),
            keyword_weight=args.kw_weight,
            semantic_weight=args.sem_weight,
        )
        
        for i, r in enumerate(results, 1):
            print(f"\n--- Result {i} (score: {r.combined_score:.4f}) ---")
            print(f"Document: {r.document_title}")
            if r.section_number:
                print(f"Section: {r.section_number}")
            if r.heading:
                print(f"Heading: {r.heading}")
            print(f"Preview: {r.content_text[:300]}...")
            print(f"  Keyword rank: {r.keyword_rank:.4f}, Cosine sim: {r.cosine_similarity:.4f}")
    
    asyncio.run(run())