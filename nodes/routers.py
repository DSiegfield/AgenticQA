from typing import Literal
from langchain_core.messages import AIMessage
from state import QAState


def _has_tool_calls(message) -> bool:
    """Check if an AIMessage carries tool_calls."""
    return (
        isinstance(message, AIMessage)
        and bool(getattr(message, "tool_calls", None))
    )


def route_refactor_execute(state: QAState) -> Literal["refactor_tools", "track_diff"]:
    """
    Replace tools_condition for refactor_execute.
    The node stores its last AIMessage in state.agents.refactor.current_output.
    """
    msg = state.current_refactor_actions
    if _has_tool_calls(msg):
        return "refactor_tools"
    return "track_diff"


def route_error_analyst(state: QAState) -> Literal["error_analyst_tools", "build_focused_context"]:
    """
    Replace tools_condition for error_analyst.
    """
    msg = state.target_files
    if _has_tool_calls(msg):
        return "error_analyst_tools"
    return "build_focused_context"

def route_after_test_judge(state: QAState) -> str:
    result = state.current_sandbox_result
    attempts = state.test_attempts or 0

    # is_collection_error = (
    #     result is not None
    #     and result.return_code == 2
    #     and result.tests_passed == 0
    #     and result.tests_failed == 0
    #     and result.tests_error >= 1
    # )
    # # TODO MAX ATTENDS
    # if is_collection_error and attempts < 10:
    #     return "test_writer"

    if state.errors and attempts < 10:
        return "test_writer"

    state.test_attempts = 0

    return "arbitrator"

def route_after_arbitrator(state: QAState) -> Literal["error_analyst", "chronicler"]:
    """
    Existing router — kept here for co-location.
    Route to chronicler when tests pass or max iterations reached.
    """

    #TODO redo

    if state.iteration  <= state.max_iterations:
        return "chronicler"

    return "error_analyst"
    # if state.status != "ON GOING":
    #     return "chronicler"
    # if state.errors:
    #     return "error_analyst"
    # return "chronicler"