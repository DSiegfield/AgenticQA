import os

from models.responses import RefactorPlan
from state import QAState

REFACTOR_PLAN_PROMPT = """
You are a senior engineer fixing a real codebase.

Arbitor Feedback:
{refactor_feedback}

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

def refactor_plan(state: QAState):
    """
    Step 1: Decide what to change (NO code)
    """
    structured_llm = state.llm_chats.refactor_llm.with_structured_output(RefactorPlan)

    response = structured_llm.invoke(
        REFACTOR_PLAN_PROMPT.format(
            refactor_feedback=state.current_mid_history.refactor_feedback,
            focus_files=state.target_files,
        )
    )

    return {
        "current_refactor_plan": response
    }

