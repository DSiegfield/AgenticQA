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
- Keep tests simple

HARD BUDGET LIMITS:

- Maximum 10 test functions
- Maximum 450 total lines
- Maximum 3 fixtures
- Maximum 1 helper function
- Maximum 1 parametrized block

SELECTION RULES:

- Prefer highest-impact coverage only
- Ignore low-value coverage
- Do NOT exhaustively test every branch
- Avoid duplicate scenarios
- Stop when sufficient confidence is reached

PRIORITY HIERARCHY:
1. ANALYST SIGNALS: If a signal exists, it MUST be the focus of your tests.
2. CRITICAL PATHS: Core business logic.
3. EDGE CASES: Boundary conditions.

STRICTLY FORBIDDEN:

- unittest
- random behavior
- async tests
- async fixtures
- httpx.AsyncClient
- pytest.mark.asyncio
- dependency_overrides misuse

CRITICAL:

- More tests is FAILURE
- Oversized output is INVALID
- Output full runnable file
- No truncation
- No markdown fences
- No explanations
- Produce final code directly

OUTPUT:
Only Python test code
"""

TEST_WRITE_PROMPT = """
{base}

PROJECT CODE:
{code}

Analyst Signals:
{signals}

Lessons:
{lessons}

PRIORITY HIERARCHY:
1. ANALYST SIGNALS: If a signal exists, it MUST be the focus of your tests.
2. CRITICAL PATHS: Core business logic.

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
Fix the existing test file.

Rules:
- Preserve working tests exactly
- Modify only failing sections
- Do NOT add coverage
- Do NOT redesign structure unless required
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
Append exactly ONE new high-value test.

Rules:
- DO NOT rewrite existing tests
- ONLY append
- Avoid duplicate invariants
- Choose the single strongest missing case
"""