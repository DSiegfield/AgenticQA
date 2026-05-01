from langchain_core.messages import AIMessage


def has_tool_calls(message) -> bool:
    """Check if an AIMessage carries tool_calls."""
    return (
        isinstance(message, AIMessage)
        and bool(getattr(message, "tool_calls", None))
    )
