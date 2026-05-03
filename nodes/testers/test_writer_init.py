from state import QAState
from utils.helpers import strip_fences

TEST_WRITER_PROMPT = """
You are a senior test engineer.

You are writing tests that will run inside a controlled container.

AVAILABLE TEST TOOLING:

- pytest
- pytest-mock (mocking via `mocker`)
- httpx (HTTP client)
- requests (HTTP client alternative)
- freezegun (time control)
- hypothesis (property-based testing)

ENVIRONMENT CONSTRAINTS:

- You CANNOT install new dependencies
- You MUST use only the tools listed above
- Tests must run with: pytest -q
- Assume a clean environment

PROJECT CODE:
{code}

Signals:
- Code Analysis: {code_analyst}
- Edge Cases: {edge_cases}
- Security: {security}
- Chaos: {chaos_inputs}

Previous lessons you learned:
{lessons}

RULES:

- Prefer pytest style
- Use httpx for HTTP testing (NOT other clients)
- Use pytest.mark.asyncio for async
- Keep tests deterministic
- Avoid external network calls
- Mock when necessary
- Keep it simple, under 750 lines of code

STRICTLY FORBIDDEN:

- Importing libraries not listed above
- Using unittest framework
- Using random non-deterministic behavior
- Using Async functions

Forbidden patterns (NEVER use these):
- async def test_* — all tests must be synchronous
- @pytest.mark.asyncio — forbidden
- httpx.AsyncClient — forbidden, use TestClient only
- async def fixture — forbidden, all fixtures must be synchronous
- app.dependency_overrides.get("...") — uses function references as keys, not strings

CRITICAL: Output a complete, runnable test file. No truncation. No markdown fences.

OUTPUT:
- Only test code
- No explanations
"""

def test_writer_init(state: QAState) -> dict:
    prompt = TEST_WRITER_PROMPT.format(
        code=state.format_context,
        code_analyst=state.agents.code_analysis.current_output,
        edge_cases=state.agents.edge_cases.current_output,
        security=state.agents.security_probe.current_output,
        chaos_inputs=state.agents.chaos.current_output,
        lessons=state.test_lessons
    )

    raw = state.llm_chats.refactor_llm.invoke(prompt).content

    return {
        "tests": strip_fences(raw),
        "errors": None
    }