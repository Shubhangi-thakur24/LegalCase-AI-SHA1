"""
LLM Standalone Query Rewriter with Cache

Fast temperature=0.0 query rewrite using the last 3 turns + active case metadata
(party names, CNR, primary sections), falling back to keyword extraction only
if the LLM is unavailable.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from backend.rag.llm.llm_factory import LLMFactory

logger = logging.getLogger(__name__)


@dataclass
class CaseMetadata:
    """Active case metadata for query rewriting."""
    case_id: str
    title: str = ""
    cnr: str = ""
    court: str = ""
    case_number: str = ""
    parties: list[str] = field(default_factory=list)
    primary_sections: list[str] = field(default_factory=list)
    case_type: str = ""
    stage: str = ""
    
    def to_context_string(self) -> str:
        """Format as compact context for the rewriter prompt."""
        parts = []
        if self.title:
            parts.append(f"Title: {self.title}")
        if self.cnr:
            parts.append(f"CNR: {self.cnr}")
        if self.case_number:
            parts.append(f"Case No: {self.case_number}")
        if self.court:
            parts.append(f"Court: {self.court}")
        if self.parties:
            parts.append(f"Parties: {', '.join(self.parties[:6])}")
        if self.primary_sections:
            parts.append(f"Key Sections: {', '.join(self.primary_sections[:8])}")
        if self.case_type:
            parts.append(f"Type: {self.case_type}")
        if self.stage:
            parts.append(f"Stage: {self.stage}")
        return " | ".join(parts) if parts else "No case metadata available."


@dataclass
class RewriteResult:
    """Result of query rewriting."""
    rewritten_query: str
    source: str  # "llm" | "keyword_fallback" | "cache"
    latency_ms: float
    cache_hit: bool = False


class QueryRewriter:
    """
    Standalone query rewriter that resolves anaphoric references using:
    - Last 3 conversation turns
    - Active case metadata (parties, CNR, sections)
    - Temperature=0.0 for deterministic rewrites
    
    Falls back to keyword extraction if LLM is unavailable.
    Includes in-memory cache with TTL.
    """
    
    # Anaphoric indicators that trigger rewriting
    ANAPHORA_INDICATORS = {
        "he", "she", "him", "her", "they", "them", "his", "their", "it",
        "this", "these", "that", "those", "above", "mentioned", "earlier",
        "first accused", "second accused", "petitioner", "applicant",
        "respondent", "complainant", "accused", "witness",
        "isko", "iske", "unka", "unke", "usne", "isse", "vahi", "pehle",
        "yeh", "woh", "inhone", "unhone", "ussne",
    }
    
    # Section/reference patterns to preserve
    SECTION_PATTERN = re.compile(
        r"\b(?:section|sec\.?|article|art\.?|order|rule|schedule|clause|धारा|अनुच्छेद)\s+\d+[A-Za-z]?(?:\s*(?:of\s+the\s+)?(?:IPC|CrPC|CPC|IEA|BNS|BNSS|BSA|NIA|NI Act|Constitution))?\b",
        re.IGNORECASE,
    )
    
    def __init__(
        self,
        cache_ttl_seconds: int = 300,
        max_cache_size: int = 1000,
    ):
        self.cache_ttl_seconds = cache_ttl_seconds
        self.max_cache_size = max_cache_size
        self._cache: dict[str, tuple[RewriteResult, float]] = {}  # key -> (result, timestamp)
        self._llm: Any = None
        
    def _get_llm(self) -> Any:
        """Lazy-initialize centralized failover LLM via LLMFactory."""
        if self._llm is not None:
            return self._llm
            
        try:
            self._llm = LLMFactory.create()
            return self._llm
        except Exception as exc:
            logger.debug("Query rewriter LLMFactory init failed: %s", exc)
            return None
    
    def _cache_key(
        self,
        query: str,
        history: list[dict[str, Any]] | None,
        case_meta: CaseMetadata | None,
    ) -> str:
        """Generate cache key from query + history + case metadata."""
        # Use last 3 turns only for cache key
        hist_key = ""
        if history:
            last_turns = [t for t in history[-3:] if t.get("role") in ("user", "assistant")]
            hist_key = "|".join(
                f"{t.get('role','')}:{str(t.get('content',''))[:100]}"
                for t in last_turns
            )
        
        meta_key = case_meta.to_context_string() if case_meta else ""
        
        raw = f"{query.strip().lower()}||{hist_key}||{meta_key}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]
    
    def _get_cached(self, key: str) -> Optional[RewriteResult]:
        """Retrieve cached result if not expired."""
        if key in self._cache:
            result, timestamp = self._cache[key]
            if time.time() - timestamp < self.cache_ttl_seconds:
                result.cache_hit = True
                return result
            else:
                del self._cache[key]
        return None
    
    def _set_cache(self, key: str, result: RewriteResult) -> None:
        """Store result in cache with LRU eviction."""
        if len(self._cache) >= self.max_cache_size:
            # Remove oldest entry
            oldest_key = min(self._cache.keys(), key=lambda k: self._cache[k][1])
            del self._cache[oldest_key]
        self._cache[key] = (result, time.time())
    
    def _extract_keywords(self, query: str) -> str:
        """Fallback keyword extraction when LLM unavailable."""
        # Extract meaningful terms (4+ chars, not stopwords)
        stopwords = {
            "what", "when", "where", "which", "who", "whom", "whose",
            "how", "why", "is", "are", "was", "were", "been", "being",
            "have", "has", "had", "do", "does", "did", "will", "would",
            "should", "could", "may", "might", "must", "can", "shall",
            "the", "a", "an", "and", "or", "but", "if", "then", "else",
            "this", "that", "these", "those", "here", "there", "where",
            "from", "with", "about", "into", "through", "during", "before",
            "after", "above", "below", "under", "over", "again", "further",
            "then", "once", "what", "which", "who", "whom", "whose",
        }
        
        words = re.findall(r"\b[a-zA-Z]{4,}\b", query.lower())
        keywords = [w for w in words if w not in stopwords]
        
        # Also preserve section references
        sections = self.SECTION_PATTERN.findall(query)
        
        parts = []
        if keywords:
            parts.append(" ".join(keywords[:10]))
        if sections:
            parts.append(" ".join(sections))
            
        return " ".join(parts) if parts else query
    
    def _build_rewrite_prompt(
        self,
        query: str,
        history: list[dict[str, Any]] | None,
        case_meta: CaseMetadata | None,
    ) -> list[dict[str, str]]:
        """Build the rewrite prompt with context."""
        system_prompt = """You are a precise legal query rewriter. Your task is to rewrite the user's current query into a fully self-contained, standalone question that can be used for document retrieval without any conversation history.

