import os
from pathlib import Path

backend_dir = Path("backend")
heavy_terms = ["embedding_service", "transformers", "torch", "spacy"]

findings = []
for p in backend_dir.rglob("*.py"):
    try:
        content = p.read_text(encoding="utf-8")
        for i, line in enumerate(content.splitlines(), 1):
            sline = line.strip()
            if sline.startswith("import ") or sline.startswith("from "):
                for term in heavy_terms:
                    if term in sline:
                        rel = p.relative_to(Path("."))
                        findings.append((str(rel), i, sline))
    except Exception:
        pass

print(f"Total top-level heavy imports found: {len(findings)}", flush=True)
for rel, i, line in findings:
    print(f"  {rel}:{i} -> {line}", flush=True)
