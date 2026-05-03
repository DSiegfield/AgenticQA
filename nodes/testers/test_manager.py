from state import QAState
from utils.types import TestModeType


def _decide_test_mode(state: QAState) -> TestModeType:
    if not state.tests:
        return "INIT"

    if state.errors:
        return "FIX"

    result = state.current_sandbox_result
    if not result:
        return "INIT"

    total = (
        result.tests_passed +
        result.tests_failed +
        result.tests_error
    )

    if total == 0:
        return "INIT"

    pass_rate = result.tests_passed / total

    # freeze logic
    # TODO fix this logic, for now ignore
    if pass_rate > 0.95:
        return "EXPAND"

    return "HOLD"


def test_manager(state: QAState) -> dict:
    mode = _decide_test_mode(state)

    return {
        "test_mode": mode
    }