from state import QAState
from utils.helpers import strip_fences

EXPAND_PROMPT = """
You are expanding an existing pytest suite.

Existing tests:
{tests}

New inputs:
- Code analysis: {code_analyst}
- Edge cases: {edge_cases}
- Security: {security}
- Chaos: {chaos}

TASK:
- ADD new tests only
- DO NOT modify existing tests
- DO NOT duplicate tests
- Focus on high-impact scenarios

Return FULL updated test file.
"""

def test_writer_expand(state: QAState) -> dict:
    prompt = EXPAND_PROMPT.format(
        tests=state.tests,
        code_analyst=state.agents.code_analysis.current_output,
        edge_cases=state.agents.edge_cases.current_output,
        security=state.agents.security_probe.current_output,
        chaos=state.agents.chaos.current_output,
    )

    raw = state.llm_chats.refactor_llm.invoke(prompt).content

    return {
        "tests": strip_fences(raw),
        "errors": None
    }