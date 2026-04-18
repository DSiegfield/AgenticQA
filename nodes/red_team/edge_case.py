
from models.models import AgentMemory
from state import QAState

EDGE_CASE_PROMPT = """
You are an adversarial QA engineer specialized in edge-case discovery.

This system runs in multiple iterations. Avoid repeating previously tested cases.

Code:
{code}

Known issues from previous iterations:
{memories}

Your task:
Generate NEW edge cases that are likely to break the code.

Focus on:
- None / null values
- Empty inputs
- Boundary values
- Type mismatches
- Logical corner cases

Rules:
- Do NOT repeat previous tests
- Each test must target a specific weakness

Output:
Numbered list of edge cases with explanation.
"""

def edge_case(state: QAState):
    prompt = EDGE_CASE_PROMPT.format(
        code=state.code,
        memories=state.agents.edge_cases.retrieve_memories(),
    )

    edge_cases = state.ollama_chats.hacker_llm.invoke(prompt).content
    return {
        "agents": {
            "edge_cases": {
                "current_output": edge_cases,
                "memory_outputs": state.agents.code_analysis.memory_outputs + [AgentMemory(
                    interation=state.iteration,
                    memory=edge_cases,
                )],
            }
        }
    }