from typing import Self

from altair.utils import Optional
from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama
from langchain_deepseek import ChatDeepSeek
from langchain_core.runnables import Runnable
from FE_state import init_state
from utils.workspace import apply_patch, read_file
from pydantic import BaseModel, model_validator, ConfigDict

load_dotenv()

class LLMChats(BaseModel):
    # Permite tipos que o Pydantic não conhece nativamente
    model_config = ConfigDict(arbitrary_types_allowed=True)
    dev_llm: Optional[ChatDeepSeek | ChatOllama] = None
    refactor_llm: Optional[ChatDeepSeek | ChatOllama] = None
    hacker_llm: Optional[ChatDeepSeek | ChatOllama] = None
    judge_llm: Optional[ChatDeepSeek | ChatOllama] = None
    test_writer_llm: Optional[ChatDeepSeek | ChatOllama] = None

    @model_validator(mode='after')
    def activate_llms(self) -> Self:
        """
        Bind config to OllamaChat and binds tools
        """
        config = init_state()

        self.dev_llm = config.llm_configs["dev_llm"].generate_chat()
        self.refactor_llm = config.llm_configs["refactor_llm"].generate_chat()
        self.hacker_llm = config.llm_configs["hacker_llm"].generate_chat()
        self.judge_llm = config.llm_configs["judge_llm"].generate_chat()
        self.test_writer_llm = config.llm_configs["test_writer_llm"].generate_chat()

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