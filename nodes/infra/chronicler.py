from copy import deepcopy
from typing import List

from models.responses import ChroniclerReport
from models.models import IterationMidHistory, HistoryRecord
from state import QAState

CHRONICLER_PROMPT = """
You are a senior software auditor.

Analyze an iterative QA system.

INPUT:

{history}

TASK:

Return a structured JSON report.

Focus on:

* Root causes vs fixes
* Plan vs actual execution (diff)
* Evolution across iterations

Rules:

* Do NOT hallucinate
* Use only given data
* Be precise
  """

# ─────────────────────────────────────────────

# Node

# ─────────────────────────────────────────────

def chronicler(state: QAState):

    # history : List[IterationMidHistory | HistoryRecord]
    # if len(state.history) == 0:
    #     history = [state.current_mid_history]
    # else: history = state.history
    
    # if state.current_mid_history:
    #     if not history or history[-1].iteration != state.current_mid_history.iteration:

    # Save Tokens
    state.history.append(state.current_mid_history)
    relevant_history = deepcopy(state.history)

    for history in relevant_history:
        history.sandbox_result.stdout = ""
        history.sandbox_result.stderr = ""
        history.sandbox_result.failures_summary = None


    prompt = CHRONICLER_PROMPT.format(
        history=relevant_history,
    )

    structured_llm = state.llm_chats.judge_llm.with_structured_output(ChroniclerReport)

    response = structured_llm.invoke(prompt)

    return {
        "report": response,
        "history": state.history + [state.current_mid_history],
    }

