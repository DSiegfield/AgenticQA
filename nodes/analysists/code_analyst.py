import os

from models.models import AgentMemory
from models.analysts import CodeAnalystOutput
from state import QAState
from utils.analyst import run_analyst

N_FINDINGS = int(os.environ.get("NUMBER_OF_FINDINGS", "5"))

ANALYST_PROMPT = """
You are a senior software engineer focused ONLY on correctness.

Your role:
- Logic bugs
- State issues
- Data flow problems
- Broken invariants

You are part of a multi-agent system.
DO NOT overlap with:
- security
- edge cases
- chaos

INPUT:

Project Structure:
{tree}

Code:
{code}

Previous findings:
{memories}

TASK:

Return AT MOST {n_findings} findings.

STRICT RULES:

- Only include REAL, high-confidence issues
- No speculation
- No duplicates
- Prefer impactful issues over minor ones

Each finding MUST include:
- type (logic/state/data-flow/invariant)
- file path
- start_line + end_line
- clear description
- impact
- confidence (0–1)
- severity (low/medium/high/critical)

If unsure about location → DO NOT include the finding.

Focus on precision over quantity.
"""

def code_analyst(state: QAState):
    prompt = ANALYST_PROMPT.format(
        tree=state.project_tree,
        code=state.format_context,
        memories=state.agents.code_analysis.retrieve_memories(),
        n_findings=N_FINDINGS
    )

    return run_analyst(
        state=state,
        agent_key="code_analysis",
        schema=CodeAnalystOutput,
        prompt=prompt,
        llm_key="dev_llm",
    )
