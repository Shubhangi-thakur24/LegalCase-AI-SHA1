"""Connector registry: registers available connectors and reports health."""

from __future__ import annotations

import asyncio
from typing import Optional

from backend.web_research.connectors.base import ConnectorHealth, SearchConnector, SearchResult


class ConnectorRegistry:
    """Holds the registered search connectors and reports their health."""

    def __init__(self) -> None:
        self._connectors: dict[str, SearchConnector] = {}
        self._health: dict[str, ConnectorHealth] = {}

    def register(self, connector: SearchConnector) -> None:
        """Register a connector by its name."""

        self._connectors[connector.name] = connector

    def get(self, name: str) -> Optional[SearchConnector]:
        """Return a registered connector by name, or None."""

        return self._connectors.get(name)

    def available(self) -> list[str]:
        """Return the names of connectors whose last health check passed."""

        return [
            name
            for name, health in self._health.items()
            if health.available
        ]

    def all_names(self) -> list[str]:
        """Return all registered connector names."""

        return list(self._connectors.keys())

    async def search_all(
        self, query: str, *, top_k: int = 10
    ) -> dict[str, tuple[list[SearchResult], list[str]]]:
        """Run search on every available connector and return per-connector results."""

        async def search_one(name: str, connector: SearchConnector):
            health = self._health.get(name)
            if health is not None and not health.available:
                return name, ([], [f"{name} is currently unavailable."])

            try:
                hits, warnings = await connector.search(query, top_k=top_k)
                return name, (hits, warnings)
            except Exception as exc:  # noqa: BLE001 - reported per connector
                return name, ([], [f"{name} search failed: {type(exc).__name__}"])

        pairs = await asyncio.gather(*(
            search_one(name, connector)
            for name, connector in self._connectors.items()
        ))
        return dict(pairs)

    async def fetch(self, connector_name: str, url: str) -> FetchResult:
        """Fetch a URL through a named connector."""

        connector = self.get(connector_name)
        if connector is None:
            return FetchResult(
                url=url,
                access_failed=True,
                failure_reason=f"Connector '{connector_name}' is not registered.",
            )
        return await connector.fetch(url)

    async def health_all(self) -> dict[str, ConnectorHealth]:
        """Run health checks on all connectors and cache the results."""

        self._health = {}
        for name, connector in self._connectors.items():
            try:
                self._health[name] = await connector.health()
            except Exception as exc:  # noqa: BLE001
                self._health[name] = ConnectorHealth(
                    name=name,
                    available=False,
                    failure_reason=str(exc),
                )
        return self._health
