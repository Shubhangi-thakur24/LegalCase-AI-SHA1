"""How the legal entity agent is built.

The legal NER model that ships with this repository is used when it is
on the machine. A remote inference service is used when the local
model is not there and a remote one is configured. When neither is
available the agent reports that it is not available, and the
document is still read.

The model is loaded when it is first used, not when the application
starts, and the service is kept for the life of the process so that
the model is not loaded again for every document.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from backend.agents.legal_entity.service import PehchaanService
from backend.ml.ner.configs.dependencies import get_ner_config
from backend.ml.ner.inference.predictor import (
    LocalNERPredictor,
    ModelNotAvailableError,
    NERPredictor,
)
from backend.ml.ner.inference.remote_predictor import RemoteNERPredictor
from backend.ml.ner.src.service import NERService


def _build_predictor() -> NERPredictor:
    """Return the predictor that the platform is configured to use."""

    local = LocalNERPredictor()
    path = local.model_path

    if isinstance(path, Path) and path.is_dir():
        return local

    config = get_ner_config()

    inference_url = os.getenv(
        config.inference.environment_variable,
        "",
    ).strip()

    if inference_url:
        return RemoteNERPredictor(
            inference_url=inference_url,
            timeout_seconds=config.inference.timeout_seconds,
        )

    raise ModelNotAvailableError(
        "The legal entity model is not available. Install the local "
        "checkpoint or configure a remote inference service."
    )


@lru_cache(maxsize=1)
def get_pehchaan_service() -> PehchaanService:
    """Return the legal entity service of the process."""
    graph = None
    from backend.core.config import get_settings

    if get_settings().neo4j_enabled:
        from backend.knowledge_graph.services import KnowledgeGraphService

        graph = KnowledgeGraphService()
    return PehchaanService(NERService(_build_predictor()), graph=graph)


__all__ = ["get_pehchaan_service"]
