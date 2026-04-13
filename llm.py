from langchain_ollama import ChatOllama
from FE_state import init_state
from utils.workspace import apply_patch, read_file


config = init_state()

# Modelo para o Developer (Focado em Código)
dev_llm = config.agents["dev_llm"]
refractor_llm = config.agents["refactor_llm"]
hacker_llm = config.agents["hacker_llm"]
judge_llm= config.agents["judge_llm"]


def activate_llms() -> None:
    """
    Bind config to OllamaChat and binds tools
    """
    
    dev_llm.generate_ollama_chat()
    refractor_llm.generate_ollama_chat().bind_tools(tools=[read_file, apply_patch])
    hacker_llm.generate_ollama_chat()
    judge_llm.generate_ollama_chat()
        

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