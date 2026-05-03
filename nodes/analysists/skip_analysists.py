from models.models import AgentMemory
from state import QAState
from utils.workspace import snapshot_workspace

SKIPPED_PAYLOAD = {
    "mode": "lean",
    "reason": "analysis skipped (no significant changes)"
}

def skip_analysts(state: QAState) -> dict:
    agents_update = {}

    for agent_key in ["code_analysis", "edge_cases", "security_probe", "chaos"]:
        agent = getattr(state.agents, agent_key)

        agents_update[agent_key] = {
            "current_output": SKIPPED_PAYLOAD,
            "memory_outputs": agent.memory_outputs + [
                AgentMemory(
                    iteration=state.iteration,
                    memory=SKIPPED_PAYLOAD,
                )
            ],
        }

    return {
        "agents": agents_update,
        "iteration_start_snapshot": snapshot_workspace(state.workspace)
    }