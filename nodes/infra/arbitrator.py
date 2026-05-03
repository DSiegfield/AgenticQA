
import re
import json
from models.models import SandboxResult, IterationMidHistory
from state import QAState
from pydantic import BaseModel, Field
from utils.types import StatusType


class TestBreakdown(BaseModel):
    code: int = Field(description="Number of failed tests related weak code")
    edge_case: int = Field(description="Number of failed tests related to edge cases.")
    security: int = Field(description="Number of failed tests related to security vulnerabilities.")
    chaos: int = Field(description="Number of failed tests related to unexpected system behavior or chaos engineering.")

class ArbitratorResponse(BaseModel):
    """Structured report of test results, robustness scoring, and refactoring feedback."""
    tests_passed: int
    tests_failed: int
    tests_error: int
    robustness_score: int = Field(ge=0, le=100, description="Final score from 0 to 100 based on pass rate and penalties.")
    breakdown: TestBreakdown
    refactor_feedback: str = Field(description="Actionable feedback including failing tests, error messages, and 1-line fix hints.")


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

Your job has two parts:
1. Classify every failing test into exactly one category:
   - code: wrong logic, incorrect return values, missing behaviour
   - edge_case: boundary values, empty inputs, nulls, extremes
   - security: auth bypass, injection, IDOR, data leaks
   - chaos: race conditions, concurrency, unexpected state transitions

2. For each failing test, provide the test name, the error message, and a one-line concrete fix hint.

The total of all breakdown categories must equal the number of failing tests below.

Tests passed:  {tests_passed}
Tests failed:  {tests_failed}
Tests errors:  {tests_error}

Pytest output:
{output}
"""


# ── Node ──────────────────────────────────────────────────────────────────────

def arbitrator(state: QAState) -> dict:
    sandbox = state.current_sandbox_result
    if not sandbox:
        raise ValueError("arbitrator: no sandbox result in state")

    structured_llm = state.llm_chats.judge_llm.with_structured_output(ArbitratorResponse)

    try:
        parsed: ArbitratorResponse = structured_llm.invoke(
            ARBITRATOR_PROMPT.format(
                tests_passed=sandbox.tests_passed,
                tests_failed=sandbox.tests_failed,
                tests_error=sandbox.tests_error,
                output=sandbox.failures_summary or sandbox.stdout,
            )
        )
        score = _compute_score(sandbox, parsed.breakdown)
        feedback = parsed.refactor_feedback
    except Exception as e:
        print(f"arbitrator: LLM failed ({e}), using fallback score")
        score = _fallback_score(sandbox)
        feedback = ""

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