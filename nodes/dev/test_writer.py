from state import QAState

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
- Try to Keep the file under 1000 lines of code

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

CRITICAL:
- You MUST write complete, runnable test files
- NEVER truncate or summarize — output the full file
- End the file with a newline after the last test function

OUTPUT:

- Only test code
- No explanations
"""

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
- Try to Keep the file under 1000 lines of code

STRICTLY FORBIDDEN:

- Importing libraries not listed above
- Using unittest framework
- Using random non-deterministic behavior

CRITICAL:
- You MUST write complete, runnable test files
- NEVER truncate or summarize — output the full file
- End the file with a newline after the last test function

Previous test file:
{tests}

Previous lessons you learned:
{lessons}

Fix instructions:
{diagnosis}

Return ONLY the corrected Python code. No markdown. No explanations.
"""


def _strip_fences(text: str) -> str:
    lines = text.strip().splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def test_writer(state: QAState) -> dict:
    if state.errors and state.tests:
        prompt = FIX_PROMPT.format(
            #code=state.format_context,
            diagnosis=state.errors,
            tests=state.tests,
            lessons=state.test_lessons,
        )
    else:
        prompt = TEST_WRITER_PROMPT.format(
            code=state.format_context,
            code_analyst=state.agents.code_analysis.current_output,
            edge_cases=state.agents.edge_cases.current_output,
            security=state.agents.security_probe.current_output,
            chaos_inputs=state.agents.chaos.current_output,
            lessons=state.test_lessons
        )

    raw = state.llm_chats.dev_llm.invoke(prompt).content
    return {"tests": _strip_fences(raw), "errors": None}