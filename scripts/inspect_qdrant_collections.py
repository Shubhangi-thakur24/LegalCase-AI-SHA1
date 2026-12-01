import asyncio
from backend.vectorstore.qdrant_client import (
    create_qdrant_client,
    close_qdrant_client,
)

async def main():
    client = create_qdrant_client()
    try:
        for name in ("legal_chunks", "test_chunks"):
            try:
                info = await client.get_collection(name)
                print(f"\nCollection: {name}")
                print("Points:", info.points_count)
                print("Status:", info.status)
                print("Vector configuration:", info.config.params.vectors)
            except Exception as exc:
                print(f"{name}: inspection failed ({type(exc).__name__})")
                raise
    finally:
        await close_qdrant_client(client)

asyncio.run(main())
