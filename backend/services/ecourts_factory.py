"""Factory for the shared court register client.

The client keeps no connection and no per-request state, so a single
instance serves every request.
"""

from __future__ import annotations

from typing import Optional

from fastapi import Request

from backend.ecourts.client import ECourtsClient
from backend.ecourts.config import get_ecourts_config

_default_client: Optional[ECourtsClient] = None


def get_ecourts_client(request: Optional[Request] = None) -> ECourtsClient:
    """Return the shared court register client."""

    if request is None:
        return _shared_client()

    app = request.app

    client = getattr(app.state, "ecourts_client", None)

    if client is None:
        client = _shared_client()
        app.state.ecourts_client = client

    return client


def _shared_client() -> ECourtsClient:
    """Return the process wide client."""

    global _default_client

    if _default_client is None:
        _default_client = ECourtsClient(get_ecourts_config())

    return _default_client


def reset_ecourts_client() -> None:
    """Drop the shared client so the next read builds a new one."""

    global _default_client
    _default_client = None


__all__ = ["get_ecourts_client", "reset_ecourts_client"]