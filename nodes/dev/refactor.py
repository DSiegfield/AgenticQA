from typing import Literal, List

from pydantic import BaseModel, Field

from models.responses import RefactorPlan
from state import QAState


REFACTOR_PLAN_PROMPT = """
You are a senior engineer fixing a real codebase.

Errors:
{errors}

History:
{history}

Focus files:
{focus_files}

Rules:
Be consistent with the schema descriptions.

No code
Be precise
Max 5 files
"""

REFACTOR_EXEC_PROMPT = """
You are implementing fixes in a real codebase.

Apply the following changes:

{instructions}

Rules:

Use apply_patch
Send FULL file contents
Keep changes minimal
"""

def refactor_plan(state: QAState):
    """
    Step 1: Decide what to change (NO code)
    """
    structured_llm = state.ollama_chats.refactor_llm.with_structured_output(RefactorPlan)

    response = structured_llm.invoke(
        REFACTOR_PLAN_PROMPT.format(
            errors=state.errors,
            history=state.history,
            focus_files=state.target_files,
        )
    )

    return {
        "current_refactor_plan": response
    }

def refactor_execute(state: QAState):
    """
    Step 2: Execute changes using tools
    """
    plan: RefactorPlan = state.current_refactor_plan

    if not plan or not plan.requires_patch:
        return {}

    instructions = "\n".join([
        f"{c.file_path}: {c.description}"
        for c in plan.changes
    ])

    response = state.ollama_chats.refactor_llm.invoke(
        REFACTOR_EXEC_PROMPT.format(
            instructions=instructions
        )
    )

    return {
        "current_refactor_actions": instructions,
        #"last_tool_output": response
    }