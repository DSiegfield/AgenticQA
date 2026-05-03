from langchain_core.messages import AIMessage

from state import QAState


def has_tool_calls(message) -> bool:
    """Check if an AIMessage carries tool_calls."""
    return (
        isinstance(message, AIMessage)
        and bool(getattr(message, "tool_calls", None))
    )


def strip_fences(text: str) -> str:
    lines = text.strip().splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def should_skip_analysis(state: QAState) -> bool:
    if not state.current_diff:
        return True  # nada mudou

    changed_files = list(state.current_diff.keys())

    # Se mudou muita coisa → não skip
    if len(changed_files) > 3:
        return False

    # Se mudou ficheiros fora do target → cuidado
    if state.target_files:
        overlap = set(changed_files) & set(state.target_files)
        if not overlap:
            return False

    return True