"""Retrieval quality evaluation for LegalCase AI bilingual RAG pipeline."""

from __future__ import annotations

import json
from typing import Any

from backend.documents.chunker import chunk_text
from backend.rag.retrieval.keyword_search import KeywordSearch
from backend.legal_research.reranker import Reranker
from backend.legal_research.fusion import FusionEngine


# Representative bilingual test dataset of legal documents and benchmark queries
BENCHMARK_DOCUMENTS = [
    {
        "chunk_id": "chunk-bns-103",
        "case_id": "case-eval-1",
        "document_id": "doc-bns-1",
        "language": "en",
        "text": (
            "Section 103 of Bharatiya Nyaya Sanhita, 2023 (BNS) defines punishment for murder. "
            "Whoever commits murder shall be punished with death or imprisonment for life, and shall also be liable to fine. "
            "The statutory ingredients require establishing actus reus causing death and mens rea under clause (a), (b), or (c)."
        ),
    },
    {
        "chunk_id": "chunk-bail-483",
        "case_id": "case-eval-1",
        "document_id": "doc-bail-1",
        "language": "en",
        "text": (
            "Special powers of High Court or Court of Session regarding bail under Section 483 BNSS 2023 "
            "(corresponding to Section 439 CrPC 1973). The accused has been in custody for 120 days, charge-sheet is filed, "
            "and there are no criminal antecedents. Principle of parity and Arnesh Kumar guidelines apply."
        ),
    },
    {
        "chunk_id": "chunk-witness-pw1",
        "case_id": "case-eval-1",
        "document_id": "doc-wit-1",
        "language": "en",
        "text": (
            "Witness deposition of PW-1 Ramesh Chandra: In cross-examination, witness admitted that the incident occurred at night "
            "without street lighting. The recovery memo panchnama was not signed by independent local witnesses."
        ),
    },
    {
        "chunk_id": "chunk-hi-zamanat",
        "case_id": "case-eval-1",
        "document_id": "doc-hi-1",
        "language": "hi",
        "text": (
            "अभियुक्त की नियमित जमानत याचिका धारा 483 बीएनएसएस (धारा 439 सीआरपीसी) के तहत प्रस्तुत की गई है। "
            "आरोपी के विरुद्ध कोई पूर्व आपराधिक इतिहास नहीं है। आरोप पत्र (चार्जशीट) सक्षम न्यायालय में दाखिल हो चुका है। "
            "अभियुक्त विचारण के दौरान सभी शर्तों का पालन करने को तत्पर है।"
        ),
    },
    {
        "chunk_id": "chunk-hi-dhara420",
        "case_id": "case-eval-1",
        "document_id": "doc-hi-2",
        "language": "hi",
        "text": (
            "प्राथमिकी (एफआईआर) संख्या 142/2024 अंतर्गत धारा 420, 406, 120B भारतीय दंड संहिता (आईपीसी)। "
            "शिकायतकर्ता का आरोप है कि अनुबंध के तहत अग्रिम धनराशि प्राप्त कर निर्माण कार्य पूर्ण नहीं किया गया। "
            "यह विवाद पूर्णतः सिविल प्रकृति का संविदा उल्लंघन है, जिसमें आपराधिक कपट सिद्ध नहीं होता।"
        ),
    },
    {
        "chunk_id": "chunk-hi-sakshi",
        "case_id": "case-eval-1",
        "document_id": "doc-hi-3",
        "language": "hi",
        "text": (
            "गवाह संख्या 2 (साक्षी) का न्यायालय में बयान: जिरह के दौरान गवाह ने स्वीकार किया कि उसने घटनास्थल पर आरोपी को नहीं देखा था। "
            "पुलिस द्वारा अभियोजन पक्ष के कहने पर बयान दर्ज किया गया था।"
        ),
    },
]

