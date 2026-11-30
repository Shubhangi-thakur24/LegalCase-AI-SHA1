import os
import asyncio

os.environ["ENVIRONMENT"] = "testing"

from backend.main import app, lifespan

async def main():
    print("Entering lifespan directly...", flush=True)
    async with lifespan(app):
        print("Inside lifespan context!", flush=True)
    print("Exited lifespan context successfully!", flush=True)

asyncio.run(main())
