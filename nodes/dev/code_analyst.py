
from models.models import AgentMemory
from state import QAState

ANALYST_PROMPT = """
You are a senior code auditor.

You are part of an adversarial testing system that runs in multiple iterations.

Your job is to ANALYZE the code and identify weaknesses BEFORE attacks happen.

Context:
- This code will be attacked by adversarial agents.
- Your analysis will guide those attacks.
- The system improves over multiple iterations.

Project Structure:
{tree}

Code Preview:
{code}

Previous iteration issues (if any):
{memories}

Your tasks:
1. Identify potential bugs
2. Identify security vulnerabilities
3. Identify weak assumptions
4. Identify missing edge case handling

Output format:
- Bullet list
- Each point must include:
  [TYPE] (bug/security/edge-case)
  [DESCRIPTION]
  [WHY IT MATTERS]

Be precise. Avoid generic statements.
"""

def code_analyst(state: QAState):
    prompt = ANALYST_PROMPT.format(
        tree=state.project_tree,
        code=state.code,
        memories=state.agents.code_analysis.retrieve_memories()
    )

    analysis = state.ollama_chats.dev_llm.invoke(prompt).content

    return {
        "agents":{
            "code_analysis": {
                "current_output": analysis,
                "memory_outputs": state.agents.code_analysis.memory_outputs + [AgentMemory(
                    interation=state.iteration,
                    memory=analysis,
                )],
            }
        }
    }