"""
Legal Knowledge Base Package

PostgreSQL + pgvector schema, ingestion, and hybrid search for legal documents.
"""

from .schema import *
from .ingest import DocumentChunker, EmbeddingGenerator, KnowledgeBaseIngestor
from .search import HybridSearcher, SearchResult, SearchMode, hybrid_search

__all__ = [
    "DocumentChunker",
    "EmbeddingGenerator", 
    "KnowledgeBaseIngestor",
    "HybridSearcher",
    "SearchResult",
    "SearchMode",
    "hybrid_search",
]