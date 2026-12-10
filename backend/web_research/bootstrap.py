"""Bootstrap: register all web research connectors."""

from __future__ import annotations

from backend.core.config import get_settings
from backend.web_research.connectors.duckduckgo import DuckDuckGoConnector
from backend.web_research.connectors.ecourts_web import ECourtsWebConnector
from backend.web_research.connectors.google_search import GoogleSearchConnector
from backend.web_research.connectors.indian_kanoon import IndianKanoonConnector
from backend.web_research.connectors.ijfmr import IJFMRConnector
from backend.web_research.connectors.india_code import IndiaCodeConnector
from backend.web_research.connectors.registry import ConnectorRegistry
from backend.web_research.connectors.supreme_court import SupremeCourtConnector
from backend.web_research.connectors.tavily_search import TavilySearchConnector


def build_registry() -> ConnectorRegistry:
    """Build and register all configured web research connectors."""

    settings = get_settings()
    registry = ConnectorRegistry()
    enabled = getattr(settings, "web_search_enabled", False)
    timeout = getattr(settings, "web_search_timeout_seconds", 15)
    provider = getattr(settings, "web_search_provider", "duckduckgo").strip().lower()

    # Tavily: real-time AI web search & extraction.
    registry.register(
        TavilySearchConnector(
            enabled=enabled and provider == "tavily",
            timeout_seconds=timeout,
        )
    )

    # Google Search: live semantic + keyword web search via Gemini Grounding.
    registry.register(
        GoogleSearchConnector(
            enabled=enabled and provider == "google",
            timeout_seconds=timeout,
        )
    )

    # DuckDuckGo: general web search (no API key required).
    registry.register(
        DuckDuckGoConnector(
            enabled=enabled and provider == "duckduckgo",
            timeout_seconds=timeout,
            max_retries=getattr(settings, "web_search_max_retries", 2),
            rate_limit_per_minute=getattr(
                settings, "web_search_rate_limit_per_minute", 30
            ),
        )
    )

    # India Code: statutory text.
    registry.register(
        IndiaCodeConnector(
            enabled=enabled,
            timeout_seconds=timeout,
        )
    )

    # Supreme Court of India: judgments (may be blocked by provider).
    registry.register(
        SupremeCourtConnector(
            enabled=enabled,
            timeout_seconds=timeout,
        )
    )

    # eCourts web: public case status.
    registry.register(
        ECourtsWebConnector(
            enabled=enabled,
            timeout_seconds=timeout,
        )
    )

    # Indian Kanoon: judgments (accessible).
    registry.register(
        IndianKanoonConnector(
            enabled=enabled,
            timeout_seconds=timeout,
        )
    )

    # IJFMR: open-access research papers (accessible).
    registry.register(
        IJFMRConnector(
            enabled=enabled,
            timeout_seconds=timeout,
        )
    )

    return registry
