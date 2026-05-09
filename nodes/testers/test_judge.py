import os
from state import QAState
from models.test_learning import load_lessons, save_lessons, Lesson, SUMMARIZE_AFTER
from pydantic import BaseModel, Field, model_validator
from typing import Literal, Optional

MAX_TEST_ATTEMPTS = int(os.getenv("MAX_TEST_ATTEMPTS", 5))


class JudgeVerdict(BaseModel):
    decision: Literal["REWRITE", "CODE_FAIL", "PASS"] = Field(
        description="""
            Decision meaning:

            REWRITE:
            - The test file is incorrect
            - The failure is caused by bad test implementation
            - Example: wrong endpoints (404), bad fixtures, invalid mocks

            CODE_FAIL:
            - The test is correct
            - The application code failed to satisfy expected behavior
            - Example: assertion errors, wrong outputs, incorrect logic

            PASS:
            - All tests passed successfully
        """
    )

    diagnosis: Optional[str] = Field(
        default=None,
        description="""
            Required ONLY when decision=REWRITE.

            Explain:
            - what is wrong in the test file
            - why it fails
            - how to fix it

            DO NOT suggest changes to application code.
        """
    )

    @model_validator(mode="after")
    def validate_diag(self):
        if self.decision == "REWRITE" and not self.diagnosis:
            raise ValueError("diagnosis required when decision=REWRITE")
        return self


class ExtractedLesson(BaseModel):
    pattern: str = Field(description="Short name for the pattern e.g. 'async fixture in sync test'")
    mistake: str = Field(description="One sentence — exactly what was done wrong")
    fix: str = Field(description="One sentence — the exact correction to apply")


# ── Prompts ────────────────────────────────────────────────────────────────────

JUDGE_PROMPT = """
    You are a Python test debugging expert.
    Your ONLY job is to detect broken test infrastructure.

    Attempt: {attempt} of {max_attempts}

    Test file:
    {tests}

    Pytest summary:
    {summary}

    Pytest errors (collection errors, import errors, fixture errors):
    {errors}

    REWRITE ONLY for technical/structural errors:
    - ImportError, NameError, AttributeError at collection time
    - Fixture errors (async fixture in sync test, missing fixtures)
    - Wrong endpoint path (404 = endpoint doesn't exist in the app)
    - Invalid mock setup (patching wrong module, wrong signature)
    - asyncio/sync mismatch
    - Any error in the "errors" section above

    CODE_FAIL for everything else:
    - Wrong status codes (401, 403, 400, 422, 500...)
    - Wrong response body or values
    - Missing validation in the app
    - Business logic not implemented
    - ANY assertion failure where the HTTP call succeeded

    PASS if all tests passed.

    CRITICAL:
    - You do NOT evaluate whether the app behavior is correct
    - You do NOT suggest what status codes the app SHOULD return
    - You ONLY detect tests that cannot run due to technical errors
    - If the "errors" section is non-empty, that is almost always a REWRITE
    - If decision=REWRITE, populate diagnosis with exactly what is wrong and how to fix it
    """

EXTRACT_LESSON_PROMPT = """
You are a QA knowledge engineer.

Diagnosis:
{diagnosis}

Extract ONE reusable lesson.

STRICT RULES:

- MUST generalize beyond this project
- NEVER mention:
  - concrete endpoint paths (/token, /auth, etc)
  - file names
  - route names
  - project-specific identifiers
  - exact code symbols

A lesson must describe:

1. The general failure pattern
2. Why it happens
3. The reusable fix strategy

Bad example:
- "Use /auth/token instead of /token"

Good example:
- "Validate mounted route prefixes before hardcoding authentication endpoints"

Return concise structured output.
"""


# ── Helpers ────────────────────────────────────────────────────────────────────

def _has_errors(result) -> bool:
    return result.tests_error > 0

def _has_failures(result) -> bool:
    return result.tests_failed > 0

def _format_summary(result) -> str:
    return (
        f"passed: {result.tests_passed} | "
        f"failed: {result.tests_failed} | "
        f"errors: {result.tests_error} | "
        f"return_code: {result.return_code}"
    )


# ── Node ───────────────────────────────────────────────────────────────────────

def test_judge(state: QAState) -> dict:
    result = state.current_sandbox_result

    if not result:
        return {"errors": "no sandbox result"}

    attempts = (state.test_attempts or 0) + 1

    # Only failures, no collection/structural errors → CODE_FAIL, skip LLM
    if _has_failures(result) and not _has_errors(result):
        return {"test_attempts": attempts, "errors": None}

    # Nothing wrong or max attempts reached → let graph continue
    if not _has_errors(result) or attempts >= MAX_TEST_ATTEMPTS:
        return {"test_attempts": attempts, "errors": None}

    summary = _format_summary(result)
    errors_section = result.errors_summary or ""

    # If errors section is empty but we have errors, fall back to full output
    if not errors_section:
        errors_section = ((result.stdout or "") + (result.stderr or ""))[-3000:]

    judge = state.llm_chats.judge_llm.with_structured_output(JudgeVerdict)

    verdict: JudgeVerdict = judge.invoke(
        JUDGE_PROMPT.format(
            attempt=attempts,
            max_attempts=MAX_TEST_ATTEMPTS,
            tests=state.tests,
            summary=summary,
            errors=errors_section,
        )
    )

    # 🟢 PASS
    if verdict.decision == "PASS":
        return {"test_attempts": attempts, "errors": None}

    # 🔵 CODE_FAIL → proceed to refactor
    if verdict.decision == "CODE_FAIL":
        return {"test_attempts": attempts, "errors": None}

    # 🔴 REWRITE → fix tests
    diagnosis = verdict.diagnosis

    # Guard: if this exact diagnosis was already tried, avoid infinite loop
    previous_diagnoses = state.previous_diagnoses or []
    if diagnosis in previous_diagnoses:
        # Same error, different attempt — give up on rewriting, treat as CODE_FAIL
        return {"test_attempts": attempts, "errors": None}

    extractor = state.llm_chats.judge_llm.with_structured_output(ExtractedLesson)
    extracted: ExtractedLesson = extractor.invoke(
        EXTRACT_LESSON_PROMPT.format(diagnosis=diagnosis)
    )

    log = load_lessons()
    log.add(Lesson(
        pattern=extracted.pattern,
        mistake=extracted.mistake,
        fix=extracted.fix,
    ))
    save_lessons(log)

    needs_summarize = len(log.lessons) >= SUMMARIZE_AFTER

    return {
        "test_attempts": attempts,
        "errors": diagnosis,
        "needs_summarize": needs_summarize,
        "test_lessons": log.lessons,
        "previous_diagnoses": previous_diagnoses + [diagnosis],
    }