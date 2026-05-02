from typing import Type
from pydantic import BaseModel
from models.models import AgentMemory
from state import QAState


def run_analyst(
    *,
    state: QAState,
    agent_key: str,
    schema: Type[BaseModel],
    prompt: str,
    llm_key: str = "dev_llm",  # ou hacker_llm
) -> dict:
    """
    Generic runner for analyst agents.

    Handles:
    - structured output
    - error fallback
    - memory storage
    """

    llm = getattr(state.llm_chats, llm_key)
    structured_llm = llm.with_structured_output(schema)

    try:
        parsed = structured_llm.invoke(prompt)
    except Exception as e:
        print(f"{agent_key} parsing failed:", e)
        parsed = schema(findings=[])

    agent = getattr(state.agents, agent_key)

    parsed_dumped = parsed.model_dump()

    return {
        "agents": {
            agent_key: {
                "current_output": parsed_dumped,
                "memory_outputs": agent.memory_outputs + [
                    AgentMemory(
                        iteration=state.iteration,
                        memory=parsed_dumped,
                    )
                ],
            }
        }
    }