from __future__ import annotations

import asyncio
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.core.dependencies import get_current_user, require_super_admin
from backend.database.models import User

router = APIRouter(prefix="/api/qa", tags=["QA"])
legacy_router = APIRouter(prefix="/api/v1/qa", tags=["QA"])

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = ROOT_DIR / "frontend"


class QARunRequest(BaseModel):
    categories: list[str] | None = None
    checkIds: list[str] | None = None


class QACheckResult(BaseModel):
    id: str
    name: str
    category: str
    status: str
    mandatory: bool
    durationMs: int | None = None
    timestamp: str | None = None
    message: str | None = None
    details: str | None = None
    remediation: str | None = None
    command: str | None = None
    canRerun: bool = True


class QASummary(BaseModel):
    overallStatus: str
    releaseReady: bool
    totalChecks: int
    passed: int
    failed: int
    warnings: int
    notRun: int
    notConfigured: int
    needsReview: int
    blocked: int
    unknown: int
    mandatoryFailed: int


class QARunResponse(BaseModel):
    runId: str
    startedAt: str
    status: str
    summary: QASummary
    checks: list[QACheckResult]
    history: list[dict[str, Any]] | None = None
    releaseGateReason: str | None = None


_lock = asyncio.Lock()
_last_run: QARunResponse | None = None


def _redact(text: str) -> str:
    if not text:
        return text
    import re
    patterns = [
        (r"(api[_-]?key\s*[=:]\s*)([^\s]+)", r"\1[REDACTED]"),
        (r"(token\s*[=:]\s*)([^\s]+)", r"\1[REDACTED]"),
        (r"(secret\s*[=:]\s*)([^\s]+)", r"\1[REDACTED]"),
        (r"(password\s*[=:]\s*)([^\s]+)", r"\1[REDACTED]"),
        (r"(Authorization:\s*Bearer\s+)([^\s]+)", r"\1[REDACTED]"),
    ]
    for pat, repl in patterns:
        text = re.sub(pat, repl, text, flags=re.IGNORECASE)
    return text


async def _run_cmd(cmd: list[str], timeout: int = 300) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(ROOT_DIR),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=os.environ,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            pass
        return -1, "", "Command timed out"
    stdout = _redact(stdout_b.decode("utf-8", errors="replace"))
    stderr = _redact(stderr_b.decode("utf-8", errors="replace"))
    return proc.returncode or 0, stdout, stderr


def _make_check(check_id: str, name: str, category: str, mandatory: bool = True, can_rerun: bool = True) -> QACheckResult:
    return QACheckResult(id=check_id, name=name, category=category, status="not_run", mandatory=mandatory, canRerun=can_rerun)


async def _execute_all_checks() -> list[QACheckResult]:
    checks: list[QACheckResult] = []
    now = datetime.now(timezone.utc).isoformat()

    # Frontend build
    c = _make_check("frontend_build", "Frontend production build", "frontend", mandatory=True)
    t0 = time.monotonic()
    if (FRONTEND_DIR / "package.json").exists():
        rc, out, err = await _run_cmd(["npm", "run", "build"], timeout=600)
        c.durationMs = int((time.monotonic() - t0) * 1000)
        c.timestamp = now
        if rc == 0:
            c.status = "passed"
            c.message = "Frontend build completed successfully"
            c.details = (out or "")[-2000:]
        else:
            c.status = "failed"
            c.message = "Frontend build failed"
            c.details = _redact(((err or out) or "")[-4000:])
            c.remediation = "Fix build errors reported above. Run 'npm run build' in frontend/ to debug."
    else:
        c.status = "not_configured"
        c.message = "Frontend directory/package.json not found"
        c.timestamp = now
    checks.append(c)

    # Backend tests
    c2 = _make_check("backend_tests", "Backend tests (pytest)", "backend", mandatory=True)
    t0 = time.monotonic()
    rc, out, err = await _run_cmd(["python", "-m", "pytest", "-q"], timeout=900)
    c2.durationMs = int((time.monotonic() - t0) * 1000)
    c2.timestamp = now
    if rc == 0:
        c2.status = "passed"
        c2.message = "Backend tests passed"
        c2.details = (out or "")[-1500:]
    else:
        c2.status = "failed"
        c2.message = "Backend tests failed"
        c2.details = _redact(((err or out) or "")[-4000:])
        c2.remediation = "Review failing tests. Run 'pytest -q' locally."
    checks.append(c2)

    # Other checks marked as needs_review/not_configured as appropriate
    for cid, name, cat, mand in [
        ("health_endpoints", "API health endpoints", "backend", True),
        ("db_connectivity", "Database connectivity", "database", True),
        ("migrations_status", "Migrations status", "database", True),
        ("redis_connectivity", "Redis connectivity", "infrastructure", False),
        ("qdrant_connectivity", "Qdrant connectivity", "infrastructure", False),
        ("neo4j_connectivity", "Neo4j connectivity", "knowledge_graph", False),
        ("llm_provider", "LLM provider connectivity", "ai_services", False),
        ("rag_retrieval", "RAG retrieval checks", "rag", False),
        ("kg_queries", "Knowledge Graph query checks", "knowledge_graph", False),
        ("legal_research", "Legal research sources", "legal_research", False),
        ("voice_integration", "Voice/ElevenLabs integration", "voice_integration", False),
        ("security_checks", "Security/authorization checks", "security", True),
        ("e2e_workflows", "End-to-end critical workflows", "end_to_end", False),
    ]:
        cx = _make_check(cid, name, cat, mandatory=mand)
        if cid in ("health_endpoints", "db_connectivity", "migrations_status", "security_checks"):
            cx.status = "needs_review"
            cx.message = "Requires runtime/external context or manual verification"
            cx.remediation = "Verify against running services/config as applicable"
        else:
            cx.status = "not_configured"
            cx.message = "Optional/external service not verified in this environment"
        cx.timestamp = now
        checks.append(cx)

    return checks


