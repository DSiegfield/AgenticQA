
from models.models import AgentMemory
from state import QAState

CHAOS_PROMPT = """
You are a chaos testing agent.

Your job is to stress the system with unpredictable and extreme inputs.

This is an iterative system:
- Increase chaos level each iteration
- Avoid repeating previous inputs

Code:
{code}

Previous chaos inputs:
{memories}

Your task:
Generate extreme and absurd test inputs.

Think:
- Very large inputs
- Random nested structures
- Invalid encodings
- Mixed data types
- Corrupted formats

Output:
List of chaotic inputs with brief reasoning.
"""

def chaos(state: QAState):
    prompt = CHAOS_PROMPT.format(
        code=state.code,
        memories=state.agents.chaos.retrieve_memories(),
    )

    chaos_inputs = state.ollama_chats.hacker_llm.invoke(prompt).content
    return {
        "agents": {
            "edge_cases": {
                "chaos": chaos_inputs,
                "memory_outputs": state.agents.code_analysis.memory_outputs + [AgentMemory(
                    interation=state.iteration,
                    memory=chaos_inputs,
                )],
            }
        }
    }