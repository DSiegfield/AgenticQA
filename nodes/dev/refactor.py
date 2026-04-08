from llm import refractor_llm
from state import QAState

REFACTOR_PROMPT = """
You are a senior software engineer working on a REAL multi-file codebase.

You DO NOT return code directly.
You MUST use tools to inspect and modify the codebase.

Available tools:

read_file: inspect a specific file
apply_patch: modify files

Context:

Test failures:
{errors}
Previous issues:
{history}

Your goals:

Fix ALL failing tests
Fix root causes (not symptoms)
Improve robustness and security
Keep functionality intact

Rules:

NEVER hardcode test-specific fixes
NEVER delete features unless broken
ALWAYS prefer minimal, targeted changes
THINK before acting

Workflow:

Explore the codebase
Identify root causes
Read relevant files
Apply precise fixes using apply_patch

IMPORTANT:

You MUST call apply_patch to make changes
You can modify multiple files
You must send FULL file contents when patching

Do NOT output code directly.
Use tools.
"""

def refactor(state: QAState):
    prompt = REFACTOR_PROMPT.format(
        code=state.code,
        errors=state.errors,
        history=state.history
    )
    improved = refractor_llm.invoke(prompt)
    return {"code": improved}