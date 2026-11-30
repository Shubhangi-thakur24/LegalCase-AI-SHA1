from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Set

import logging

rag_logger = logging.getLogger("rag")

# Bilingual tokenizer - handles both Devanagari (Hindi) and Latin (English) scripts
_DEVNAGARI_RE = re.compile(r"[\u0900-\u097F]+")
_LATIN_RE = re.compile(r"[A-Za-z0-9]+")
_TOKEN_RE = re.compile(r"[\w\u0900-\u097F]+")

# Cross-lingual term mappings for IPC <-> BNS, CrPC <-> BNSS
STATUTORY_CROSSWALK = {
    # IPC -> BNS
    "302": "103",   # Murder
    "304": "105",   # Culpable homicide
    "307": "109",   # Attempt to murder
    "323": "115",   # Voluntarily causing hurt
    "324": "116",   # Voluntarily causing hurt by dangerous weapons
    "325": "117",   # Voluntarily causing grievous hurt
    "326": "118",   # Voluntarily causing grievous hurt by dangerous weapons
    "354": "74",    # Assault on woman to outrage modesty
    "354A": "75",   # Sexual harassment
    "354B": "76",   # Assault with intent to disrobe
    "354C": "77",   # Voyeurism
    "354D": "78",   # Stalking
    "376": "63",    # Rape
    "376D": "70",   # Gang rape
    "379": "303",   # Theft
    "380": "304",   # Theft in dwelling
    "384": "308",   # Extortion
    "392": "309",   # Robbery
    "395": "310",   # Dacoity
    "406": "316",   # Criminal breach of trust
    "420": "318",   # Cheating
    "467": "336",   # Forgery
    "468": "337",   # Forgery for cheating
    "471": "340",   # Using forged document
    "498A": "85",   # Cruelty by husband/relatives
    "497": "84",    # Adultery (decriminalized)
    "124A": "150",  # Sedition (now subversive activities)
    "153A": "196",  # Promoting enmity
    "295A": "295",  # Deliberate acts to outrage religious feelings
    "34": "3",      # Common intention
    "149": "189",   # Unlawful assembly
    "506": "351",   # Criminal intimidation
    "511": "110",   # Attempt to commit offences
    
    # CrPC -> BNSS
    "154": "173",   # FIR
    "156": "175",   # Police investigation
    "161": "180",   # Police examination of witnesses
    "164": "183",   # Magistrate recording confession/statement
    "173": "193",   # Charge sheet
    "41": "35",     # Arrest without warrant
    "41A": "35",    # Notice of appearance
    "41B": "36",    # Arrest procedure
    "41D": "37",    # Right to lawyer
    "437": "480",   # Bail (non-bailable)
    "438": "482",   # Anticipatory bail
    "439": "483",   # Special bail powers
    "482": "528",   # Inherent powers of HC
    "313": "342",   # Accused statement
    "319": "348",   # Summon additional accused
    "320": "349",   # Compounding of offences
    "378": "409",   # Appeal
    "397": "418",   # Revision
    "433": "484",   # Suspension/remission
    "433A": "485",  # Life imprisonment restrictions
    
    # Hindi terms
    "धारा": "section",
    "धाराएँ": "sections",
    "अनुच्छेद": "article",
    "सज़ा": "punishment",
    "जुर्माना": "fine",
    "अपराध": "offence",
    "आरोप": "charge",
    "गवाह": "witness",
    "बयान": "statement",
    "पंचनामा": "panchnama",
    "प्राथमिकी": "fir",
    "चार्जशीट": "charge_sheet",
    "जमानत": "bail",
    "अग्रिम": "anticipatory",
    "मुकदमा": "case",
    "न्यायालय": "court",
    "न्यायाधीश": "judge",
    "वादी": "petitioner",
    "प्रतिवादी": "respondent",
    "अभियुक्त": "accused",
    "थाना": "police_station",
    "गिरफ्तारी": "arrest",
    "वारंट": "warrant",
}


