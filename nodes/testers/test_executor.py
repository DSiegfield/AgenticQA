from state import QAState
from utils.sandbox import run_tests


def test_executor(state: QAState) -> dict:
    """
    Runs the current test file in the sandbox. No logic, no LLM.
    Just executes and stores the result.
    """
    if not state.tests:
        return {"current_sandbox_result": None}
    result = run_tests(state=state, test_code=state.tests)
    return {"current_sandbox_result": result}
