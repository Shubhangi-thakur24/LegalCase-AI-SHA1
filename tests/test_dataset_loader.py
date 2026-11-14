import asyncio
import pytest
from backend.knowledge_graph.datasets.legal_corpus_loader import LegalCorpusLoader
from backend.knowledge_graph.batch_ingestor import BatchKnowledgeGraphIngestor


def test_legal_corpus_loader_authentic_records():
    loader = LegalCorpusLoader()
    records = loader.load_corpus(limit=50)

    assert len(records) > 0

    # Verify presence of statutory provisions
    statutes = [r for r in records if r.source_type == "STATUTE"]
    assert len(statutes) >= 10
    act_codes = {r.act_code for r in statutes}
    assert "CONST" in act_codes
    assert "IPC" in act_codes
    assert "CrPC" in act_codes
    assert "NIA" in act_codes

    # Verify bilingual presence
    ipc_302 = next(r for r in statutes if r.act_code == "IPC" and "302" in r.section_number)
    assert "Indian Penal Code" in ipc_302.title_en
    assert "भारतीय दंड संहिता" in ipc_302.title_hi

    # Verify presence of landmark precedents
    precedents = [r for r in records if r.source_type == "JUDGMENT"]
    assert len(precedents) >= 5
    citations = {p.citation for p in precedents}
    assert "AIR 1973 SC 1461" in citations
    assert "(2018) 10 SCC 1" in citations


def test_batch_knowledge_graph_ingestor():
    loader = LegalCorpusLoader()
    records = loader.load_corpus(limit=100)
    ingestor = BatchKnowledgeGraphIngestor()

    # Run ingest in a standard coroutine runner without hanging
    def run_coro(coro):
        try:
            coro.send(None)
        except StopIteration as e:
            return e.value

    counts = run_coro(ingestor.ingest_records(records))

    assert counts["statutes"] > 0
    assert counts["sections"] > 0
    assert counts["precedents"] > 0

    graph = ingestor.get_cached_graph()
    assert len(graph["nodes"]) > 0
    assert len(graph["links"]) > 0

    node_types = {n["type"] for n in graph["nodes"]}
    assert "Statute" in node_types
    assert "Section" in node_types
    assert "Precedent" in node_types


if __name__ == "__main__":
    test_legal_corpus_loader_authentic_records()
    test_batch_knowledge_graph_ingestor()
    print("ALL DATASET LOADER & INGESTION TESTS PASSED!")
