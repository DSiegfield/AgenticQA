import copy

from altair.utils import deprecated

from utils.workspace import read_codebase, snapshot_workspace, compute_diff
from state import QAState
from models.models import HistoryRecord, IterationMidHistory


def prepare_workspace(state: QAState):
    code, tree = read_codebase(state.workspace, preview_only=False)
    return {
        "code": code,
        "project_tree": tree
    }

def build_focused_context(state: QAState):
    code, _ = read_codebase(
    workspace_path=state.workspace,
    focus_files=state.target_files,
    preview_only=True,
    )

    return {
        "code": code
    }

def capture_snapshot(state: QAState):
    """
    Capture BEFORE state
    """
    snapshot = snapshot_workspace(state.workspace)


    return {
        "iteration_start_snapshot": snapshot
    }

def track_diff(state: QAState):
    """
    Compare BEFORE vs AFTER
    """
    before = state.iteration_start_snapshot
    after = snapshot_workspace(state.workspace)

    diff = compute_diff(before, after)

    return {
        "current_diff": diff
    }

def end_analysis(state: QAState):
    _code_analyst = state.agents.code_analysis.retrieve_memory_from_iteration(state.iteration)
    _edge_case = state.agents.edge_cases.retrieve_memory_from_iteration(state.iteration)
    _security = state.agents.security_probe.retrieve_memory_from_iteration(state.iteration)
    _chaos = state.agents.chaos.retrieve_memory_from_iteration(state.iteration)

def save_mid_history(state: QAState):

    history = IterationMidHistory(
        sandbox_result=state.current_sandbox_result,
        robustness_score=state.current_robustness_score,
        code_analyst=state.agents.code_analysis.retrieve_memory_from_iteration(state.iteration),
        edge_case=state.agents.edge_cases.retrieve_memory_from_iteration(state.iteration),
        security=state.agents.security_probe.retrieve_memory_from_iteration(state.iteration),
        chaos=state.agents.chaos.retrieve_memory_from_iteration(state.iteration),
    )

    return {
        "current_mid_history": history
    }

def finish_iteration(state: QAState):

    _code_analyst = state.agents.code_analysis.retrieve_memory_from_iteration(state.iteration)
    _edge_case = state.agents.edge_cases.retrieve_memory_from_iteration(state.iteration)
    _security = state.agents.security_probe.retrieve_memory_from_iteration(state.iteration)
    _chaos = state.agents.chaos.retrieve_memory_from_iteration(state.iteration)

    if (
            not state.current_sandbox_result or
            not state.current_robustness_score or
            not state.current_refactor_plan or
            not state.current_diff
    ):
        raise ValueError("Current Data not completed")

    history_record = HistoryRecord(
        iteration = state.iteration,
        sandbox_result=copy.deepcopy(state.current_sandbox_result),
        refactor_plan=copy.deepcopy(state.current_refactor_plan),
        diff=copy.deepcopy(state.current_diff),
        robustness_score=state.current_robustness_score,
        code_analyst=_code_analyst,
        edge_case=_edge_case,
        security=_security,
        chaos=_chaos
    )

    return {
        "iteration": state.iteration + 1,
        "history": state.history + [history_record],
        #"current_record": None,
        "current_mid_history": None,
        "current_robustness_score": None,
        "current_refactor_plan": None,
        "current_diff": None,
        "current_sandbox": None,
        "target_files": None,
        "current_refactor_actions": None,
        "iteration_start_snapshot": None,
        "test_attempts": 0
    }
