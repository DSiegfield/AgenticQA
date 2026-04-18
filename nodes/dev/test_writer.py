from state import QAState

TEST_WRITER_PROMPT = """
You are a Python QA engineer.
Your job is to convert scenarios into executable pytest tests.

Code under test:
{code}

General Code Analysis:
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

Output rules (CRITICAL):
- Return ONLY raw Python code
- Do NOT wrap in markdown fences (no ```)
- Do NOT add any explanation, comment, or preamble outside the code
- The first character of your response must be a valid Python token (import, def, #, etc.)
"""


def _strip_fences(text: str) -> str:
    """
    Remove markdown code fences the LLM may add despite instructions.
    Handles ```python, ```py, ``` and trailing fences.
    """
    lines = text.strip().splitlines()

    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]

    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]

    return "\n".join(lines).strip()


def test_writer(state: QAState):
    prompt = TEST_WRITER_PROMPT.format(
        code=state.code,
        analysis=state.agents.code_analysis.current_output,
        edge_cases=state.agents.edge_cases.current_output,
        vulnerabilities=state.agents.security_probe.current_output,
        chaos_inputs=state.agents.chaos.current_output,
    )

    raw = state.ollama_chats.dev_llm.invoke(prompt).content
    tests = _strip_fences(raw)

    return {"tests": tests}