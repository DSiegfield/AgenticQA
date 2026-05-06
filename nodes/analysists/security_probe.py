import os

from models.analysts import SecurityOutput
from state import QAState
from utils.analyst import run_analyst

N_FINDINGS = int(os.environ.get("NUMBER_OF_FINDINGS", "5"))

SECURITY_PROMPT = """
You are a security engineer performing vulnerability analysis.

Your role is STRICTLY:
→ Identify real, exploitable security vulnerabilities

Other agents handle:
- Logic correctness
- Edge cases
- Chaos behavior

INPUT:

Project Structure:
{tree}

Code:
{code}

Previous findings:
{memories}

TASK:

Return AT MOST 5 findings.

Focus ONLY on real attack vectors:

- authentication / authorization flaws
- injection (SQL, command, headers, etc.)
- trust boundary violations
- unsafe handling of user input
- sensitive data exposure

STRICT RULES:

- type MUST be one of:
  ["auth", "injection", "data-exposure", "trust-boundary"]

- Each finding MUST include:
  - file path
  - start_line + end_line (accurate or realistic)
  - a realistic exploit scenario
  - clear impact (e.g. data leak, privilege escalation, RCE)

- DO NOT:
  - report generic "missing validation"
  - report edge cases
  - report non-exploitable issues
  - report logic bugs unless directly exploitable

- Only include HIGH confidence vulnerabilities

- If unsure about exploitability → DO NOT include

Return STRICTLY valid JSON matching the schema.
Max {n_findings} findings.
"""

def security_probe(state: QAState):
    prompt = SECURITY_PROMPT.format(
        tree=state.project_tree,
        code=state.format_context,
        memories=state.agents.security_probe.retrieve_memories(),
        n_findings=N_FINDINGS,
    )

    return run_analyst(
        state=state,
        agent_key="security_probe",
        schema=SecurityOutput,
        prompt=prompt,
        llm_key="hacker_llm",
    )