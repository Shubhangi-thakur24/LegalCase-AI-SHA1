"""Scan git-tracked and non-ignored workspace files for exposed secrets."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SKIP_PREFIXES = ("docs/audit/",)
SKIP_SUFFIXES = (
    ".bin",
    ".db",
    ".docx",
    ".gguf",
    ".jpg",
    ".jpeg",
    ".onnx",
    ".pdf",
    ".png",
    ".pt",
    ".pth",
    ".safetensors",
    ".sqlite",
    ".sqlite3",
)

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Private key block", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    ("eCourts live API key", re.compile(r"\beci_live_[A-Za-z0-9]{12,}")),
    ("Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{16,}")),
    ("Glasser API token", re.compile(r"\bgl_[A-Za-z0-9]{16,}")),
    ("Google/Firebase API key", re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}")),
    ("OpenAI-compatible API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("Bearer token in snippet", re.compile(r"Authorization:\s*Bearer\s+[A-Za-z0-9._\-]{16,}")),
]

ENV_EXAMPLE_SENSITIVE_KEYS = re.compile(
    r"^(?:ECOURTSINDIA_API_KEY|ELEVEN_?LABS_API_KEY|FIREBASE_API_KEY|"
    r"QDRANT_API_KEY|NEO4J_AUTH_TOKEN|NEO4J_PASSWORD|HUGGINGFACE_API_KEY|"
    r"DOCUMENT_ENCRYPTION_KEY(?:_PREVIOUS)?|"
    r"CLAUDE_API_KEY|JWT_SECRET_KEY|jwt_secret_key|VITE_FIREBASE_CONFIG)\s*=\s*(.+)$"
)


def _iter_repo_files() -> list[Path]:
    out = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        stderr=subprocess.DEVNULL,
    )
    paths: list[Path] = []
    for raw in out.split(b"\x00"):
        if not raw:
            continue
        rel = raw.decode("utf-8", errors="ignore")
        if rel.startswith(SKIP_PREFIXES) or rel.lower().endswith(SKIP_SUFFIXES):
            continue
        path = ROOT / rel
        if path.is_file():
            paths.append(path)
    return paths


def scan_files(paths: list[Path]) -> list[tuple[str, int, str]]:
    """Return (relative_path, line_number, rule_name) tuples for any findings."""
    findings: list[tuple[str, int, str]] = []
    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        is_env_example = path.name.endswith(".env.example")
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        for lineno, line in enumerate(text.splitlines(), start=1):
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append((rel, lineno, label))
            if is_env_example:
                match = ENV_EXAMPLE_SENSITIVE_KEYS.match(line.strip())
                if match:
                    val = match.group(1).strip().strip('"').strip("'")
                    if val and not (val.startswith("<") and val.endswith(">")):
                        findings.append((rel, lineno, "Populated secret in .env.example"))
    return findings


def main() -> int:
    findings = scan_files(_iter_repo_files())
    if findings:
        for rel, lineno, label in findings:
            print(f"SECRET_SCAN_FAIL: {rel}:{lineno} ({label})", file=sys.stderr)
        return 1
    print("Secret scan passed: 0 findings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
