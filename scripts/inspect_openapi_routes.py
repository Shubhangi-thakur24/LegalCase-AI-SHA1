import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.main import app

openapi = app.openapi()
paths = openapi.get("paths", {})

results = []
for path, methods in paths.items():
    for method, spec in methods.items():
        if method.lower() not in {"get", "post", "put", "delete", "patch", "options", "head"}:
            continue
        responses = spec.get("responses", {})
        status_codes = list(responses.keys())
        tags = spec.get("tags", [])
        operation_id = spec.get("operationId", "")
        summary = spec.get("summary", "")
        security = spec.get("security", [])
        request_body = spec.get("requestBody", {})
        has_body = bool(request_body)
        parameters = spec.get("parameters", [])
        param_names = [p.get("name") for p in parameters]
        
        results.append({
            "path": path,
            "method": method.upper(),
            "status_codes": status_codes,
            "tags": tags,
            "operation_id": operation_id,
            "security": security,
            "has_body": has_body,
            "params": param_names,
        })

results.sort(key=lambda x: (x["path"], x["method"]))

with open("scratch_openapi_routes.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print(f"Total OpenAPI endpoints: {len(results)}", flush=True)
for r in results:
    statuses = ",".join(r["status_codes"])
    sec = "AUTH" if r["security"] else "OPEN"
    print(f"{r['method']:<7} {r['path']:<55} [{sec:<4}] statuses=[{statuses}]", flush=True)
