from typing import Self

from altair.utils import Optional
from langchain_ollama import ChatOllama
from FE_state import init_state
from utils.workspace import apply_patch, read_file
from pydantic import BaseModel, model_validator, ConfigDict


class OllamaChats(BaseModel):
    # Permite tipos que o Pydantic não conhece nativamente
    model_config = ConfigDict(arbitrary_types_allowed=True)
    dev_llm: Optional[ChatOllama] = None
    refactor_llm: Optional[ChatOllama] = None
    hacker_llm: Optional[ChatOllama] = None
    judge_llm: Optional[ChatOllama] = None

    @model_validator(mode='after')
    def activate_llms(self) -> Self:
        """
        Bind config to OllamaChat and binds tools
        """
        config = init_state()

        self.dev_llm = config.agents["dev_llm"].generate_ollama_chat()
        self.refactor_llm = config.agents["refactor_llm"].generate_ollama_chat()
        self.refactor_llm.bind_tools(tools=[read_file, apply_patch])
        self.hacker_llm = config.agents["hacker_llm"].generate_ollama_chat()
        self.judge_llm = config.agents["judge_llm"].generate_ollama_chat()

        return self


def build_llm(cfg):
    return ChatOllama(
        model=cfg.model,
        temperature=cfg.temperature,
        num_ctx=cfg.num_ctx,
        top_k=cfg.top_k,
        top_p=cfg.top_p
    )


# llms = {
#     name: build_llm(cfg)
#     for name, cfg in conf.agents.items()
# }