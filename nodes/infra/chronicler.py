
from llm import judge_llm
from models.responses import ChroniclerReport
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

    prompt = CHRONICLER_PROMPT.format(
        history=state.history,
    )

    structured_llm = judge_llm.with_structured_output(ChroniclerReport)

    response = structured_llm.invoke(prompt)

    return {
        "report": response
    }