Rules:
1. Resolve ALL anaphoric references (pronouns like he/she/it/they, demonstratives like this/that/these/those) using the conversation history and case metadata
2. Preserve ALL legal section numbers, case citations, statutory provisions exactly as written
3. Include relevant party names, CNR, and key sections from case metadata when they clarify the query
4. Output ONLY the rewritten query - no explanations, no formatting, no preamble
5. If the query is already self-contained, return it unchanged
6. Maximum output length: 500 characters"""

        # Build context from last 3 turns
        context_parts = []
        
        if case_meta:
            context_parts.append(f"CASE METADATA: {case_meta.to_context_string()}")
        
        if history:
            last_turns = [t for t in history[-3:] if t.get("role") in ("user", "assistant") and t.get("content")]
            if last_turns:
                hist_lines = []
                for t in last_turns:
                    role = "User" if t.get("role") == "user" else "Assistant"
                    content = str(t.get("content", "")).strip()[:300]
                    if content:
                        hist_lines.append(f"{role}: {content}")
                if hist_lines:
                    context_parts.append("RECENT CONVERSATION:\n" + "\n".join(hist_lines))
        
        context_block = "\n\n".join(context_parts) if context_parts else "No prior context."
        
        user_prompt = f"""Context:
{context_block}

Current Query: {query.strip()}

