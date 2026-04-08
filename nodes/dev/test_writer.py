from llm import dev_llm
from state import QAState

TEST_WRITER_PROMPT = """
You are a Python QA engineer.

Your job is to convert scenarios into executable pytest tests.

Code under test:
{code}

Geral Code Analysis:
{analysis}

Possible Edge Cases:
{edge_cases}

Possible Extreme Inputs:
{chaos_inputs}

Vulnerabilities Found:
{vulnerabilities}

Requirements:
- Use pytest
- Each test must be independent
- Include assertions
- Handle expected failures gracefully
- Do NOT crash pytest itself
- All tests must be executable in a single file

Rules:
- Use clear test names
- Cover all scenarios
- Import the target code correctly

Output:
Return ONLY valid Python pytest code.

No explanations.
"""


def test_writer(state: QAState):
    prompt = TEST_WRITER_PROMPT.format(
        code=state.code,
        analysis=state.agents.code_analysis.current_output,
        edge_cases=state.agents.code_analysis.current_output,
        vulnerabilities=state.agents.security_probe.current_output,
        chaos_inputs=state.agents.chaos.current_output,
    )

    tests = dev_llm.invoke(prompt)
    return {"tests": tests}