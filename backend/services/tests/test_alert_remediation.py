"""Tests for automatic system alert remediation and document classification recovery."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from backend.agents.document_classification.heuristics import predict_document_type
from backend.agents.document_classification.taxonomy import (
    LegalDocumentCategory,
    document_type_for_label,
    legal_category_for_label,
)
from backend.core.exception_handlers import RECENT_ERRORS, record_system_error
from backend.documents.processing_service import _document_type
from backend.services.alert_remediation import auto_remediate_system_alerts


def test_classification_helpers_and_document_type_recovery():
    """Verify heuristic & taxonomy helpers no longer crash document ingestion."""
    assert document_type_for_label("ORDER") == "order"
    assert document_type_for_label("WRIT_PETITION") == "writ"
    assert legal_category_for_label("ORDER") == LegalDocumentCategory.COURT_ORDER_JUDGMENT

    handoff = SimpleNamespace(document_label="COURT_ORDER_JUDGMENT")
    result = SimpleNamespace(normalized_text="Impugned Order dated 12.01.2026", text="")
    assert _document_type(handoff, result) == "judgment"

    match, matches = predict_document_type("INTERIM ORDER DATED 12.01.2026\nIT IS ORDERED THAT status quo.")
    assert match is not None
    assert match.document_type == "order"
    assert len(matches) >= 1


@pytest.mark.asyncio
async def test_auto_remediate_restores_clients_and_prunes_stale_errors():
    """Verify offline Redis/Qdrant clients reconnect cleanly and clear stale alerts."""
    RECENT_ERRORS.clear()
    record_system_error(source="Redis Service", message="Redis ping failed", level="warning", path="redis_cluster")
    record_system_error(source="Qdrant Vector Store", message="Qdrant unreachable", level="warning", path="qdrant")
    record_system_error(source="HTTP 500", message="Unrelated error", level="critical", path="/api/v1/other")

    app_state = SimpleNamespace(redis_client=None, redis_available=False, qdrant_client=None, qdrant_available=False)
    fake_db = SimpleNamespace(execute=AsyncMock(), commit=AsyncMock(), rollback=AsyncMock())

    with (
        patch("backend.core.redis_client.create_redis_client", return_value=object()),
        patch("backend.core.redis_client.check_redis_connection", AsyncMock(return_value=True)),
        patch("backend.vectorstore.qdrant_client.create_qdrant_client", return_value=object()),
        patch("backend.vectorstore.qdrant_client.check_qdrant_connection", AsyncMock(return_value=True)),
        patch("backend.services.alert_remediation.verify_neo4j_connection", AsyncMock(return_value={"connected": True})),
        patch("backend.services.alert_remediation._heal_failed_documents", AsyncMock()),
    ):
        report = await auto_remediate_system_alerts(app_state, fake_db, force=True)

    assert app_state.redis_available is True
    assert app_state.qdrant_available is True
    assert report["fixed"] == 2
    remaining_sources = {item["source"] for item in RECENT_ERRORS}
    assert remaining_sources == {"HTTP 500"}
    RECENT_ERRORS.clear()
