"""
Executes pytest inside an isolated container (Podman/Docker) or locally (dev mode).

Features:

Full isolation (no network, read-only FS)
Resource limits (CPU, memory, PIDs)
Timeout protection
Clean parsing of pytest results
Failure extraction for LLM feedback
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from dotenv import load_dotenv
from models.models import SandboxResult
from state import QAState

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────

MAX_OUTPUT = 4000 # prevent LLM overload



# ─────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────

def run_tests(state: QAState, solution_code: str, test_code: str) -> SandboxResult:
    """
    Main entrypoint:
    - Writes solution.py and test_arena.py
    - Executes pytest in sandbox
    - Returns structured results
    """

    with tempfile.TemporaryDirectory(prefix="arena_") as tmpdir:
        tmp = Path(tmpdir)

        # Write files
        (tmp / "solution.py").write_text(solution_code)
        (tmp / "test_arena.py").write_text(test_code)

        start = time.perf_counter()

        engine = state.engine
        
        if engine.lower() in ("docker", "podman"):
            proc = _run_container(tmpdir,engine, state.image, state.container_timeout)
        else:
            proc = _run_subprocess(tmpdir, state.container_timeout)

        elapsed = time.perf_counter() - start

    return _parse_result(proc, elapsed)

# ─────────────────────────────────────────────
# Container Execution
# ─────────────────────────────────────────────

def _run_container(tmpdir: str, engine: str, image: str, timeout: int) -> subprocess.CompletedProcess:
    cmd = [
    engine, "run", "--rm",
    "--network=none",
    "--memory=256m",
    "--cpus=1",
    "--pids-limit=64",
    "--read-only",
    "--tmpfs", "/tmp",
    "-v", f"{tmpdir}:/app",
    image,
    "sh", "-c",
    "pytest /app/test_arena.py -v --tb=short 2>&1",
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
            stderr="TIMEOUT EXCEEDED"
        )

# ─────────────────────────────────────────────
# Local Dev Execution
# ─────────────────────────────────────────────

def _run_subprocess(tmpdir: str, timeout: int) -> subprocess.CompletedProcess:
    import sys

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        str(Path(tmpdir) / "test_arena.py"),
        "-v",
        "--tb=short"
    ]

    env = os.environ.copy()
    env["PYTHONPATH"] = tmpdir

    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )
# ─────────────────────────────────────────────
# Result Parsing
# ─────────────────────────────────────────────

def _parse_result(proc: subprocess.CompletedProcess, elapsed: float) -> SandboxResult:
    stdout = proc.stdout or ""
    stderr = proc.stderr or ""

    combined = (stdout + stderr)[-MAX_OUTPUT:]

    passed = _extract_int(r"(\\d+) passed", combined)
    failed = _extract_int(r"(\\d+) failed", combined)
    error = _extract_int(r"(\\d+) errors?", combined)

    # Detect total crash
    if proc.returncode != 0 and passed == 0 and failed == 0:
        error = 1

    failures_summary = _extract_failures(combined)

    return SandboxResult(
        stdout=combined,
        stderr=stderr,
        return_code=proc.returncode,
        tests_passed=passed,
        tests_failed=failed,
        tests_error=error,
        duration_seconds=round(elapsed, 2),
        failures_summary=failures_summary
    )

# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def _extract_int(pattern: str, text: str) -> int:
    match = re.search(pattern, text)
    return int(match.group(1)) if match else 0

def _extract_failures(output: str) -> str:
    """
    Extract only the relevant failure section for LLM feedback
    """
    lines = []
    capture = False

    for line in output.splitlines():
        if "FAILURES" in line or "ERRORS" in line:
            capture = True
        if capture:
            lines.append(line)

    return "\\n".join(lines[:50])