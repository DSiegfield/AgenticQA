from langchain_ollama import ChatOllama
from utils.workspace import apply_patch, read_file


# Modelo para o Developer (Focado em Código)
dev_llm = ChatOllama(
    model="qwen2.5-coder:7b",
    temperature=0.1,
    num_ctx=8192
)

refractor_llm = ChatOllama(
    model="qwen2.5-coder:7b",
    temperature=0.1,
    num_ctx=8192
).bind_tools(tools=[read_file, apply_patch])


# Modelo para o Hacker (Focado em Raciocínio)
hacker_llm = ChatOllama(
    model="deepseek-r1:7b",
    temperature=0.7, # Mais alto para ser criativo nos ataques
)


# Modelo para o Arbitrator (Rápido e Decisivo)
judge_llm = ChatOllama(
    model="phi3.5:latest",
    format="json"    # Força o output em JSON para o Grafo ler fácil
)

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