BENCHMARK_QUERIES = [
    # English Queries
    {
        "query": "What are the statutory ingredients of murder under Section 103 BNS?",
        "expected_chunk_ids": ["chunk-bns-103"],
        "language": "en",
    },
    {
        "query": "Grounds for regular bail under Section 483 BNSS and Section 439 CrPC",
        "expected_chunk_ids": ["chunk-bail-483"],
        "language": "en",
    },
    {
        "query": "What did witness PW-1 depose in cross-examination regarding visibility and panchnama?",
        "expected_chunk_ids": ["chunk-witness-pw1"],
        "language": "en",
    },
    # Hindi Queries
    {
        "query": "अभियुक्त की नियमित जमानत के आधार क्या हैं?",
        "expected_chunk_ids": ["chunk-hi-zamanat"],
        "language": "hi",
    },
    {
        "query": "एफआईआर धारा 420 आईपीसी सिविल विवाद और संविदा उल्लंघन",
        "expected_chunk_ids": ["chunk-hi-dhara420"],
        "language": "hi",
    },
    {
        "query": "साक्षी का जिरह में बयान और गवाह की गवाही",
        "expected_chunk_ids": ["chunk-hi-sakshi"],
        "language": "hi",
    },
]


def evaluate_retrieval(top_k: int = 5) -> dict[str, Any]:
    """Evaluate retrieval quality (Recall@K, MRR, Precision@K) across Hindi and English benchmark queries."""
    keyword_search = KeywordSearch()
    keyword_search.index_chunks(BENCHMARK_DOCUMENTS)
    reranker = Reranker()

    lexical_hits_at_k = 0
    reranked_hits_at_k = 0
    total_reciprocal_rank = 0.0
    queries_evaluated = len(BENCHMARK_QUERIES)

    query_evaluations: list[dict[str, Any]] = []

    for item in BENCHMARK_QUERIES:
        query = item["query"]
        expected_ids = set(item["expected_chunk_ids"])
        lang = item["language"]

        # 1. Lexical BM25 retrieval
        raw_results = keyword_search.search(
            query=query,
            case_id="case-eval-1",
            top_k=top_k * 2,
        )

        lexical_top_ids = [r.get("chunk_id") for r in raw_results[:top_k]]
        lexical_hit = bool(expected_ids.intersection(lexical_top_ids))
        if lexical_hit:
            lexical_hits_at_k += 1

        # 2. Rerank candidates
        reranked = reranker.rerank(raw_results, top_k=top_k, query=query)
        reranked_top_ids = [r.get("chunk_id") for r in reranked[:top_k]]
        reranked_hit = bool(expected_ids.intersection(reranked_top_ids))
        if reranked_hit:
            reranked_hits_at_k += 1

        # Compute Reciprocal Rank for expected chunk
        rr = 0.0
        for rank, cid in enumerate(reranked_top_ids, start=1):
            if cid in expected_ids:
                rr = 1.0 / rank
                break
        total_reciprocal_rank += rr

        query_evaluations.append({
            "query": query,
            "language": lang,
            "expected": list(expected_ids),
            "retrieved_top": reranked_top_ids[:3],
            "hit_at_k": reranked_hit,
            "reciprocal_rank": round(rr, 3),
        })

    recall_at_k = round(reranked_hits_at_k / queries_evaluated, 3)
    mrr = round(total_reciprocal_rank / queries_evaluated, 3)
    lexical_recall = round(lexical_hits_at_k / queries_evaluated, 3)

    return {
        "benchmark_queries_count": queries_evaluated,
        "languages": ["en", "hi"],
        "top_k": top_k,
        "metrics": {
            "lexical_recall_at_5": lexical_recall,
            "reranked_recall_at_5": recall_at_k,
            "mrr": mrr,
        },
        "query_evaluations": query_evaluations,
    }


if __name__ == "__main__":
    results = evaluate_retrieval()
    print(json.dumps(results, indent=2, ensure_ascii=False))
