"""Live internet research for LegalCase AI.

This package adds optional live web research to the existing legal research
pipeline. It reuses the existing agent contract, LLM provider factory, and
RAG stack. Nothing here replaces Qdrant, the embedding model, or the
existing Khoj agent.
"""

from backend.web_research.connectors.base import SearchConnector
from backend.web_research.connectors.registry import ConnectorRegistry

__all__ = ["SearchConnector", "ConnectorRegistry"]
