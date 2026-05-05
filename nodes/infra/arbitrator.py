
import re
import json
from typing import Optional, Literal, List

from models.arbitator import TestBreakdown, ArbitratorResponse
from models.models import SandboxResult, IterationMidHistory
from state import QAState
from pydantic import BaseModel, Field
from utils.types import StatusType



def _compute_score(sandbox: SandboxResult, breakdown: TestBreakdown) -> int:
    total = sandbox.tests_passed + sandbox.tests_failed + sandbox.tests_error
    if total == 0:
        return 0

    base = (sandbox.tests_passed / total) * 100

    penalty_points = (
        breakdown.security  * 2.0 +
        breakdown.chaos     * 1.5 +
        breakdown.edge_case * 1.0 +
        breakdown.code      * 0.5
    )
    penalty = (penalty_points / total) * 100

    return max(0, round(base - penalty))


def _fallback_score(sandbox: SandboxResult) -> int:
    total = sandbox.tests_passed + sandbox.tests_failed + sandbox.tests_error
    if total == 0:
        return 0
    return round((sandbox.tests_passed / total) * 100)

ARBITRATOR_PROMPT = """
You are a QA arbitrator reviewing pytest results.

Rules:
- fixes: one entry per failing/errored test, ordered by severity: security → chaos → edge_case → code
- breakdown counts must sum to {total}
- category: code=wrong logic, edge_case=boundary/nulls, security=auth/injection/IDOR, chaos=concurrency/race conditions
- what_is_wrong: why the source code is broken, not just the assertion (1-2 sentences)
- what_to_do: exact change to make, reference function/class name (1-3 sentences)
- source_file: source file path from traceback, NOT the test file
- lines: line range from traceback, null if unknown
- feedback_summary: 2-3 sentences on recurring patterns and overall risk

Tests passed: {tests_passed}
Tests failed: {tests_failed}
Tests errors: {tests_error}
Total fixes expected: {total}

Pytest output:
{output}
"""


# ── Node ──────────────────────────────────────────────────────────────────────

def arbitrator(state: QAState) -> dict:
    sandbox = state.current_sandbox_result
    if not sandbox:
        raise ValueError("arbitrator: no sandbox result in state")

    structured_llm = state.llm_chats.judge_llm.with_structured_output(ArbitratorResponse)


    parsed: ArbitratorResponse = structured_llm.invoke(
        ARBITRATOR_PROMPT.format(
            tests_passed=sandbox.tests_passed,
            tests_failed=sandbox.tests_failed,
            tests_error=sandbox.tests_error,
            total=sandbox.tests_failed + sandbox.tests_error,
            output=sandbox.failures_summary or sandbox.stdout,
        )
    )

    feedback = parsed.refactor_feedback

    try:
        score = _compute_score(sandbox, parsed.breakdown)
    except Exception as e:
        print(f"arbitrator: LLM failed ({e}), using fallback score")
        score = _fallback_score(sandbox)

    if score >= state.robustness_threshold:
        status: StatusType = "PASSED"
    elif state.iteration >= state.max_iterations - 1:
        status = "MAX ITERATIONS REACHED"
    else:
        status = "ON GOING"

    history = IterationMidHistory(
        iteration=state.iteration,
        robustness_score=score,
        sandbox_result=sandbox,
        refactor_feedback=feedback,
        code_analyst=state.agents.code_analysis.get_memory_from_iteration(state.iteration),
        edge_case=state.agents.edge_cases.get_memory_from_iteration(state.iteration),
        security=state.agents.security_probe.get_memory_from_iteration(state.iteration),
        chaos=state.agents.chaos.get_memory_from_iteration(state.iteration),
    )

    return {
        "current_robustness_score": score,
        "status": status,
        "current_mid_history": history,
    }