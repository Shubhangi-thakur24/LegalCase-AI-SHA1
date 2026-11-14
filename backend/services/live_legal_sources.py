"""Live legal sources.

The request, the authentication and the error handling live in
:mod:`backend.ecourts.client`. This module keeps the older entry point
working so that there is only one implementation of the provider
connection.

Fetch matching legal records on demand; do not bulk-download data.
"""

from __future__ import annotations

from typing import Any

from backend.ecourts.client import ECourtsClient
from backend.ecourts.config import get_ecourts_config


class LiveLegalSource:
    """Fetch matching legal records on demand; do not bulk-download data."""

    def __init__(self, client: ECourtsClient | None = None) -> None:
        self.client = client if client is not None else ECourtsClient(
            get_ecourts_config()
        )

    async def search_cases(
        self,
        query: str,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Return the raw provider payload of a case search."""

        query = query.strip()

        if not query:
            raise ValueError("Search query cannot be empty.")

        if not 1 <= limit <= 10:
            raise ValueError("Limit must be between 1 and 10.")

        return await self.client.search_cases_raw(
            query,
            page_size=limit,
            page_number=1,
        )

    async def search_legislation(
        self,
        query: str,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Search indexed legislation and sections.

        The legislation endpoint is not part of the verified endpoint set
        of the provider, so its result is reported as unverified.
        """

        query = query.strip()

        if not query:
            raise ValueError("Search query cannot be empty.")

        if not 1 <= limit <= 10:
            raise ValueError("Limit must be between 1 and 10.")

        return await self.client.search_legislation_raw(query, limit=limit)


__all__ = ["LiveLegalSource"]