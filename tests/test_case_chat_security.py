"""Tests for case chat security tiers, authorization, isolation, and citation headers."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from starlette.requests import Request


def _make_request():
    return Request(
        scope={
            "type": "http",
            "method": "POST",
            "path": "/api/v1/cases/mock/chat",
            "headers": [],
            "app": SimpleNamespace(state=SimpleNamespace()),
        }
    )


def test_chat_with_case_enforces_security_level_header_and_awaits_service():
    from backend.api.cases import chat_with_case
    from backend.schemas.case_chat import CaseChatRequest

    case_id = uuid4()
    user_id = uuid4()
    owner = SimpleNamespace(id=user_id, email="advocate@bar.in", full_name="Advocate")
    case_obj = SimpleNamespace(
        id=case_id,
        owner_id=user_id,
        title="State vs Rahul",
        court_name="Delhi High Court",
        security_level="RESTRICTED",
    )

    fake_service = MagicMock()
    fake_service.answer = AsyncMock(
        return_value=SimpleNamespace(
            answer="Based on the chargesheet, the allegations under Section 420 are prima facie sustainable.",
            citations=[],
            retrieval_ms=12.0,
            total_latency_ms=120.0,
            token_count=0,
            tokens_per_second=35.0,
        )
    )

    mock_db = MagicMock()
    mock_exec_result = MagicMock()
    mock_exec_result.all.return_value = [
        (uuid4(), "PROCESSED", "chargesheet.pdf", "The accused is charged under IPC Section 420 for cheating."),
    ]
    mock_db.execute = AsyncMock(return_value=mock_exec_result)

    response_obj = SimpleNamespace(headers={})

    async def _run():
        with (
            patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)),
            patch("backend.api.cases.get_case_chat_service", AsyncMock(return_value=fake_service)) as mock_factory,
        ):
            resp = await chat_with_case(
                request=_make_request(),
                case_id=case_id,
                payload=CaseChatRequest(query="What are the charges?", mode="rag"),
                response=response_obj,
                user=owner,
                db=mock_db,
            )
            # Check response header set
            assert response_obj.headers.get("X-Case-Security-Level") == "RESTRICTED"
            # Verify get_case_chat_service was awaited
            mock_factory.assert_awaited_once()

    asyncio.run(_run())


def test_private_case_chat_isolates_from_unprompted_web_research():
    from backend.api.cases import chat_with_case
    from backend.schemas.case_chat import CaseChatRequest

    case_id = uuid4()
    user_id = uuid4()
    owner = SimpleNamespace(id=user_id, email="advocate@bar.in", full_name="Advocate")
    case_obj = SimpleNamespace(
        id=case_id,
        owner_id=user_id,
        title="Confidential Corporate Investigation",
        court_name="NCLT Delhi",
        security_level="PRIVATE",
    )

    fake_service = MagicMock()
    fake_service.answer = AsyncMock(
        return_value=SimpleNamespace(
            answer="Internal audit notes show no regulatory breach.",
            citations=[],
            retrieval_ms=0.0,
            total_latency_ms=0.0,
            token_count=0,
            tokens_per_second=0.0,
        )
    )

    mock_db = MagicMock()
    mock_exec_result = MagicMock()
    mock_exec_result.all.return_value = [
        (uuid4(), "PROCESSED", "Audit_Report.pdf", "Internal company financial audit statements 2024."),
    ]
    mock_db.execute = AsyncMock(return_value=mock_exec_result)

    response_obj = SimpleNamespace(headers={})

    async def _run():
        with (
            patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)),
            patch("backend.api.cases.get_case_chat_service", AsyncMock(return_value=fake_service)),
            patch("backend.api.web_research.web_research_case", AsyncMock()) as mock_web_research,
        ):
            resp = await chat_with_case(
                request=_make_request(),
                case_id=case_id,
                payload=CaseChatRequest(query="Any external regulatory exposure?", mode="all"),
                response=response_obj,
                user=owner,
                db=mock_db,
            )
            # In PRIVATE mode when mode='all', external web lookup should NOT be called to avoid query leakage
            mock_web_research.assert_not_called()
            assert "PRIVATE_ISOLATION_ACTIVE" in resp.warnings
            assert response_obj.headers.get("X-Case-Security-Level") == "PRIVATE"

    asyncio.run(_run())
