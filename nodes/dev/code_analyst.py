
from models.models import AgentMemory
from state import QAState

ANALYST_PROMPT = """
You are a senior software engineer specialized in code correctness and logic validation.

You are part of a multi-agent system where:
- Security issues are handled by a dedicated security agent
- Edge cases are handled by an edge-case agent
- Chaos/adversarial behavior is handled separately

Your role is STRICTLY limited to:
→ Logical correctness
→ Implementation bugs
→ Data flow issues
→ Incorrect assumptions in code

Project Structure:
{tree}

Code:
{code}

Previous iteration findings:
{memories}

Your tasks:
1. Identify LOGIC BUGS (incorrect calculations, wrong conditions, bad flows)
2. Identify STATE inconsistencies (mutations, shared state issues, race-prone patterns)
3. Identify DATA FLOW issues (wrong inputs/outputs, invalid transformations)
4. Identify BROKEN invariants (things that should always hold but might not)

STRICTLY DO NOT:
- Report security vulnerabilities
- Report missing edge cases (unless they break logic directly)
- Speculate about attacks or misuse
- Overlap with other agents

Output format:
- Bullet list
- Each point must include:

[TYPE] (logic/state/data-flow/invariant)
[LOCATION] (file + function or area)
[ISSUE]
[WHY IT BREAKS CORRECTNESS]

Be precise, technical, and grounded in the actual code.
No generic advice.
If an issue belongs to another agent, IGNORE IT.
"""

def code_analyst(state: QAState):
    prompt = ANALYST_PROMPT.format(
        tree=state.project_tree,
        code=state.format_context,
        memories=state.agents.code_analysis.retrieve_memories()
    )

    analysis = state.llm_chats.dev_llm.invoke(prompt).content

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