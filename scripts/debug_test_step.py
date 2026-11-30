import os
import sys
import time

os.environ["ENVIRONMENT"] = "testing"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-32-bytes-long-for-testing"

print("1. Importing app...", flush=True)
t0 = time.time()
from backend.main import app
print(f"   App imported in {time.time()-t0:.2f}s", flush=True)

print("2. Creating TestClient...", flush=True)
t0 = time.time()
from fastapi.testclient import TestClient
client = TestClient(app, raise_server_exceptions=False)
print(f"   TestClient created in {time.time()-t0:.2f}s", flush=True)

print("3. Calling client.get('/health')...", flush=True)
t0 = time.time()
resp = client.get("/health")
print(f"   GET /health responded {resp.status_code} in {time.time()-t0:.2f}s", flush=True)
print(f"   Body: {resp.text}", flush=True)
print(f"   Headers: {dict(resp.headers)}", flush=True)
