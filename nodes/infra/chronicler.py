from copy import deepcopy
from typing import List

from models.responses import ChroniclerReport
from models.models import IterationMidHistory, HistoryRecord
from state import QAState

CHRONICLER_PROMPT = """
You are a senior software audit historian specializing in security and architectural integrity.

Analyze ONLY the provided iteration history. Your goal is to determine if the software is truly robust or merely "passing tests" by masking issues.

CRITICAL PRIORITIZATION:
- VULNERABILITY FIXES > TEST FIXES. A green test suite is irrelevant if core logic vulnerabilities or security gaps persist.
- Logic/Security integrity is the primary driver of the final score and production readiness.

INPUT:
{history}

FIELD REQUIREMENTS:

iteration_timeline:
- Summarize each iteration. 
- Distinguish between "Fixing the Code" and "Fixing the Test".

vulnerabilities:
- Only issues explicitly observed.
- Status: fixed / partial / open.
- Note: If a vulnerability is "fixed" but the test was simply deleted or bypassed, mark as "open/unresolved".

convergence:
- Infer trend based on the elimination of core risks.
- The Robustness Score MUST be heavily weighted (80%) on vulnerability resolution and only 20% on test pass rates.

final_assessment:
- Production readiness requires all "Critical" and "High" vulnerabilities to be "fixed".
- If tests pass but vulnerabilities remain, the system is UNSTABLE/UNSAFE.

STRICT RULES:
- The LAST ITERATION is a verification-only phase; it never includes refactors or fixes. Do not penalize it for "lack of progress" in code changes.
- NEVER invent files/issues.
- NEVER infer fixes not shown in the diff.
- Prefer omission over speculation.
- If evidence is missing, leave the field empty.
"""


def chronicler(state: QAState):

    history = state.history.copy()

    if state.current_mid_history:
        history.append(state.current_mid_history)

    relevant_history = deepcopy(history)

    # token trimming
    for item in relevant_history:
        if item.sandbox_result:
            item.sandbox_result.stdout = ""
            item.sandbox_result.stderr = ""
            item.sandbox_result.failures_summary = None

    prompt = CHRONICLER_PROMPT.format(
        history=relevant_history
    )

    llm = state.llm_chats.judge_llm.with_structured_output(
        ChroniclerReport
    )

    response = llm.invoke(prompt)

    return {
        "report": response,
        "history": history,
    }
