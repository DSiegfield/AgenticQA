import os
from state import QAState

MAX_TEST_ATTEMPTS = int(os.getenv("MAX_TEST_ATTEMPTS", 5))

JUDGE_PROMPT = """
You are a Python test debugging expert.

A pytest run produced errors or failures that indicate the test file itself is broken
(not the code under test).

Test file:
{tests}

Pytest output:
{error}

Decide:
1. Are these test implementation errors (wrong pytest usage, bad fixtures, wrong API calls)?
   → Reply: REWRITE: <diagnosis in 3-5 sentences explaining what is wrong and how to fix it>

2. Are these genuine failures of the code under test (the logic is wrong, not the test)?
   → Reply: OK

Rules:
- async fixtures used by sync tests = test implementation error
- app.dependency_overrides misuse = test implementation error
- ImportError, NameError, AttributeError at module level = test implementation error
- AssertionError, HTTPException, wrong status codes = genuine failure, reply OK
- Be concrete about which line is wrong and what to use instead
"""


def _is_collection_error(result) -> bool:
    return (
            result.return_code == 2
            and result.tests_passed == 0
            and result.tests_failed == 0
            and result.tests_error >= 1
    )


def _is_all_errors_no_passes(result) -> bool:
    """Tests ran but nothing passed and there are errors — likely broken test file."""
    return (
            result.tests_passed == 0
            and result.tests_error >= 1
    )


def test_judge(state: QAState) -> dict:
    result = state.current_sandbox_result

    if not result:
        return {"errors": "test_judge: no sandbox result found"}

    attempts = (state.test_attempts or 0) + 1

    needs_review = _is_collection_error(result) or _is_all_errors_no_passes(result)

    if not needs_review or attempts >= MAX_TEST_ATTEMPTS:
        return {"test_attempts": attempts, "errors": None}

    verdict = state.ollama_chats.judge_llm.invoke(
        JUDGE_PROMPT.format(
            tests=state.tests,
            error=result.failures_summary or result.stdout,
        )
    ).content.strip()

    if verdict.upper().startswith("OK"):
        return {"test_attempts": attempts, "errors": None}

    diagnosis = verdict.split(":", 1)[-1].strip() if ":" in verdict else verdict
    return {"test_attempts": attempts, "errors": diagnosis}