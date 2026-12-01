from __future__ import annotations

import logging
from typing import Any, Optional

from backend.services.ecourts_client import ECourtsClient

logger = logging.getLogger(__name__)


async def search_precedents(
    query: str,
    limit: int = 5,
    ecourts_client: Optional[ECourtsClient] = None,
) -> list[dict[str, Any]]:
    """
    Search for precedents matching the query.
    
    Uses eCourts API to search case law.
    """
    client = ecourts_client or ECourtsClient()
    if not client.is_configured:
        logger.warning("eCourts client not configured, cannot search precedents")
        return []

    results = await client.search_cases(query, limit=limit)
    
    # Normalize results
    normalized = []
    for case in results:
        normalized.append({
            "canonical_citation": f"{case.get('year', 'N/A')} {case.get('court_code', 'HC')} {case.get('id', '')}",
            "court": case.get("court_name"),
            "year": case.get("year"),
            "reporter": case.get("court_code"),
            "has_order_text": case.get("has_orders", False),
            "has_judgment_text": case.get("has_judgments", False),
            "cnr": case.get("cnr"),
            "case_status": case.get("case_status"),
            "raw": case,
        })
    
    return normalized
