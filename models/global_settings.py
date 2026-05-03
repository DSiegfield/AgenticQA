from pathlib import Path
from typing import Optional, Literal, Dict

from dotenv import load_dotenv
from pydantic import BaseModel, Field
import os
from langchain_ollama import ChatOllama
from langchain_deepseek import ChatDeepSeek

from utils.types import EngineType

load_dotenv()

DEFAULT_LLM = os.getenv("DEFAULT_LLM", None)
DEFAULT_PROVIDER = os.getenv("DEFAULT_PROVIDER", None)

class OllamaRuntimeConfig(BaseModel):
    use_distrobox: bool = False
    distrobox_name: Optional[str] = None


class LLMConfig(BaseModel):
    model: str = DEFAULT_LLM
    type: Literal["ollama", "deepseek"] = DEFAULT_PROVIDER
    icon: Optional[str] = "🖥️"
    temperature: Optional[float] = Field(0.1, ge=0.0, le=2.0)
    top_k: Optional[int] = Field(40, ge=1, le=200)  # ollama only
    top_p: Optional[float] = Field(1, ge=0.0, le=1.0)
    num_ctx: Optional[int] = Field(8192, ge=512, le=32768)  # ollama only
    max_tokens: Optional[int] = Field(8192, ge=512, le=384000)  # deepseek only
    # api_key: Optional[SecretStr] = Field(default=None)
    #
    # @model_validator(mode="after")
    # def check_api_key(self) -> Self:
    #     if self.type == "deepseek":
    #         key = self.api_key or SecretStr(os.getenv("DEEPSEEK_API_KEY", ""))
    #         if not key.get_secret_value():
    #             raise ValueError("api_key é obrigatório para type='deepseek'")
    #         self.api_key = key
    #     return self

    def generate_chat(self):

        match self.type:

            case "ollama": return self._generate_ollama_chat()
            case "deepseek": return self._generate_deepseek_chat()
            case _: raise KeyError(f"{self.type} does not exist")

    
    def _generate_ollama_chat(self) -> ChatOllama:
        return ChatOllama(
            model=self.model,
            temperature=self.temperature,
            top_k=self.top_k,
            top_p=self.top_p,
            num_ctx=self.num_ctx
        )

    def _generate_deepseek_chat(self) -> ChatDeepSeek:
        extra_body = {}
        if "deepseek-v4" in self.model:
            extra_body["thinking"] = {"type": "disabled"}

        return ChatDeepSeek(
            model=self.model,
            top_p=self.top_p,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            api_base="https://api.deepseek.com",
            disabled_params={"tool_choice": None} if "deepseek-v4" in self.model else None,
            model_kwargs={"extra_body": extra_body} if extra_body else {},
        )



class SandboxConfig(BaseModel):
    engine: EngineType = os.getenv("ENGINE", "Podman")
    image: str = os.getenv("SANDBOX_IMAGE", "arena-pytest")
    timeout: int = Field(int(os.getenv("SANDBOX_TIMEOUT", 60)), ge=1, le=3600)
    source_code_path: Path = Path(os.getenv("SOURCE_CODE_PATH", "/home/projeto"))
    workspace_path : Path = Path(os.getenv("WORK_SPACE_PATH", "/home/qa-workspace"))


class GlobalSettings(BaseModel):

    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)

    llm_configs: Dict[str, LLMConfig] = Field(
        default_factory=lambda: {
            "dev_llm": LLMConfig(temperature=0.2),
            "refactor_llm": LLMConfig(icon="🛠️", max_tokens=380000, temperature=0.1),
            "hacker_llm": LLMConfig(icon="🧑‍💻", temperature=0.8),
            "judge_llm": LLMConfig(icon="🧑‍⚖️", temperature=0.0),
            "test_writer_llm": LLMConfig(icon="🧪", max_tokens=380000, temperature=0.3)
        }
    )

    max_iterations: int = Field(int(os.getenv("MAX_ITERATIONS", 5)), ge=1, le=50)
    robustness_threshold: int = Field(int(os.getenv("ROBUSTNESS_THRESHOLD", 95)), ge=0, le=100)

    ollama_runtime: OllamaRuntimeConfig = Field(default_factory=OllamaRuntimeConfig)
