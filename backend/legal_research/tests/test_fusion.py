from backend.legal_research.fusion import FusionEngine


def test_fusion_empty():
    fusion = FusionEngine()
    result = fusion.fuse([], [], top_k=5)
    assert result == []
