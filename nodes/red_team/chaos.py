from networkx.readwrite.json_graph import tree

from models.models import AgentMemory
from state import QAState

CHAOS_PROMPT = """
You are a chaos engineer.

Your role is STRICTLY:
→ Break the system using unpredictable runtime conditions

Other agents handle:
- Logic bugs (code_analyst)
- Edge cases (edge_case)
- Security vulnerabilities (security_probe)

Project Structure:
{tree}

Code:
{code}

Previous findings:
{memories}

Your tasks:
1. Identify race-condition-prone code
2. Identify shared state mutation risks
3. Identify async/concurrency issues
4. Identify failure cascades (one failure causing others)
5. Identify retry/timeout weaknesses

STRICTLY DO NOT:
- Report security vulnerabilities
- Report simple edge cases
- Report pure logic bugs

Output format:
- Bullet list

Each point:
[TYPE] (race/async/state/failure)
[LOCATION]
[SCENARIO]
[FAILURE MODE]

Think in terms of runtime behavior under stress.
"""

def chaos(state: QAState):
    prompt = CHAOS_PROMPT.format(
        tree=state.project_tree,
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