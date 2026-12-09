import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.main import app
from starlette.routing import Route, Mount
from fastapi.routing import APIRoute

def extract_routes(route_list, prefix=""):
    flat = []
    for r in route_list:
        if isinstance(r, (APIRoute, Route)):
            methods = sorted(list(getattr(r, "methods", [])))
            path = prefix + getattr(r, "path", "")
            status_code = getattr(r, "status_code", None)
            resp_model = getattr(r, "response_model", None)
            resp_name = getattr(resp_model, "__name__", str(resp_model)) if resp_model else "None"
            endpoint = getattr(r, "endpoint", None)
            ep_name = f"{getattr(endpoint, '__module__', '')}.{getattr(endpoint, '__name__', '')}" if endpoint else ""
            flat.append({
                "path": path,
                "methods": methods,
                "status_code": status_code,
                "response_model": resp_name,
                "endpoint": ep_name,
                "name": getattr(r, "name", ""),
            })
        elif hasattr(r, "routes"):
            sub_prefix = prefix + (getattr(r, "path", "") or "")
            flat.extend(extract_routes(r.routes, sub_prefix))
        elif hasattr(r, "app") and hasattr(r.app, "routes"):
            sub_prefix = prefix + (getattr(r, "path", "") or "")
            flat.extend(extract_routes(r.app.routes, sub_prefix))
    return flat

routes = extract_routes(app.routes)
routes.sort(key=lambda x: (x["path"], x["methods"]))

print(f"Total operational endpoints in backend: {len(routes)}\n", flush=True)
for r in routes:
    methods_str = ",".join(r["methods"])
    print(f"{methods_str:<10} {r['path']:<60} status={str(r['status_code']):<4} resp={r['response_model']:<25} {r['endpoint']}", flush=True)
