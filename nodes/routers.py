from typing import Literal
from langchain_core.messages import AIMessage, BaseMessage
from models.test_learning import load_lessons, SUMMARIZE_AFTER
from state import QAState
from utils.helpers import has_tool_calls


def route_refactor_execute(state: QAState) -> Literal["refactor_tools", "track_diff"]:
    """
    Replace tools_condition for refactor_execute.
    The node stores its last AIMessage in state.agents.refactors.current_output.
    """
    msg = state.current_refactor_actions
    if isinstance(msg, BaseMessage) and has_tool_calls(msg):
        return "refactor_tools"
    return "track_diff"


def route_test_writer(state: QAState) -> Literal["test_tools", "test_executor"]:
    msg = state.current_test_message

    if isinstance(msg, BaseMessage) and has_tool_calls(msg):
        return "test_tools"

    return "test_executor"


def route_error_analyst(state: QAState) -> Literal["error_analyst_tools", "build_focused_context"]:
    """
    Replace tools_condition for error_analyst.
    """
    msg = state.target_files
    if has_tool_calls(msg):
        return "error_analyst_tools"
    return "build_focused_context"


#

def route_after_test_judge(state: QAState) -> Literal["test_manager", "arbitrator", "lessons_summarizer"]:
    if state.errors and state.test_attempts < 10:
        if len(load_lessons().lessons) >= SUMMARIZE_AFTER:
            return "lessons_summarizer"
        return "test_manager"
    return "arbitrator"


def route_after_arbitrator(state: QAState) -> Literal["error_analyst", "chronicler"]:
    """
    Existing router — kept here for co-location.
    Route to chronicler when tests pass or max iterations reached.
    """

    # Não chegamos ao finish_iteration em early stop então max - 1
    # if state.iteration >= state.max_iterations - 1:
    #     return "chronicler"

    if state.status != "ON GOING":
        return "chronicler"

    return "error_analyst"


def route_after_test_manager(state: QAState) -> Literal[
    "test_writer_init",
    "test_writer_fix",
    "test_writer_expand",
    "test_executor"
]:
    mode = state.test_mode

    match mode:
        case "INIT":
            return "test_writer_init"
        case "FIX":
            return "test_writer_fix"
        case "EXPAND":
            return "test_writer_expand"
        case "HOLD":
            return "test_executor"
        case _: raise KeyError(f"Unknown test mode: {mode}")


def route_after_finish_iteration(state: QAState) -> Literal["prepare_workspace","skip_analysts"]:
        if state.iteration == 0:
            return "prepare_workspace"

        match state.analysis_lvl:
            case "Full":  return "prepare_workspace"
            case "Lean": return "skip_analysts"
            case _: raise KeyError(f"Unknown analysis lvl: {state.analysis_lvl}")
