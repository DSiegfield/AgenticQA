import os

from models.responses import RefactorPlan
from state import QAState
from utils.helpers import build_signals, build_signal_it0


def signals(state: QAState):

    if state.iteration == 0:
        return build_signals(state)

    if state.analysis_lvl == "Full":
        return build_signals(state)

    return build_signal_it0(state)

REFACTOR_PLAN_PROMPT = """
You are a senior engineer fixing a real codebase.

# INPUT CONTEXT
Analyst's Output (Primary issues identified):
{signals}

Test Runner Feedback (Secondary context - pay close attention to 404s vs 500s):
{refactor_feedback}

Files you are allowed to modify (STRICT — no exceptions):
{focus_files}

# CRITICAL RULES
1. STRICT FILE BOUNDARIES: You MUST ONLY plan changes for the files explicitly listed in "Allowed Target Files". If a fix requires touching an unlisted file, SKIP IT and focus only on what can be resolved within the allowed scope.
2. FIX PRIORITIZATION (CRITICAL): Always prioritize foundational API wiring (e.g., HTTP 404 Not Found, missing `include_router` calls, missing endpoints) over logic bugs, rate-limiting, or security hardening. If an endpoint returns 404, logic fixes inside that endpoint are useless.
3. ANTI-OVER-ENGINEERING: Do not plan preemptive refactors, complex threading locks, or architectural shifts unless they directly resolve a failing test. Keep fixes minimal and targeted.
4. ACTIONABLE PRECISION: For each planned change, clearly define:
   - The exact file.
   - The specific function/class.
   - The concrete logical change needed (e.g., "Add user_id ownership check", "Register orders router").
5. NO CODE: Provide the plan in clear English. Do not write actual Python code.
6. HARD EXCLUSIONS: Limit to a maximum of {n_files} files. NEVER plan changes for `test_arena.py` or any test suite files.
"""

def refactor_plan(state: QAState):
    """
    Step 1: Decide what to change (NO code)
    """
    structured_llm = state.llm_chats.refactor_llm.with_structured_output(RefactorPlan)

    response = structured_llm.invoke(
        REFACTOR_PLAN_PROMPT.format(
            signals=signals(state),
            refactor_feedback=state.current_mid_history.refactor_feedback,
            focus_files=state.target_files,
            n_files=state.number_of_files_to_focus,
        )
    )

    return {
        "current_refactor_plan": response
    }

