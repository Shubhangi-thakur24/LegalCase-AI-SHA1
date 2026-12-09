import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from backend.main import (
    health_router,
    qa_router,
    auth_router,
    cases_router,
    case_chat_router,
    courtroom_router,
    documents_router,
    documents_root_router,
    classification_router,
    ner_router,
    precedents_router,
    similar_cases_router,
    important_facts_router,
    ecourts_router,
    legal_sources_router,
    legal_research_router,
    web_research_router,
    kg_build_router,
    kg_web_router,
)
from backend.knowledge_graph.router import router as knowledge_graph_router

routers = [
    ("health", health_router),
    ("qa", qa_router),
    ("auth", auth_router),
    ("cases", cases_router),
    ("case_chat", case_chat_router),
    ("courtroom", courtroom_router),
    ("documents", documents_router),
    ("documents_root", documents_root_router),
    ("classification", classification_router),
    ("ner", ner_router),
    ("precedents", precedents_router),
    ("similar_cases", similar_cases_router),
    ("important_facts", important_facts_router),
    ("ecourts", ecourts_router),
    ("knowledge_graph", knowledge_graph_router),
    ("legal_sources", legal_sources_router),
    ("legal_research", legal_research_router),
    ("web_research", web_research_router),
    ("kg_build", kg_build_router),
    ("kg_web", kg_web_router),
]

for name, r in routers:
    test_app = FastAPI()
    test_app.include_router(r)
    try:
        test_app.openapi()
        print(f"[OK] {name}")
    except Exception as e:
        print(f"[FAILED] {name}: {type(e).__name__}: {e}")
