"""Adapter for the eCourtsIndia Partner API.

The provider logic itself lives in :mod:`backend.ecourts.client`. This
module keeps the older entry point working so that existing callers
keep their behaviour while there is only one implementation of the
request, the authentication and the normalization.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from backend.ecourts.client import ECourtsClient
from backend.ecourts.config import ECourtsProviderConfig, get_ecourts_config
from backend.ecourts.schemas import CaseRecord

logger = logging.getLogger(__name__)


class ECourtsIndiaProvider:
    """Read court records from the eCourtsIndia Partner API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        enabled: Optional[bool] = None,
        timeout: float = 15.0,
        max_retries: int = 3,
    ) -> None:
        shared = get_ecourts_config()

        self.config = ECourtsProviderConfig(
            {
                "ECOURTSINDIA_API_KEY": api_key or shared.api_key or "",
                "ECOURTSINDIA_BASE_URL": base_url or shared.base_url,
                "ECOURTSINDIA_ENABLED": (
                    "true"
                    if (shared.enabled if enabled is None else enabled)
                    else "false"
                ),
                "ECOURTSINDIA_TIMEOUT_SECONDS": str(timeout),
                "ECOURTSINDIA_MAX_RETRIES": str(max_retries),
            }
        )

        self.client = ECourtsClient(self.config)

    @property
    def api_key(self) -> Optional[str]:
        """Return the configured API key."""
        return self.config.api_key

    @property
    def base_url(self) -> str:
        """Return the configured base URL."""
        return self.config.base_url

    @property
    def enabled(self) -> bool:
        """Return whether the provider is switched on."""
        return self.config.enabled

    async def search_cases(
        self,
        query: str,
        page_size: int = 5,
        page: int = 1,
    ) -> dict[str, Any]:
        """Return the normalized court records that match the search."""

        response = await self.client.search_cases(
            query,
            page_size=page_size,
            page_number=page,
        )

        return {
            "provider": response.provider,
            "query": response.query,
            "page": response.page_number,
            "page_size": response.page_size,
            "retrieved_at": (
                response.retrieval_timestamp.isoformat()
                if response.retrieval_timestamp
                else None
            ),
            "raw_count": len(response.cases),
            "cases": [
                self._as_dict(record) for record in response.cases
            ],
        }

    def normalize_case(
        self,
        raw: dict[str, Any],
        query: str = "",
        retrieved_at: Optional[str] = None,
    ) -> dict[str, Any]:
        """Return the normalized form of one provider payload."""

        record = self.client.normalize_case(
            raw,
            query=query,
            page_size=5,
            page_number=1,
            retrieved_at=datetime.now(timezone.utc),
        )

        return self._as_dict(record)

    async def capabilities(self) -> dict[str, Any]:
        """Return the provider capability payload."""

        response = await self.client.capabilities()

        return dict(response.raw_response or {})

    @staticmethod
    def _as_dict(record: CaseRecord) -> dict[str, Any]:
        """Return the record in the shape the older callers expect."""

        payload = record.model_dump(mode="json")

        payload["case_id"] = payload.get("id")
        payload["retrieved_at"] = payload.get("retrieval_timestamp")

        return payload


__all__ = ["ECourtsIndiaProvider"]