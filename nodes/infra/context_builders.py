from utils.workspace import read_codebase
from state import QAState

def prepare_workspace(state: QAState):
    code, tree = read_codebase(state.workspace)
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