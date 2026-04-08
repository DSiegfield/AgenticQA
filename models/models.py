
from pydantic import BaseModel, Field
from typing import Dict, Literal, Optional
from pathlib import Path


# -----------------------------
# 🧠 Ollama CONFIG
# -----------------------------
class OllamaRuntimeConfig(BaseModel):
    use_distrobox: bool = False
    distrobox_name: Optional[str] = None

# -----------------------------
# 🧠 LLM CONFIG
# -----------------------------
class LLMConfig(BaseModel):
    model: str

    temperature: float = Field(0.1, ge=0.0, le=2.0)
    top_k: int = Field(40, ge=1, le=200)
    top_p: float = Field(0.9, ge=0.0, le=1.0)
    num_ctx: int = Field(8192, ge=512, le=32768)


# -----------------------------
# 🐳 SANDBOX
# -----------------------------
class SandboxConfig(BaseModel):
    engine: Literal["Podman", "Docker"] = "Podman"
    image: str = ""
    timeout: int = Field(60, ge=1, le=3600)
    source_code_path: Path = Path("/home/projeto")



# -----------------------------
# 🌍 GLOBAL SETTINGS
# -----------------------------
class GlobalSettings(BaseModel):

    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)

    agents: Dict[str, LLMConfig] = Field(
        default_factory=lambda: {
            "dev_llm": LLMConfig(model="qwen2.5-coder:7b"),
            "refactor_llm": LLMConfig(model="qwen2.5-coder:7b"),
            "hacker_llm": LLMConfig(
                model="deepseek-r1:7b",
                temperature=0.7,
                top_p=0.95
            ),
            "judge_llm": LLMConfig(
                model="phi3.5:latest",
                temperature=0.2,
                num_ctx=4096
            ),
        }
    )

    max_iterations: int = Field(5, ge=1, le=50)
    robustness_threshold: int = Field(85, ge=0, le=100)

    ollama_runtime: OllamaRuntimeConfig = Field(default_factory=OllamaRuntimeConfig)


# Graph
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