class BilingualKeywordSearch:
    """BM25 keyword search with bilingual (Hindi + English) support and cross-lingual term expansion."""

    K1 = 1.5
    B = 0.75
    MAX_CHUNKS = 50000

    def __init__(
        self,
        chunks: Optional[List[Dict[str, Any]]] = None,
        backend_retriever: Optional[Any] = None,
    ) -> None:
        self._chunks: Dict[str, Dict[str, Any]] = {}
        self._doc_freq: Dict[str, int] = {}
        self._doc_len: Dict[str, int] = {}
        self._total_len = 0
        self._backend = backend_retriever
        self._expanded_terms_cache: Dict[str, List[str]] = {}

        if chunks:
            self.index_chunks(chunks)

    def _tokenize(self, text: str) -> List[str]:
        """Bilingual tokenization - extracts both Devanagari and Latin tokens."""
        if not text:
            return []
        
        # Extract Devanagari words (Hindi)
        devanagari_tokens = _DEVNAGARI_RE.findall(text)
        
        # Extract Latin words (English/numbers)
        latin_tokens = _LATIN_RE.findall(text.lower())
        
        # Combine and deduplicate
        all_tokens = devanagari_tokens + latin_tokens
        return all_tokens

    def _expand_query_terms(self, query_tokens: List[str]) -> List[str]:
        """Expand query terms with cross-lingual statutory crosswalk mappings."""
        expanded = set(query_tokens)
        
        for token in query_tokens:
            # Check if token matches a statutory section number
            for src, tgt in STATUTORY_CROSSWALK.items():
                if token == src or token.lower() == src.lower():
                    expanded.add(tgt)
                if token == tgt or token.lower() == tgt.lower():
                    expanded.add(src)
            
            # Check for section patterns like "section 302", "sec 302", "धारा 302"
            section_match = re.match(r"^(?:section|sec|धारा)\s*(\d+[A-Za-z]?)$", token, re.IGNORECASE)
            if section_match:
                num = section_match.group(1)
                if num in STATUTORY_CROSSWALK:
                    expanded.add(STATUTORY_CROSSWALK[num])
        
        return list(expanded)

    def _avgdl(self) -> float:
        if not self._doc_len:
            return 0.0
        return self._total_len / len(self._doc_len)

    def _retract(self, chunk: Dict[str, Any]) -> None:
        chunk_id = str(chunk.get("chunk_id", ""))
        self._total_len -= self._doc_len.pop(chunk_id, 0)

        for token in set(self._tokenize(str(chunk.get("text", "")))):
            remaining = self._doc_freq.get(token, 0) - 1
            if remaining <= 0:
                self._doc_freq.pop(token, None)
            else:
                self._doc_freq[token] = remaining

    def index_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """Add or replace chunks in the in-memory BM25 index with bilingual support."""
        indexed = 0

        for chunk in chunks:
            if not isinstance(chunk, dict):
                continue

            chunk_id = str(chunk.get("chunk_id", ""))
            text = chunk.get("text")

            if not chunk_id or not isinstance(text, str) or not text.strip():
                continue

            if chunk_id not in self._chunks and len(self._chunks) >= self.MAX_CHUNKS:
                rag_logger.warning("BilingualKeywordSearch reached capacity limit (%d chunks)", self.MAX_CHUNKS)
                break

            if chunk_id in self._chunks:
                self._retract(self._chunks[chunk_id])

            normalized = dict(chunk)
            normalized["chunk_id"] = chunk_id
            normalized["text"] = text.strip()

            # Bilingual tokenization
            tokens = self._tokenize(text)
            self._chunks[chunk_id] = normalized
            self._doc_len[chunk_id] = len(tokens)
            self._total_len += len(tokens)

            # Document frequency counts a term once per chunk
            for token in set(tokens):
                self._doc_freq[token] = self._doc_freq.get(token, 0) + 1

            indexed += 1

        rag_logger.info(
            "Bilingual keyword chunks indexed",
            extra={"operation": "bilingual_keyword_index", "count": indexed},
        )
        return indexed

    def remove_document(self, document_id: str) -> int:
        """Remove all indexed chunks belonging to a document."""
        target_document_id = str(document_id)

        chunk_ids = [
            chunk_id
            for chunk_id, chunk in self._chunks.items()
            if str(chunk.get("document_id", "")) == target_document_id
        ]

        for chunk_id in chunk_ids:
            chunk = self._chunks.pop(chunk_id)
            self._retract(chunk)

        if chunk_ids:
            rag_logger.info(
                "Bilingual keyword document chunks removed",
                extra={
                    "operation": "bilingual_keyword_index_remove",
                    "document_id": target_document_id,
                    "count": len(chunk_ids),
                },
            )

        return len(chunk_ids)

    def remove_case(self, case_id: str) -> int:
        """Remove all indexed chunks belonging to a case."""
        target_case_id = str(case_id).strip()
        chunk_ids = [
            chunk_id
            for chunk_id, chunk in self._chunks.items()
            if str(chunk.get("case_id", "")).strip() == target_case_id
        ]
        for chunk_id in chunk_ids:
            chunk = self._chunks.pop(chunk_id)
            self._retract(chunk)

        if chunk_ids:
            rag_logger.info(
                "Bilingual keyword case chunks removed",
                extra={
                    "operation": "bilingual_keyword_case_remove",
                    "case_id": target_case_id,
                    "count": len(chunk_ids),
                },
            )
        return len(chunk_ids)

    def _bm25(self, query_tokens: List[str], chunk_id: str) -> float:
        total_docs = len(self._doc_len)
        average_length = self._avgdl()

        if not total_docs or average_length <= 0:
            return 0.0

        chunk = self._chunks[chunk_id]
        tokens = self._tokenize(str(chunk.get("text", "")))

        frequencies: Dict[str, int] = {}
        for token in tokens:
            frequencies[token] = frequencies.get(token, 0) + 1

        length = self._doc_len.get(chunk_id, len(tokens))
        score = 0.0

        for token in set(query_tokens):
            df = self._doc_freq.get(token, 0)
            frequency = frequencies.get(token, 0)

            if df == 0 or frequency == 0:
                continue

            inverse_frequency = math.log(
                1 + (total_docs - df + 0.5) / (df + 0.5)
            )

            denominator = frequency + self.K1 * (
                1 - self.B + self.B * length / average_length
            )

            score += inverse_frequency * (
                frequency * (self.K1 + 1)
            ) / denominator

        return score

    @staticmethod
    def _matches_scope(
        chunk: Dict[str, Any],
        *,
        case_id: Optional[str],
        document_id: Optional[str],
        page: Optional[int],
        language: Optional[str],
        document_type: Optional[str],
        tenant_id: Optional[str],
        workspace_id: Optional[str],
        allowed_document_ids: Optional[Set[str]],
    ) -> bool:
        if case_id is not None and str(chunk.get("case_id", "")) != case_id:
            return False

        if document_id is not None:
            if str(chunk.get("document_id", "")) != document_id:
                return False

        if allowed_document_ids is not None:
            if str(chunk.get("document_id", "")) not in allowed_document_ids:
                return False

        if page is not None and chunk.get("page_number") != page:
            return False

        if language is not None and chunk.get("language") != language:
            return False

        if tenant_id is not None:
            if str(chunk.get("tenant_id", "")) != tenant_id:
                return False

        if workspace_id is not None:
            if str(chunk.get("workspace_id", "")) != workspace_id:
                return False

        if document_type is not None:
            actual_type = chunk.get("document_type")
            metadata = chunk.get("metadata") or {}
            if actual_type is None and isinstance(metadata, dict):
                actual_type = metadata.get("document_type")
            if actual_type != document_type:
                return False

        return True

    def search(
        self,
        query: str,
        case_id: Optional[str] = None,
        document_id: Optional[str] = None,
        page: Optional[int] = None,
        language: Optional[str] = None,
        document_type: Optional[str] = None,
        tenant_id: Optional[str] = None,
        workspace_id: Optional[str] = None,
        top_k: int = 5,
        allowed_document_ids: Optional[Set[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Return BM25-ranked chunks with bilingual query expansion."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")

        if allowed_document_ids is not None and not allowed_document_ids:
            return []

        # Bilingual tokenization with cross-lingual expansion
        query_tokens = self._tokenize(query)
        expanded_tokens = self._expand_query_terms(query_tokens)
        
        if not query_tokens:
            return []

        scored: List[tuple[float, Dict[str, Any]]] = []

        for chunk_id, chunk in self._chunks.items():
            if not self._matches_scope(
                chunk,
                case_id=case_id,
                document_id=document_id,
                page=page,
                language=language,
                document_type=document_type,
                tenant_id=tenant_id,
                workspace_id=workspace_id,
                allowed_document_ids=allowed_document_ids,
            ):
                continue

            # Score using expanded query tokens
            score = self._bm25(expanded_tokens, chunk_id)
            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda pair: pair[0], reverse=True)

        results: List[Dict[str, Any]] = []
        for rank, (score, chunk) in enumerate(scored[:top_k], start=1):
            results.append(
                {
                    **chunk,
                    "score": round(score, 4),
                    "rank": rank,
                    "page_number": chunk.get("page_number"),
                    "paragraph_index": chunk.get("paragraph_index"),
                }
            )

        return results


# Backward compatibility alias
KeywordSearch = BilingualKeywordSearch

__all__ = ["BilingualKeywordSearch", "KeywordSearch"]
