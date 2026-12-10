"""Background worker for asynchronous legal document processing.

Consumes document processing tasks from the distributed Redis task queue,
executes OCR, text extraction, chunking, and vector embedding asynchronously,
and updates document status in the primary database.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import sys
from typing import Any
from uuid import UUID

from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.queue import task_queue
from backend.database.models import Case, Document
from backend.database.session import SessionLocal
from backend.documents.processing_service import process_stored_document
from backend.rag.embeddings.embedding_service import EmbeddingService
from backend.rag.retrieval.keyword_search import KeywordSearch
from backend.vectorstore.qdrant_client import close_qdrant_client, create_qdrant_client
from backend.vectorstore.qdrant_store import QdrantStore

logger = logging.getLogger(__name__)


async def execute_document_task(payload: dict[str, Any]) -> dict[str, Any]:
    """Execute asynchronous document extraction and indexing for a single document."""
    raw_doc_id = payload.get("document_id")
    raw_case_id = payload.get("case_id")
    if not raw_doc_id or not raw_case_id:
        raise ValueError("Task payload must include document_id and case_id")

    document_id = UUID(raw_doc_id) if isinstance(raw_doc_id, str) else raw_doc_id
    case_id = UUID(raw_case_id) if isinstance(raw_case_id, str) else raw_case_id

    async with SessionLocal() as db:
        document = await db.scalar(
            select(Document).where(Document.id == document_id, Document.case_id == case_id)
        )
        if document is None:
            raise ValueError(f"Document {document_id} not found in case {case_id}")

        # Update status to PROCESSING
        document.status = "PROCESSING"
        await db.commit()

        # Use the same configured embedding model and Qdrant schema as the API.
        embedding_service = await asyncio.to_thread(EmbeddingService)
        qdrant_client = create_qdrant_client()
        qdrant_store = QdrantStore(
            client=qdrant_client,
            vector_size=embedding_service.dimension,
        )
        keyword_search = KeywordSearch()
        entity_service = None
        try:
            from backend.agents.legal_entity.factory import get_pehchaan_service

            entity_service = get_pehchaan_service()
        except Exception as exc:
            logger.info("Legal entity extraction unavailable in worker (%s).", type(exc).__name__)

        try:
            processed = await process_stored_document(
                document_id=document_id,
                db=db,
                embedding_service=embedding_service,
                qdrant_store=qdrant_store,
                keyword_search=keyword_search,
                entity_service=entity_service,
            )

            # Keep graph extraction on the same ingestion path for API and
            # queue-driven processing. This deterministic updater does not
            # depend on the optional NER model.
            case = await db.scalar(select(Case).where(Case.id == case_id))
            if case is not None:
                from backend.knowledge_graph.incremental_updater import get_incremental_updater

                await get_incremental_updater().update_from_document(
                    document_id=str(document_id),
                    case_id=str(case_id),
                    case_title=case.title,
                    text=processed.normalized_text or processed.raw_text or "",
                    security_level=case.security_level,
                    language=processed.language or "en",
                )
            return {
                "document_id": str(document_id),
                "case_id": str(case_id),
                "status": processed.status if processed else "PROCESSED",
            }
        except Exception as exc:
            document.status = "FAILED"
            await db.commit()
            raise exc
        finally:
            await close_qdrant_client(qdrant_client)


async def run_worker(worker_id: str = "worker-1", stop_event: asyncio.Event | None = None) -> None:
    """Continuously poll the task queue and process background jobs."""
    logger.info("LegalCase document worker [%s] started.", worker_id)
    running = True

    while running:
        if stop_event and stop_event.is_set():
            logger.info("Worker [%s] received stop signal, shutting down.", worker_id)
            break

        try:
            task = await task_queue.dequeue(timeout=2.0)
            if task is None:
                continue

            task_id = task.get("task_id")
            task_name = task.get("task_name")
            payload = task.get("payload", {})

            logger.info("Worker [%s] picked up task %s (%s)", worker_id, task_id, task_name)

            if task_name == "process_document":
                try:
                    result = await execute_document_task(payload)
                    await task_queue.complete(task_id, result)
                    logger.info("Worker [%s] completed task %s successfully", worker_id, task_id)
                except Exception as exc:
                    logger.exception("Worker [%s] failed task %s: %s", worker_id, task_id, exc)
                    await task_queue.fail(task_id, str(exc))
            else:
                logger.warning("Unknown task type received: %s", task_name)
                await task_queue.fail(task_id, f"Unknown task type: {task_name}")

        except asyncio.CancelledError:
            running = False
        except Exception as exc:
            logger.exception("Worker [%s] encountered unexpected loop error: %s", worker_id, exc)
            await asyncio.sleep(1.0)


def main() -> None:
    """CLI entrypoint for standalone background worker process."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    stop_event = asyncio.Event()

    def _sig_handler(*_):
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _sig_handler)
        except (ValueError, AttributeError):
            pass

    try:
        loop.run_until_complete(run_worker(stop_event=stop_event))
    finally:
        loop.close()


if __name__ == "__main__":
    main()
