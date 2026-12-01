import sys
import time

modules = [
    "backend.core.config",
    "backend.core.logging",
    "backend.database.base",
    "backend.database.session",
    "backend.core.dependencies",
    "backend.api.auth",
    "backend.api.cases",
    "backend.api.case_chat",
    "backend.api.courtroom",
    "backend.api.classification",
    "backend.api.documents",
    "backend.api.ecourts",
    "backend.api.health",
    "backend.api.qa",
    "backend.api.legal_sources",
    "backend.api.important_facts",
    "backend.api.knowledge_graph_build",
    "backend.api.knowledge_graph_web",
    "backend.api.legal_research",
    "backend.api.ner",
    "backend.api.precedents",
    "backend.api.similar_cases",
    "backend.api.web_research",
    "backend.knowledge_graph.router",
]

for m in modules:
    print(f"Importing {m}...", flush=True)
    t0 = time.time()
    try:
        __import__(m)
        dt = time.time() - t0
        print(f"  [OK] {m} ({dt:.2f}s)", flush=True)
    except Exception as e:
        dt = time.time() - t0
        print(f"  [ERR] {m} ({dt:.2f}s): {e}", flush=True)
