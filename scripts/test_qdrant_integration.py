import asyncio
from uuid import uuid4

from qdrant_client import models
from backend.vectorstore.qdrant_client import (
    create_qdrant_client,
    close_qdrant_client,
)

async def main():
    client = create_qdrant_client()
    collection = f"kd_integration_{uuid4().hex[:12]}"
    point_id = str(uuid4())
    collection_created = False

    try:
        # Verify live Cloud access.
        await client.get_collections()
        print("PASS: Real Qdrant Cloud connection")

        # Create an isolated temporary collection.
        await client.create_collection(
            collection_name=collection,
            vectors_config=models.VectorParams(
                size=3,
                distance=models.Distance.COSINE,
            ),
        )
        collection_created = True
        print("PASS: Temporary collection created")

        # Insert a real point into the remote service.
        vector = [0.1, 0.2, 0.3]
        await client.upsert(
            collection_name=collection,
            points=[
                models.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        "test": True,
                        "purpose": "qdrant_integration_verification",
                    },
                )
            ],
            wait=True,
        )

        stored = await client.retrieve(
            collection_name=collection,
            ids=[point_id],
            with_payload=True,
            with_vectors=True,
        )
        assert len(stored) == 1, "Inserted point was not retrieved"
        assert stored[0].payload["test"] is True
        assert stored[0].vector is not None
        print("PASS: Point inserted and retrieved")

        # Search for the vector against the live collection.
        result = await client.query_points(
            collection_name=collection,
            query=vector,
            limit=1,
            with_payload=True,
        )
        assert result.points, "Vector search returned no results"
        assert str(result.points[0].id) == point_id
        print("PASS: Similarity search returned the inserted point")

        # Delete the point and verify it is gone.
        await client.delete(
            collection_name=collection,
            points_selector=models.PointIdsList(points=[point_id]),
            wait=True,
        )
        remaining = await client.retrieve(
            collection_name=collection,
            ids=[point_id],
        )
        assert not remaining, "Deleted point still exists"
        print("PASS: Point deleted and absence verified")

        print("\nRESULT: All live Qdrant integration checks passed.")

    finally:
        try:
            if collection_created:
                await client.delete_collection(collection_name=collection)
                print("Cleanup: Temporary collection removed")
        finally:
            await close_qdrant_client(client)

asyncio.run(main())
