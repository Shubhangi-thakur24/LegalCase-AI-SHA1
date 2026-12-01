def search_scholarly_papers(
    query: str,
    *,
    venue: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
) -> Dict[str, Any]:
    """Return empty until a real scholarly data provider is connected."""
    return {
        "query": query,
        "total_results": 0,
        "page": (offset // limit) + 1 if limit else 1,
        "page_size": limit,
        "results": [],
        "providers_searched": [],
        "retrieval_timestamp": datetime.now(timezone.utc).isoformat(),
    }


def get_scholarly_paper_by_id(paper_id: str) -> Optional[ScholarlyPaper]:
    """No locally curated paper is treated as a source record."""
    return None
