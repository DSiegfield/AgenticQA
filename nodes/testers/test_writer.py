from nodes.testers.prompts import TEST_BASE_PROMPT, TEST_WRITE_PROMPT, TEST_EXPAND_PROMPT, TEST_FIX_PROMPT
from state import QAState
from utils.helpers import strip_fences

def _build_signals(state: QAState) -> str:
    return f"""
Code Analysis:
{state.agents.code_analysis.current_output}

Edge Cases:
{state.agents.edge_cases.current_output}

Security:
{state.agents.security_probe.current_output}

Chaos:
{state.agents.chaos.current_output}
"""

def _build_test_prompt(template: str, **kwargs) -> str:
    return template.format(
        base=TEST_BASE_PROMPT,
        **kwargs
    )

def test_writer(state: QAState) -> dict:
    mode = getattr(state, "test_mode", None) or "INIT"

    # 🔥 fallback safety
    if not state.llm_chats:
        raise ValueError("test_writer: llm_chats not configured")

    # ─────────────────────────────
    # FIX MODE
    # ─────────────────────────────
    if mode == "FIX" and state.tests:
        prompt = _build_test_prompt(
            TEST_FIX_PROMPT,
            tests=state.tests,
            diagnosis=state.errors or "",
            lessons=getattr(state, "test_lessons", ""),
        )

    # ─────────────────────────────
    # EXPAND MODE
    # ─────────────────────────────
    elif mode == "EXPAND" and state.tests:
        prompt = _build_test_prompt(
            TEST_EXPAND_PROMPT,
            tests=state.tests,
            signals=_build_signals(state),
            lessons=getattr(state, "test_lessons", ""),
        )

    # ─────────────────────────────
    # HOLD MODE (não faz nada)
    # ─────────────────────────────
    elif mode == "HOLD":
        return {}

    # ─────────────────────────────
    # INIT MODE (default)
    # ─────────────────────────────
    else:
        prompt = _build_test_prompt(
            TEST_WRITE_PROMPT,
            code=state.format_context,
            signals=_build_signals(state),
            lessons=getattr(state, "test_lessons", ""),
        )

    # ─────────────────────────────
    # LLM CALL
    # ─────────────────────────────
    response = state.llm_chats.test_writer_llm.invoke(prompt)

    raw = response.content if hasattr(response, "content") else str(response)

    cleaned = strip_fences(raw)

    # 🔥 HARD SAFETY (resolve o teu erro anterior)
    if not cleaned or not isinstance(cleaned, str):
        return {
            "errors": "test_writer returned empty output",
        }

    return {
        "tests": cleaned,
        "errors": None,
    }