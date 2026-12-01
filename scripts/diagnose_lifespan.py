import time
import os
import asyncio

os.environ["ENVIRONMENT"] = "testing"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-32-bytes-long-for-testing"

t0 = time.perf_counter()
print("1. Importing backend.main...")
import backend.main
print(f"   Done in {time.perf_counter() - t0:.2f}s")

t1 = time.perf_counter()
print("2. Starting lifespan...")
async def test_lifespan():
    async with backend.main.lifespan(backend.main.app):
        print("   Lifespan entered!")
asyncio.run(test_lifespan())
print(f"   Done in {time.perf_counter() - t1:.2f}s")
