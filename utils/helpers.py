from langchain_core.messages import AIMessage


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