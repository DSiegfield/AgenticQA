from typing import Optional, Literal, List
from pydantic import BaseModel, Field


class FailingTestFix(BaseModel):
    test_name: str = Field(
        description="Full pytest node id of the failing test. Example: tests/auth/test_login.py::test_admin_bypass"
    )
    category: Literal["code", "edge_case", "security", "chaos"] = Field(
        description=(
            "Category that best describes the root cause of the failure. "
            "code = wrong logic or missing behaviour; "
            "edge_case = boundary values, empty inputs, nulls, extremes; "
            "security = auth bypass, injection, IDOR, data leaks; "
            "chaos = race conditions, concurrency, unexpected state transitions."
        )
    )
    what_is_wrong: str = Field(
        description=(
            "Why this test is failing. Describe the broken behaviour in the source code, "
            "not just what the assertion says. Be specific. 1-2 sentences."
        )
    )
    what_to_do: str = Field(
        description=(
            "Concrete fix: exactly what to change, add, or remove in the source code. "
            "Reference the function or class name when possible. 1-3 sentences, no generalities."
        )
    )
    source_file: str = Field(
        description=(
            "Relative path to the source file that needs to change — not the test file. "
            "Infer from the traceback if available, otherwise your best guess based on the test name."
            "Example: src/auth/login.py"
        )
    )
    lines: Optional[str] = Field(
        default=None,
        description=(
            "Line number or range in source_file where the fix should be applied. "
            "Infer from the traceback. Example: '42' or '38-45'. Null if not identifiable."
        )
    )


class RefactorFeedback(BaseModel):
    summary: str = Field(
        description=(
            "2-3 sentence overview of the systemic quality problems found. "
            "Mention recurring patterns, the most critical category, and overall risk level. "
            "Do not repeat individual test details here."
        )
    )
    fixes: List[FailingTestFix] = Field(
        description=(
            "One entry per failing or errored test. "
            "Must be ordered by severity: security first, then chaos, then edge_case, then code. "
            "Total entries must equal tests_failed + tests_error."
        )
    )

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
    refactor_feedback: RefactorFeedback
