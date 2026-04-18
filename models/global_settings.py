from pathlib import Path
from typing import Optional, Literal, Dict
from pydantic import BaseModel, Field
import os
from langchain_ollama import ChatOllama


DEFAULT_LLM = os.getenv("DEFAULT_LLM", "gemma4:e4b")

class OllamaRuntimeConfig(BaseModel):
    use_distrobox: bool = False
    distrobox_name: Optional[str] = None


class LLMConfig(BaseModel):
    model: str
    icon :Optional[str]= "🖥️"

    temperature: float = Field(0.1, ge=0.0, le=2.0)
    top_k: int = Field(40, ge=1, le=200)
    top_p: float = Field(0.9, ge=0.0, le=1.0)
    num_ctx: int = Field(8192, ge=512, le=32768)
    
    def generate_ollama_chat(self) -> ChatOllama:
        return ChatOllama(
            model=self.model,
            top_k=self.top_k,
            top_p=self.top_p,
            num_ctx=self.num_ctx
        )
    


class SandboxConfig(BaseModel):
    engine: Literal["Podman", "Docker"] = os.getenv("ENGINE", "Podman")
    image: str = os.getenv("SANDBOX_IMAGE", "arena-pytest")
    timeout: int = Field(int(os.getenv("SANDBOX_TIMEOUT", 60)), ge=1, le=3600)
    source_code_path: Path = Path(os.getenv("SOURCE_CODE_PATH", "/home/projeto"))
    workspace_path : Path = Path(os.getenv("WORK_SPACE_PATH", "/home/qa-workspace"))


class GlobalSettings(BaseModel):

    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)

    agents: Dict[str, LLMConfig] = Field(
        default_factory=lambda: {
            "dev_llm": LLMConfig(model=DEFAULT_LLM),
            "refactor_llm": LLMConfig(model=DEFAULT_LLM, icon="🛠️"),
            "hacker_llm": LLMConfig(
                model=DEFAULT_LLM,
                icon="🧑‍💻",
                temperature=0.7,
                top_p=0.95
            ),
            "judge_llm": LLMConfig(
                model=DEFAULT_LLM,
                icon="🧑‍⚖️",
                temperature=0.2,
                num_ctx=4096
            ),
        }
    )

    max_iterations: int = Field(int(os.getenv("MAX_ITERATIONS", 5)), ge=1, le=50)
    robustness_threshold: int = Field(int(os.getenv("ROBUSTNESS_THRESHOLD", 5)), ge=0, le=100)

    ollama_runtime: OllamaRuntimeConfig = Field(default_factory=OllamaRuntimeConfig)
