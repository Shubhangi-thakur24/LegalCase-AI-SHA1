from pathlib import Path

def test_motion_ease_and_safe_hooks_exported():
    motion_file = Path("frontend/src/components/ui/Motion.tsx")
    assert motion_file.exists()
    content = motion_file.read_text(encoding="utf-8")
    assert "useMotionSafe" in content
    assert "EASE" in content
    assert "fadeUp" in content
