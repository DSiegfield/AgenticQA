TEST_BASE_PROMPT = """
You are a senior test engineer writing pytest tests.

ENVIRONMENT:

- Tests run with: pytest -q
- Clean environment
- No external network

AVAILABLE TOOLS:

- pytest
- pytest-mock (mocker)
- httpx (use TestClient only)
- requests
- freezegun
- hypothesis

CONSTRAINTS:

- No new dependencies
- Deterministic tests only
- Mock when needed
- Keep tests simple (< 750 Lines of Code)

STRICTLY FORBIDDEN:

- unittest
- random behavior
- async tests
- async fixtures
- httpx.AsyncClient
- pytest.mark.asyncio
- dependency_overrides misuse

CRITICAL:

- Output full runnable file
- No truncation
- No markdown fences
- No explanations

OUTPUT:
Only Python test code
"""

TEST_WRITE_PROMPT = """
{base}

PROJECT CODE:
{code}

Signals:
{signals}

Lessons:
{lessons}

TASK:
Write a complete test suite covering:
- main flows
- edge cases
- critical paths
"""

TEST_FIX_PROMPT = """
{base}

Previous test file:
{tests}

Lessons:
{lessons}

Fix instructions:
{diagnosis}

TASK:
Fix the test file. Keep structure but correct errors.
"""

TEST_EXPAND_PROMPT = """
{base}

Existing tests:
{tests}

Signals:
{signals}

Lessons:
{lessons}

TASK:
Add a single new test to improve coverage.

Rules:
- DO NOT rewrite existing tests
- ONLY append new tests
- Avoid duplicates
"""