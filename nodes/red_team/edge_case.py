
from models.models import AgentMemory
from state import QAState

EDGE_CASE_PROMPT = """
You are a specialist in edge-case and boundary testing.

Your role in this system is STRICTLY:
→ Find edge cases that break functionality at the limits

Other agents handle:
- Logic bugs (code_analyst)
- Security vulnerabilities (security_probe)
- Chaos/adversarial behavior (chaos)

Project Structure:
{tree}

Code:
{code}

Previous findings:
{memories}

Your tasks:
1. Identify boundary value issues (0, 1, max, empty, null)
2. Identify invalid input handling (None, wrong types, empty strings)
3. Identify numerical extremes (overflow, precision loss, negative values)
4. Identify collection edge cases (empty lists, single element, large inputs)

STRICTLY DO NOT:
- Report logic bugs (unless triggered by edge input)
- Report security vulnerabilities
- Speculate about attacks

Output format:
- Bullet list

Each point:
[TYPE] (boundary/input/collection/numeric)
[LOCATION]
[EDGE CASE]
[EXPECTED BREAK]

Be concrete. Provide real edge scenarios.
"""

def edge_case(state: QAState):
    prompt = EDGE_CASE_PROMPT.format(
        tree=state.project_tree,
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