"""Tests for evidence fusion: deduplication, conflicts, ranking."""

from __future__ import annotations

from backend.web_research.fusion import fuse_results


def test_fusion_deduplicates_by_url():
    result = fuse_results(
        local_passages=[
            {"text": "Article 14 guarantees equality.", "url": "https://indiacode.nic.in/14", "source_label": "local_rag"}
        ],
        web_results=[
            {"text": "Article 14 guarantees equality.", "url": "https://indiacode.nic.in/14", "source_label": "web_search"}
        ],
        top_k=20,
    )

    assert result["total_items"] == 1
    assert result["duplicates_removed"] == 1


def test_fusion_keeps_conflicting_evidence():
    result = fuse_results(
        local_passages=[
            {"text": "Section 420 applies to cheating.", "title": "IPC", "url": "https://indiacode.nic.in/420", "source_label": "local_rag"}
        ],
        web_results=[
            {"text": "Section 420 does not apply here.", "title": "IPC", "url": "https://example.com/420", "source_label": "web_search"}
        ],
        top_k=20,
    )

    assert result["total_items"] == 2
    assert len(result["conflicts"]) >= 1


def test_fusion_ranks_local_first():
    result = fuse_results(
        local_passages=[
            {"text": "Local passage.", "url": "https://local.example.com/1", "source_label": "local_rag"}
        ],
        web_results=[
            {"text": "Web passage.", "url": "https://web.example.com/1", "source_label": "web_search"}
        ],
        top_k=20,
    )

    assert result["items"][0]["source_label"] == "local_rag"
    assert result["items"][1]["source_label"] == "web_search"


def test_fusion_empty_inputs():
    result = fuse_results(
        local_passages=[],
        web_results=[],
        top_k=20,
    )

    assert result["total_items"] == 0
    assert result["duplicates_removed"] == 0
    assert result["conflicts"] == []
