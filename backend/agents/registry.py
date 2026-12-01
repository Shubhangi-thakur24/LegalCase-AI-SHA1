from __future__ import annotations

import logging
from typing import Dict, List, Type
from backend.agents.base import BaseAgent

logger = logging.getLogger(__name__)


class AgentRegistry:
    """Central registry mapping agent_id strings to BaseAgent classes or singletons."""

    def __init__(self) -> None:
        self._factories: Dict[str, Type[BaseAgent] | BaseAgent] = {}

    def register(self, agent_id: str, agent: Type[BaseAgent] | BaseAgent) -> None:
        self._factories[agent_id] = agent

    def get(self, agent_id: str) -> BaseAgent:
        if agent_id not in self._factories:
            raise KeyError(f"Agent '{agent_id}' is not registered in AgentRegistry.")
        entry = self._factories[agent_id]
        return entry() if isinstance(entry, type) else entry

    def has(self, agent_id: str) -> bool:
        return agent_id in self._factories

    def list_agents(self) -> List[str]:
        return sorted(self._factories.keys())


_default_registry = AgentRegistry()


def get_registry() -> AgentRegistry:
    """Returns the global AgentRegistry, lazily registering built-in agents if empty."""
    if not _default_registry.list_agents():
        from backend.agents.legal_research.agent import Khoj
        from backend.agents.case_retrieval.agent import MilaanAgent
        from backend.agents.citation_verification.agent import SatyaAgent
        from backend.agents.summarization.agent import SaarAgent

        _default_registry.register("legal_research", Khoj)
        _default_registry.register("case_retrieval", MilaanAgent)
        _default_registry.register("citation_verification", SatyaAgent)
        _default_registry.register("summarization", SaarAgent)

        optional_imports = [
            ("document_intelligence", "backend.agents.document_intelligence.agent", ["Dox", "DocumentIntelligenceAgent"]),
            ("document_classification", "backend.agents.document_classification.agent", ["Varg", "DocumentClassificationAgent"]),
            ("legal_entity", "backend.agents.legal_entity.agent", ["Pehchaan", "LegalEntityAgent"]),
            ("fact_highlighter", "backend.agents.fact_highlighter.agent", ["FactHighlighterAgent"]),
            ("code_predictor", "backend.agents.code_predictor.agent", ["CodePredictorAgent"]),
            ("similar_case", "backend.agents.similar_case.agent", ["SimilarCaseAgent"]),
            ("judge", "backend.agents.judge.agent", ["NyayaAgent", "JudgeAgent"]),
            ("opposing_counsel", "backend.agents.opposing_counsel.agent", ["VakilAgent", "OpposingCounselAgent"]),
            ("witness", "backend.agents.witness.agent", ["SakshiAgent", "WitnessAgent"]),
            ("hearing_evaluator", "backend.agents.hearing_evaluator.agent", ["TulaAgent", "HearingEvaluatorAgent"]),
        ]
        for aid, mod_path, cls_names in optional_imports:
            try:
                module = __import__(mod_path, fromlist=cls_names)
                for cls_name in cls_names:
                    if hasattr(module, cls_name):
                        _default_registry.register(aid, getattr(module, cls_name))
                        break
            except Exception:
                logger.warning("Optional agent %s could not be registered.", aid, exc_info=True)

    return _default_registry


def get_agent(agent_id: str) -> BaseAgent:
    """Return an agent instance by id from the global registry."""
    return get_registry().get(agent_id)
