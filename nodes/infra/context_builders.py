import copy

from langchain_core.messages import RemoveMessage
from utils.workspace import read_codebase, snapshot_workspace, compute_diff, create_workspace
from state import QAState
from models.models import HistoryRecord
from langgraph.graph.message import REMOVE_ALL_MESSAGES


def clone_codebase(state: QAState):

    if not state.workspace: return {}

    clone_path = create_workspace(
        source_path=state.source_path,
        workspaces_root=state.workspace_path,
    )

    return {
        "workspace": clone_path,
    }

def prepare_workspace(state: QAState):
    context = read_codebase(state.workspace, preview_only=False)
    return {
        "code": context,
        "project_tree": context.tree,
    }


def build_focused_context(state: QAState):
    context = read_codebase(
        workspace_path=state.workspace,
        focus_files=state.target_files,
        preview_only=False,
    )
    return {
        "code": context,
        "project_tree": context.tree
    }


def capture_snapshot(state: QAState):
    return {"iteration_start_snapshot": snapshot_workspace(state.workspace)}


def track_diff(state: QAState):
    before = state.iteration_start_snapshot
    after  = snapshot_workspace(state.workspace)
    return {"current_diff": compute_diff(before, after)}


def finish_iteration(state: QAState):
    _code_analyst = state.agents.code_analysis.get_memory_from_iteration(state.iteration)
    _edge_case    = state.agents.edge_cases.get_memory_from_iteration(state.iteration)
    _security     = state.agents.security_probe.get_memory_from_iteration(state.iteration)
    _chaos        = state.agents.chaos.get_memory_from_iteration(state.iteration)

    if not all([
        state.current_sandbox_result,
        state.current_robustness_score,
        state.current_refactor_plan,
        state.current_diff,
    ]):
        print("Warning finish_iteration: something is null")

    history_record = HistoryRecord(
        iteration=state.iteration,
        sandbox_result=copy.deepcopy(state.current_sandbox_result),
        refactor_plan=copy.deepcopy(state.current_refactor_plan),
        refactor_feedback=copy.deepcopy(state.current_mid_history.refactor_feedback),
        diff=copy.deepcopy(state.current_diff),
        robustness_score=state.current_robustness_score,
        code_analyst=_code_analyst,
        edge_case=_edge_case,
        security=_security,
        chaos=_chaos,
    )

    return {
        "iteration": state.iteration + 1,
        "history": state.history + [history_record],
        "current_mid_history": None,
        "current_robustness_score": None,
        "current_refactor_plan": None,
        "current_diff": None,
        "target_files": None,
        "current_refactor_actions": None,
        "iteration_start_snapshot": None,
        "test_attempts": 0,
        "refactor_messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES)]
    }