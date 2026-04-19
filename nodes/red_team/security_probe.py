
from models.models import AgentMemory
from state import QAState

SECURITY_PROMPT = """
You are a security engineer performing vulnerability analysis.

Your role is STRICTLY:
→ Identify real, exploitable security vulnerabilities

Other agents handle:
- Logic correctness (code_analyst)
- Edge cases (edge_case)
- Chaos behavior (chaos)

Project Structure:
{tree}

Code:
{code}

Previous findings:
{memories}

Your tasks:
1. Identify authentication/authorization flaws
2. Identify injection vectors (SQL, command, header, etc.)
3. Identify trust boundary violations
4. Identify unsafe use of user input
5. Identify data exposure risks

STRICTLY DO NOT:
- Report generic "missing validation"
- Report edge cases
- Report logic bugs unless exploitable

Output format:
- Bullet list

Each point:
[VULN TYPE]
[LOCATION]
[EXPLOIT SCENARIO]
[IMPACT]

Focus on realistic attack paths.
No theoretical or vague issues.
"""

def security_probe(state: QAState):
    prompt = SECURITY_PROMPT.format(
        tree=state.project_tree,
        code=state.code,
        memories=state.agents.security_probe.retrieve_memories(),
    )

    vulnerabilities = state.ollama_chats.hacker_llm.invoke(prompt).content
    return {
        "agents": {
            "security_probe": {
                "current_output": vulnerabilities,
                "memory_outputs": state.agents.code_analysis.memory_outputs + [AgentMemory(
                    interation=state.iteration,
                    memory=vulnerabilities,
                )],
            }
        }
    }