from typing import Literal, List

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from models.responses import RefactorPlan
from state import QAState
from utils.workspace import read_file, apply_patch

REFACTOR_PLAN_PROMPT = """
You are a senior engineer fixing a real codebase.

History:
{history}

Files you are allowed to modify (STRICT — no exceptions):
{focus_files}

Rules:
- You MUST only plan changes to the files listed above — ignore everything else in the history
- If a fix requires changing a file not in the list above, skip it
- No code — plan only
- Be precise about what needs to change and why
- Max 3 files
- Never touch test_arena.py
"""

REFACTOR_EXEC_PROMPT = """
You are implementing fixes in a real codebase.

Workspace path: 
{workspace}

Project structure:
{tree}

Apply the following changes:
{instructions}

Rules:
- Use read_file ONLY if you need to verify the exact current content of a file before patching
- Call apply_patch for ALL files that need changes — do not stop after the first patch
- File paths MUST match exactly the paths shown in the project structure above
- Send FULL file contents for every modified file — never partial
- Only modify files listed in the instructions
- Keep changes minimal — do not refactor unrelated code
- You MUST patch every file in the instructions before responding
- Only after ALL patches have been applied, respond with a plain text summary of what was changed
- Never Read or modify test_arena.py
"""

def refactor_plan(state: QAState):
    """
    Step 1: Decide what to change (NO code)
    """
    structured_llm = state.llm_chats.refactor_llm.with_structured_output(RefactorPlan)

    response = structured_llm.invoke(
        REFACTOR_PLAN_PROMPT.format(
            history=state.current_mid_history,
            focus_files=state.target_files,
        )
    )

    return {
        "current_refactor_plan": response
    }

def refactor_execute(state: QAState):
    plan: RefactorPlan = state.current_refactor_plan
    if not plan or not plan.requires_patch:
        return {}

    refactor_llm_with_tools = state.llm_chats.refactor_llm.bind_tools(tools=[read_file, apply_patch])

    if not state.refactor_messages:
        instructions = "\n".join([
            f"{c.file_path}: {c.description}"
            for c in plan.changes
        ])
        initial_message = HumanMessage(content=REFACTOR_EXEC_PROMPT.format(
            workspace=str(state.workspace),
            tree=state.project_tree,
            instructions=instructions,
        ))
        messages = [initial_message]
    else:
        messages = state.refactor_messages  # already accumulated by add_messages

    response = refactor_llm_with_tools.invoke(messages)

    new_messages = ([initial_message] if not state.refactor_messages else []) + [response]

    return {
        "current_refactor_actions": response,  # full AIMessage
        "refactor_messages": new_messages,     # only new messages, add_messages appends
    }