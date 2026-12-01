import time

modules = [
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
    "backend.api.history",
    "backend.api.knowledge_graph",
    "backend.knowledge_graph.router",
]

for mod in modules:
    t0 = time.time()
    print(f"Importing {mod}...", end="", flush=True)
    __import__(mod)
    print(f" done in {time.time()-t0:.2f}s", flush=True)

print("All imports tested successfully!", flush=True)
