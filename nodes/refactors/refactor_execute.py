
from langchain_core.messages import HumanMessage

from models.models import HistoryRecord
from models.responses import RefactorPlan
from state import QAState
from utils.workspace import read_file, apply_patch


REFACTOR_EXEC_PROMPT = """
You are implementing fixes in a real codebase.

Workspace path: 
{workspace}

Project structure:
{tree}

Apply the following changes:
{instructions}

Your Past Refactors (if any):
{past_refactors}

Rules:
- Use read_file ONLY if you need to verify the exact current content of a file before patching
- Call apply_patch for ALL files that need changes — do not stop after the first patch
- File paths MUST match exactly the paths shown in the project structure above
- Send FULL file contents for every modified file — never partial
- Only modify files listed in the instructions
- Keep changes minimal — do not refactors unrelated code
- You MUST patch every file in the instructions before responding
- Only after ALL patches have been applied, respond with a plain text summary of what was changed
- Never Read or modify test_arena.py

CRITICAL:
- You MUST call apply_patch if any fix is required
- If is already fixed do not call apply_patch
- If you identify a fix but do not call apply_patch → this is a failure
- Do NOT return a summary unless at least one patch was applied
"""

def refactor_execute(state: QAState):
    plan: RefactorPlan = state.current_refactor_plan

    past_refactors = [x.diff for x in state.history if isinstance(x,HistoryRecord)]

    if not plan:
        return {}

    llm = state.llm_chats.refactor_llm.bind_tools(
        tools=[read_file, apply_patch]
    )

    if not state.refactor_messages:
        instructions = "\n".join([
            f"{c.file_path}: {c.description}"
            for c in plan.changes
        ])

        initial = HumanMessage(content=REFACTOR_EXEC_PROMPT.format(
            workspace=str(state.workspace),
            tree=state.project_tree,
            instructions=instructions,
            past_refactors=past_refactors if len(past_refactors) > 0 else "First Refactor, No past refactors found",
        ))

        messages = [initial]
    else:
        messages = state.refactor_messages

    response = llm.invoke(messages)

    return {
        "current_refactor_actions": response,
        "refactor_messages": [response],  # add_messages faz append
    }