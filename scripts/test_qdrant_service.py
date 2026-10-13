import asyncio
import os
from uuid import uuid4

from backend.vectorstore.qdrant_client import (
    create_qdrant_client,
    close_qdrant_client,
    ensure_collection,
)
from backend.vectorstore.qdrant_service import (
    upsert_chunk,
    search_chunks,
    delete_document_chunks,
)

async def main():
    collection = f"kd_service_{uuid4().hex[:12]}"
    os.environ["QDRANT_COLLECTION_NAME"] = collection

    client = create_qdrant_client()
    created = False
    document_id = uuid4()
    case_id = uuid4()
    chunk_id = uuid4()

    try:
        await ensure_collection(client, vector_size=3)
        created = True
        print("PASS: Service collection initialized")

        await upsert_chunk(
            client,
            chunk_id=chunk_id,
            document_id=document_id,
            case_id=case_id,
            chunk_index=0,
            text="Temporary legal retrieval integration test",
            vector=[0.1, 0.2, 0.3],
            metadata={"test_run": True},
            model_name="synthetic-test",
            model_version="1",
        )
        print("PASS: qdrant_service.upsert_chunk")

        results = await search_chunks(
            client,
            query_vector=[0.1, 0.2, 0.3],
            limit=3,
            document_id=document_id,
        )
        assert any(str(p.id) == str(chunk_id) for p in results)
        print("PASS: qdrant_service.search_chunks")

        await delete_document_chunks(client, document_id)
        results_after = await search_chunks(
            client,
            query_vector=[0.1, 0.2, 0.3],
            limit=3,
            document_id=document_id,
        )
        assert not results_after
        print("PASS: qdrant_service.delete_document_chunks")

        print("\nRESULT: All service-level integration checks passed.")

    finally:
        try:
            if created:
                await client.delete_collection(collection_name=collection)
                print("Cleanup: Temporary collection removed")
        finally:
            await close_qdrant_client(client)

asyncio.run(main())