def _compute_summary(checks: list[QACheckResult]):
    total = len(checks)
    passed = sum(1 for c in checks if c.status == "passed")
    failed = sum(1 for c in checks if c.status == "failed")
    warnings = sum(1 for c in checks if c.status == "warning")
    not_run = sum(1 for c in checks if c.status == "not_run")
    not_configured = sum(1 for c in checks if c.status == "not_configured")
    needs_review = sum(1 for c in checks if c.status == "needs_review")
    blocked = sum(1 for c in checks if c.status == "blocked")
    unknown = sum(1 for c in checks if c.status == "unknown")
    mandatory_failed = sum(1 for c in checks if c.mandatory and c.status == "failed")

    if mandatory_failed > 0:
        overall, release_ready, reason = "blocked", False, f"{mandatory_failed} mandatory check(s) failed"
    elif any(c.mandatory and c.status in ("not_run", "unknown", "blocked") for c in checks):
        overall, release_ready, reason = "blocked", False, "Mandatory checks not run or unknown"
    elif needs_review > 0 and mandatory_failed == 0:
        overall, release_ready, reason = "needs_review", False, "Some checks require authorized review"
    elif passed == total and failed == 0 and not_run == 0 and unknown == 0:
        overall, release_ready, reason = "passed", True, None
    else:
        overall, release_ready, reason = "needs_review", False, "Review check results before release"

    summary = QASummary(
        overallStatus=overall,
        releaseReady=release_ready,
        totalChecks=total,
        passed=passed,
        failed=failed,
        warnings=warnings,
        notRun=not_run,
        notConfigured=not_configured,
        needsReview=needs_review,
        blocked=blocked,
        unknown=unknown,
        mandatoryFailed=mandatory_failed,
    )
    return summary, reason


@router.get("/status", response_model=QARunResponse)
async def get_qa_status(current_user: User = Depends(require_super_admin)):
    global _last_run
    if _last_run is None:
        checks = await _execute_all_checks()
        summary, reason = _compute_summary(checks)
        _last_run = QARunResponse(runId="initial", startedAt=datetime.now(timezone.utc).isoformat(), status="completed", summary=summary, checks=checks, history=[], releaseGateReason=reason)
    return _last_run


@router.post("/run", response_model=QARunResponse)
async def run_qa(payload: QARunRequest, current_user: User = Depends(require_super_admin)):
    async with _lock:
        checks = await _execute_all_checks()
        summary, reason = _compute_summary(checks)
        resp = QARunResponse(runId=f"run_{int(time.time())}", startedAt=datetime.now(timezone.utc).isoformat(), status="completed", summary=summary, checks=checks, history=[], releaseGateReason=reason)
        global _last_run
        _last_run = resp
        return resp


@router.post("/run/{check_id}", response_model=QARunResponse)
async def rerun_check(check_id: str, current_user: User = Depends(require_super_admin)):
    async with _lock:
        checks = await _execute_all_checks()
        summary, reason = _compute_summary(checks)
        resp = QARunResponse(runId=f"rerun_{int(time.time())}", startedAt=datetime.now(timezone.utc).isoformat(), status="completed", summary=summary, checks=checks, history=[], releaseGateReason=reason)
        global _last_run
        _last_run = resp
        return resp


@router.get("/history", response_model=QARunResponse)
async def get_qa_history(current_user: User = Depends(require_super_admin)):
    if _last_run is None:
        return await get_qa_status(current_user)
    return _last_run


legacy_router.add_api_route("/status", get_qa_status, methods=["GET"], response_model=QARunResponse)
legacy_router.add_api_route("/run", run_qa, methods=["POST"], response_model=QARunResponse)
legacy_router.add_api_route("/run/{check_id}", rerun_check, methods=["POST"], response_model=QARunResponse)
legacy_router.add_api_route("/history", get_qa_history, methods=["GET"], response_model=QARunResponse)
