"""
arena/sandbox.py

Executes pytest inside an isolated container (Podman/Docker).

Uses the REAL workspace via bind mount.
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

from models.models import SandboxResult
from state import QAState

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────

MAX_OUTPUT = 4000


# ─────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────

def run_tests(state: QAState, test_code: str) -> SandboxResult:
    """
    Runs pytest against the CURRENT workspace.

    - Injects test file into workspace
    - Executes container with bind mount
    """

    workspace = Path(state.workspace)

    if not workspace.exists():
        raise ValueError("Workspace not found")

    test_file = workspace / "test_arena.py"

    # 🔥 escreve testes diretamente no workspace
    test_file.write_text(test_code, encoding="utf-8")

    start = time.perf_counter()

    engine = state.engine.lower()

    if engine in ("docker", "podman"):
        proc = _run_container(
            workspace_path=workspace,
            engine=engine,
            image=state.image,
            timeout=state.container_timeout,
        )
    else:
        proc = _run_local(
            workspace_path=workspace,
            timeout=state.container_timeout,
        )

    elapsed = time.perf_counter() - start

    return _parse_result(proc, elapsed)


# ─────────────────────────────────────────────
# Container Execution
# ─────────────────────────────────────────────

def _run_container(
    workspace_path: Path,
    engine: str,
    image: str,
    timeout: int,
) -> subprocess.CompletedProcess:

    is_podman = engine == "podman"

    cmd = [
        engine, "run", "--rm",

        # 🔒 isolamento
        "--network=none",
        "--memory=256m",
        "--cpus=1",
        "--pids-limit=64",
        "--tmpfs", "/tmp",

        # 🔑 Podman + SELinux: relabela o volume e mapeia o UID do host
        # para dentro do container, evitando PermissionError em /app.
        # No Docker estas flags são ignoradas / não necessárias.
        *(["--userns=keep-id", "-v", f"{workspace_path}:/app:z"] if is_podman
          else ["-v", f"{workspace_path}:/app"]),

        "-w", "/app",

        image,

        "sh", "-c",
        "pytest -v --tb=short 2>&1",
    ]

    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    except subprocess.TimeoutExpired as e:
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=124,
            stdout=e.stdout or "",
            stderr="TIMEOUT EXCEEDED",
        )


# ─────────────────────────────────────────────
# Local Dev Execution
# ─────────────────────────────────────────────

def _run_local(
    workspace_path: Path,
    timeout: int,
) -> subprocess.CompletedProcess:

    import sys

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-v",
        "--tb=short",
    ]

    env = os.environ.copy()
    env["PYTHONPATH"] = str(workspace_path)

    return subprocess.run(
        cmd,
        cwd=workspace_path,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


# ─────────────────────────────────────────────
# Result Parsing
# ─────────────────────────────────────────────

def _parse_result(
    proc: subprocess.CompletedProcess,
    elapsed: float,
) -> SandboxResult:

    stdout = proc.stdout or ""
    stderr = proc.stderr or ""

    combined = (stdout + stderr)[-MAX_OUTPUT:]

    passed = _extract_int(r"(\d+) passed", combined)
    failed = _extract_int(r"(\d+) failed", combined)
    error = _extract_int(r"(\d+) errors?", combined)

    # crash detection
    if proc.returncode != 0 and passed == 0 and failed == 0:
        error = max(error, 1)

    failures_summary = _extract_failures(combined)
    errors_summary = _extract_errors(combined)

    return SandboxResult(
        stdout=stdout,
        stderr=stderr,
        return_code=proc.returncode,
        tests_passed=passed,
        tests_failed=failed,
        tests_error=error,
        duration_seconds=round(elapsed, 2),
        failures_summary=failures_summary,
        errors_summary=errors_summary,
    )


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def _extract_int(pattern: str, text: str) -> int:
    match = re.search(pattern, text)
    return int(match.group(1)) if match else 0


def _extract_failures(output: str) -> str:
    """
    Extract FAILURES section for LLM feedback.
    """
    lines = []
    capture = False

    for line in output.splitlines():
        if re.search(r"={3,} FAILURES", line):
            capture = True
        if capture:
            lines.append(line)
        if capture and re.match(r"=+ short test summary", line):
            break

    return "\n".join(lines[:80])


def _extract_errors(output: str) -> str:
    """
    Extract ERROR section for LLM feedback.

    Captures:
    - Collection errors  → 'ERROR collecting test_arena.py'
    - Runtime errors     → '====== ERRORS ======'
    - Internal errors    → 'INTERNALERROR'
    """
    lines = []
    capture = False

    for line in output.splitlines():
        if re.search(r"(={3,} ERRORS |ERROR collecting |INTERNALERROR)", line):
            capture = True
        if capture:
            lines.append(line)
        # stop at the short test summary so we don't bleed into failures
        if capture and re.match(r"=+ short test summary", line):
            break

    return "\n".join(lines[:80])