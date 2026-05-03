from state import QAState
from utils.helpers import strip_fences

FIX_PROMPT = """
You are a Python QA engineer.
Your previous test file failed. Apply the fix instructions and rewrite it.

You are writing tests that will run inside a controlled container.

AVAILABLE TEST TOOLING:

- pytest
- pytest-asyncio (for async tests)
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


Previous test file:
{tests}

Previous lessons you learned:
{lessons}

Fix instructions:
{diagnosis}

CRITICAL: Output a complete, runnable test file. No truncation. No markdown fences.

OUTPUT:
- Only test code
- No explanations
"""

def test_writer_fix(state: QAState) -> dict:

    prompt = FIX_PROMPT.format(
        diagnosis=state.errors,
        tests=state.tests,
        lessons=state.test_lessons,
    )

    raw = state.llm_chats.refactor_llm.invoke(prompt).content

    return {
        "tests": strip_fences(raw),
        "errors": None
    }