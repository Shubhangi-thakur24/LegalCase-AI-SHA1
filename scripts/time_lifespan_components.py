import sys
import time
import os
import asyncio

os.environ["ENVIRONMENT"] = "testing"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-32-bytes-long-for-testing"

print("1. Loading config...", flush=True)
from backend.core.config import get_settings
settings = get_settings()
print(f"   settings: redis_url={settings.redis_url}, qdrant_url={settings.qdrant_url}", flush=True)

print("2. Testing Redis...", flush=True)
t0 = time.time()
from backend.core.redis_client import create_redis_client, check_redis_connection
rc = create_redis_client()
async def check_r():
    res = await check_redis_connection(rc)
    print(f"   Redis check: {res} in {time.time()-t0:.2f}s", flush=True)
    await rc.aclose()
asyncio.run(check_r())

print("3. Testing Qdrant...", flush=True)
t0 = time.time()
from backend.vectorstore.qdrant_client import create_qdrant_client, check_qdrant_connection
qc = create_qdrant_client()
async def check_q():
    res = await check_qdrant_connection(qc)
    print(f"   Qdrant check: {res} in {time.time()-t0:.2f}s", flush=True)
    await qc.close()
asyncio.run(check_q())

print("4. Testing Neo4j...", flush=True)
t0 = time.time()
from backend.knowledge_graph.connection import verify_neo4j_connection
async def check_n():
    res = await verify_neo4j_connection()
    print(f"   Neo4j check: {res} in {time.time()-t0:.2f}s", flush=True)
asyncio.run(check_n())

print("5. Testing DB resilience...", flush=True)
t0 = time.time()
from backend.database.resilience import check_postgres_socket
res = check_postgres_socket()
print(f"   check_postgres_socket: {res} in {time.time()-t0:.2f}s", flush=True)
