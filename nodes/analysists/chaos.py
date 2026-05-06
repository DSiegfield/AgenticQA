import os

from models.analysts import ChaosOutput
from state import QAState
from utils.analyst import run_analyst

N_FINDINGS = int(os.environ.get("NUMBER_OF_FINDINGS", "5"))

CHAOS_PROMPT = """
You are a chaos engineer.

Your role is STRICTLY:
→ Identify runtime failure scenarios under stress and unpredictable conditions

Other agents handle:
- Logic bugs
- Edge cases
- Security vulnerabilities

INPUT:

Project Structure:
{tree}

Code:
{code}

Previous findings:
{memories}

TASK:

Return AT MOST 5 findings.

Focus ONLY on runtime/system behavior:

- race conditions
- async/concurrency issues
- shared mutable state
- cascading failures
- retry/timeout weaknesses

STRICT RULES:

- type MUST be one of:
  ["race", "async", "state", "failure"]

- Each finding MUST include:
  - file path
  - start_line + end_line (realistic, not random)
  - a concrete runtime scenario
  - a clear failure mode (what breaks and how)

- DO NOT:
  - report security issues
  - report edge cases
  - report simple logic bugs

- Prefer real-world production failure scenarios

- If unsure about location → DO NOT include the finding

Return STRICTLY valid JSON matching the schema.
Max {n_findings} findings.
"""

def chaos(state: QAState):
    prompt = CHAOS_PROMPT.format(
        tree=state.project_tree,
        code=state.format_context,
        memories=state.agents.chaos.retrieve_memories(),
        n_findings=N_FINDINGS,
    )

    return run_analyst(
        state=state,
        agent_key="chaos",
        schema=ChaosOutput,
        prompt=prompt,
        llm_key="hacker_llm",
    )