import os
import re
import json
from models.models import SandboxResult, IterationMidHistory
from state import QAState
from utils.sandbox import run_tests
from pydantic import BaseModel, Field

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

ARBITRATOR_PROMPT = """
You are the Arbitrator in an adversarial software system. Analyze the provided Pytest output to evaluate code quality and robustness.

### Evaluation Rules:
1. **Classification**: Categorize every failed test into one of these categories:
   - Edge Cases: Issues with unusual but valid inputs.
   - Boundary/Extreme: Issues with values at the limit of allowed ranges.
   - Security: Vulnerabilities or lack of input sanitization.
   - Bugs/Chaos: Logic errors, crashes, or unexpected system behavior.

2. **Scoring Logic**:
   - Start with a Base Score: (passed / total tests) * 100.
   - Apply Penalties:
     - Security Failure: -5 points each.
     - Bug/Chaos: -3 points each.
     - Edge Case: -2 points each.
   - The final score cannot be lower than 0.

3. **Feedback**: For each failing test, provide a concise summary including the error message and a one-line suggestion to fix it.

### Pytest Output to Analyze:
{output}
"""


def arbitrator(state: QAState) -> dict:
    """
    Scores the test results already in state.current_sandbox_result.
    Does NOT execute any code — that is test_judge's responsibility.
    """

    sandbox_result = state.current_sandbox_result
    if not sandbox_result:
        raise ValueError("arbitrator: no sandbox result in state")

    structured_llm = state.llm_chats.judge_llm.with_structured_output(ArbitratorResponse)

    prompt = ARBITRATOR_PROMPT.format(
        output=sandbox_result.failures_summary or sandbox_result.stdout
    )

    try:
        parsed: ArbitratorResponse = structured_llm.invoke(prompt)
        score = parsed.robustness_score
    except Exception as e:
        print(f"arbitrator: LLM structured output failed ({e}), using fallback score")
        score = _fallback_score(sandbox_result)

    #TODO connect to state
    threshold = state.robustness_threshold

    #TODO add to route
    if score >= threshold:
        status = "PASSED"
    elif state.iteration >= state.max_iterations:
        status = "MAX ITERATIONS REACHED"
    else:
        status = "ON GOING"

    history = IterationMidHistory(
        iteration=state.iteration,
        robustness_score=score,
        sandbox_result=state.current_sandbox_result,
        code_analyst=state.agents.code_analysis.retrieve_memory_from_iteration(state.iteration),
        edge_case=state.agents.edge_cases.retrieve_memory_from_iteration(state.iteration),
        security=state.agents.security_probe.retrieve_memory_from_iteration(state.iteration),
        chaos=state.agents.chaos.retrieve_memory_from_iteration(state.iteration),
    )

    return {
        "current_robustness_score": score,
        "status": status,
        "current_mid_history": history
    }

# ─────────────────────────────────────────────

# Helpers

# ─────────────────────────────────────────────

def _parse_score(raw: str, sandbox_result: SandboxResult) -> dict:
    cleaned = re.sub(r"```(?:json)?\n?", "", raw).strip().rstrip("`")
    cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL).strip()


    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return {}

    return {}

def _fallback_score(sandbox_result: SandboxResult) -> int:
    total = (
    sandbox_result.tests_passed +
    sandbox_result.tests_failed +
    sandbox_result.tests_error
    )

    if total == 0:
        return 0

    return int((sandbox_result.tests_passed / total) * 100)

def route_after_arbitrator(state: QAState) -> str:
    if state.status in ("PASSED", "MAX ITERATIONS REACHED"):
        return "chronicler"
    return "error_analyst"
