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
    msg = state.agents.refactor.current_output
    if _has_tool_calls(msg):
        return "refactor_tools"
    return "track_diff"


def route_error_analyst(state: QAState) -> Literal["error_analyst_tools", "build_focused_context"]:
    """
    Replace tools_condition for error_analyst.
    """
    msg = state.agents.error_analyst.current_output
    if _has_tool_calls(msg):
        return "error_analyst_tools"
    return "build_focused_context"


def route_after_arbitrator(state: QAState) -> Literal["error_analyst", "chronicler"]:
    """
    Existing router — kept here for co-location.
    Route to chronicler when tests pass or max iterations reached.
    """
    if state.status != "ON GOING":
        return "chronicler"
    if state.errors:
        return "error_analyst"
    return "chronicler"