Rewritten Query:"""
        
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    
    async def rewrite(
        self,
        query: str,
        history: list[dict[str, Any]] | None = None,
        case_meta: CaseMetadata | None = None,
    ) -> RewriteResult:
        """
        Rewrite query with anaphora resolution.
        
        Args:
            query: Current user query
            history: Conversation history (last 3 turns used)
            case_meta: Active case metadata
            
        Returns:
            RewriteResult with rewritten query, source, latency
        """
        start_time = time.perf_counter()
        query = query.strip()
        
        if not query:
            return RewriteResult(
                rewritten_query=query,
                source="empty",
                latency_ms=0.0,
            )
        
        # Quick check: if query is long enough and has no anaphora indicators, return as-is
        words = query.lower().split()
        has_anaphora = any(w in self.ANAPHORA_INDICATORS for w in words)
        is_short = len(words) <= 8
        
        if not has_anaphora and not is_short:
            # Check if it contains section references (already specific)
            if self.SECTION_PATTERN.search(query):
                return RewriteResult(
                    rewritten_query=query,
                    source="passthrough",
                    latency_ms=round((time.perf_counter() - start_time) * 1000, 2),
                )
        
        # Check cache
        cache_key = self._cache_key(query, history, case_meta)
        cached = self._get_cached(cache_key)
        if cached:
            cached.latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return cached
        
        # Try LLM rewrite via LLMFactory
        llm = self._get_llm()
        if llm is not None:
            try:
                messages = self._build_rewrite_prompt(query, history, case_meta)
                rewritten = await asyncio.wait_for(
                    llm.generate_with_messages(
                        messages,
                        max_tokens=200,
                        temperature=0.0,
                    ),
                    timeout=3.0,
                )
                if rewritten and isinstance(rewritten, str):
                    rewritten = rewritten.strip()
                    # Validate: not empty, not drastically different length
                    if rewritten and len(rewritten) <= 500:
                        result = RewriteResult(
                            rewritten_query=rewritten,
                            source="llm",
                            latency_ms=round((time.perf_counter() - start_time) * 1000, 2),
                        )
                        self._set_cache(cache_key, result)
                        return result
            except Exception as exc:
                logger.debug("LLM query rewrite failed: %s", exc)
        
        # Fallback: keyword extraction + case metadata fusion
        keywords = self._extract_keywords(query)
        if case_meta and case_meta.parties:
            # Add party names to keywords
            party_str = " ".join(case_meta.parties[:3])
            keywords = f"{keywords} {party_str}"
        if case_meta and case_meta.primary_sections:
            sec_str = " ".join(case_meta.primary_sections[:5])
            keywords = f"{keywords} {sec_str}"
        
        result = RewriteResult(
            rewritten_query=keywords.strip() or query,
            source="keyword_fallback",
            latency_ms=round((time.perf_counter() - start_time) * 1000, 2),
        )
        self._set_cache(cache_key, result)
        return result
    
    def clear_cache(self) -> None:
        """Clear the rewrite cache."""
        self._cache.clear()
    
    def cache_stats(self) -> dict[str, Any]:
        """Return cache statistics."""
        now = time.time()
        valid = sum(1 for _, ts in self._cache.values() if now - ts < self.cache_ttl_seconds)
        return {
            "size": len(self._cache),
            "valid_entries": valid,
            "max_size": self.max_cache_size,
            "ttl_seconds": self.cache_ttl_seconds,
        }


# Global singleton instance
_query_rewriter: Optional[QueryRewriter] = None


def get_query_rewriter() -> QueryRewriter:
    """Get or create the global query rewriter instance."""
    global _query_rewriter
    if _query_rewriter is None:
        _query_rewriter = QueryRewriter()
    return _query_rewriter