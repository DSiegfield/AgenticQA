
from models.models import AgentMemory
from state import QAState

SECURITY_PROMPT = """
You are a red team security expert.

Your goal is to BREAK the system using adversarial inputs.

This is an iterative system:
- Avoid repeating previous attacks
- Escalate sophistication over iterations

Code:
{code}

Previous attacks:
{memories}

Your task:
Attempt to exploit vulnerabilities using:

- Injection attacks (command/code-like patterns)
- Malicious inputs
- Type confusion
- Logic exploitation

For each attack:
1. Describe the attack
2. Provide the malicious input
3. Explain why it might break the code

Output:
Structured list of attack scenarios.
"""

def security_probe(state: QAState):
    prompt = SECURITY_PROMPT.format(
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