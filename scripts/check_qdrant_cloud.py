import asyncio
from backend.vectorstore.qdrant_client import (
    create_qdrant_client,
    close_qdrant_client,
)

async def main():
    client = create_qdrant_client()
    try:
        result = await client.get_collections()
        print("SUCCESS: Connected to the real Qdrant server.")
        print("Collections returned:", len(result.collections))
        for collection in result.collections:
            print("-", collection.name)
    except Exception as exc:
        print(f"CONNECTION FAILED: {type(exc).__name__}")
        print("Check the endpoint, API key, network access, and cluster status.")
        raise
    finally:
        await close_qdrant_client(client)

asyncio.run(main())
