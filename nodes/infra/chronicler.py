

from models.responses import ChroniclerReport
from models.models import OneHistory, HistoryRecord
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

    history : OneHistory | HistoryRecord
    if len(state.history) == 0:
        history = OneHistory(
            robustness_score=state.current_robustness_score,
            code_analyst=state.agents.code_analysis.retrieve_memory_from_iteration(state.iteration),
            edge_case= state.agents.edge_cases.retrieve_memory_from_iteration(state.iteration),
            security = state.agents.security_probe.retrieve_memory_from_iteration(state.iteration),
            chaos = state.agents.chaos.retrieve_memory_from_iteration(state.iteration),
        )
    else: history = state.history

    prompt = CHRONICLER_PROMPT.format(
        history=history,
    )

    structured_llm = state.ollama_chats.judge_llm.with_structured_output(ChroniclerReport)

    response = structured_llm.invoke(prompt)

    return {
        "report": response
    }

