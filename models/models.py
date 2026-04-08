from pathlib import Path
from typing import Optional, Literal
from pydantic import BaseModel, Field
from typing import Dict

class LLMConfig(BaseModel):
    model: str
    temperature: float = 0.1
    top_k: int = 40
    top_p: float = 0.9
    num_ctx: int = 8192

class SandboxConfig(BaseModel):
    engine: Literal["Podman", "Docker"] = "Podman"
    image: str = ""
    timeout: int = 60
    source_code_path: Path = Path("/home/projeto")

class GlobalSettings(BaseModel):
    sandbox: SandboxConfig = SandboxConfig()
    agents: Dict[str, LLMConfig] = {}
    max_iterations: int = 5
    robustness_threshold: int = 85

class SandboxResult(BaseModel):
    stdout: str
    stderr: str
    return_code: int
    tests_passed: int
    tests_failed: int
    tests_error: int
    duration_seconds: float
    failures_summary: Optional[str] = None


class IterationRecord(BaseModel):
    iteration: int
    sandbox_result: SandboxResult
    robustness_score: int


class AgentMemory(BaseModel):
    interation: int
    memory: str

    def retrieve_memory(self):
        return f"Memory #{self.interation} : {self.memory}"


class Agent(BaseModel):
    current_output: Optional[str] = None
    memory_outputs: list[AgentMemory] = Field(default_factory=list)

    def retrieve_memories(self) -> str:
        if not len(self.memory_outputs): return "No memory outputs"
        memories = ""
        for memory in self.memory_outputs:
            memories += f" | {memory.retrieve_memory()}"
        return memories

    def retrieve_memory_from_iteration(self, iteration: int) -> str:

        memory_item = next(
            (m for m in self.memory_outputs if m.interation == iteration),
            None
        )

        if memory_item: return memory_item.retrieve_memory()
        return f"No memory found for iteration {iteration}"



class Agents(BaseModel):
    code_analysis: Agent = Field(default_factory=Agent)
    edge_cases: Agent = Field(default_factory=Agent)
    security_probe: Agent = Field(default_factory=Agent)
    chaos: Agent = Field(default_factory=Agent)