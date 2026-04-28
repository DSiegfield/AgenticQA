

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
    state.history.append(state.current_mid_history)

    prompt = CHRONICLER_PROMPT.format(
        history=state.history,
    )

    structured_llm = state.llm_chats.judge_llm.with_structured_output(ChroniclerReport)

    response = structured_llm.invoke(prompt)

    return {
        "report": response
    }

