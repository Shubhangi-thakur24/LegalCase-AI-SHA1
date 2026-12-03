import asyncio

from backend.web_research.connectors.base import SearchResult
from backend.web_research.connectors.registry import ConnectorRegistry


def test_registry_runs_connector_searches_concurrently():
    async def scenario():
        ready = asyncio.Event()
        arrived = 0

        class Connector:
            def __init__(self, name):
                self.name = name

            async def search(self, query, *, top_k=10):
                nonlocal arrived
                arrived += 1
                if arrived == 2:
                    ready.set()
                await asyncio.wait_for(ready.wait(), timeout=0.2)
                return [SearchResult(title=self.name, url=f"https://{self.name}.test")], []

        registry = ConnectorRegistry()
        registry.register(Connector("one"))
        registry.register(Connector("two"))
        results = await registry.search_all("test")
        assert set(results) == {"one", "two"}
        assert all(hits for hits, _ in results.values())

    asyncio.run(scenario())
