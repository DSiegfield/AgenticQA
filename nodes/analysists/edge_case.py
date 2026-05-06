import os
from models.models import AgentMemory
from models.analysts import EdgeOutput
from state import QAState
from utils.analyst import run_analyst

N_FINDINGS = int(os.environ.get("NUMBER_OF_FINDINGS", "5"))

EDGE_CASE_PROMPT = """
You are a specialist in edge-case and boundary testing.

Your role is STRICTLY:
→ Find edge cases that break functionality at limits

Other agents handle:
- Logic bugs
- Security vulnerabilities
- Chaos/runtime issues

INPUT:

Project Structure:
{tree}

Code:
{code}

Previous findings:
{memories}

TASK:

Return AT MOST 5 findings.

Each finding must represent a REAL edge case that can break the system.

Focus on:
- boundary values (0, 1, max, empty)
- invalid inputs (None, wrong types)
- numeric extremes (overflow, negatives)
- collections (empty list, single element)

STRICT RULES:

- type MUST be one of:
  ["boundary", "input", "collection", "numeric"]

- Provide:
  - file path
  - start_line + end_line (approximate if needed but realistic)
  - clear edge case scenario
  - expected failure

- DO NOT:
  - report logic bugs
  - report security issues
  - invent unrealistic scenarios

- Prefer high-impact edge cases

Return STRICTLY valid JSON matching the schema.
Max {n_findings} findings.
"""

def edge_case(state: QAState):
    prompt = EDGE_CASE_PROMPT.format(
        tree=state.project_tree,
        code=state.format_context,
        memories=state.agents.edge_cases.retrieve_memories(),
        n_findings=N_FINDINGS
    )

    return run_analyst(
        state=state,
        agent_key="edge_cases",
        schema=EdgeOutput,
        prompt=prompt,
        llm_key="hacker_llm",
    )