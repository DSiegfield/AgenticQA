import os

import streamlit as st
import subprocess
from FE_state import init_state
from models.global_settings import LLMConfig, GlobalSettings


st.set_page_config(page_title="LLM Control Center", layout="wide")
st.title("🧠 LLM Control Center")

# -----------------------------
# 📦 GET MODELOS OLLAMA
# -----------------------------
#@st.cache_data
def get_models():
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True, text=True, check=True
        )
        lines = result.stdout.split("\n")[1:]
        return [l.split()[0] for l in lines if l]
    except:
        return ["⚠️ Erro ao buscar modelos"]

models = get_models()

# -----------------------------
# 🧠 CONFIG GLOBAL
# -----------------------------
state: GlobalSettings = init_state()

# -----------------------------
# ➕ ADICIONAR AGENTE
# -----------------------------
# with st.expander("➕ Add New Agent"):
#     new_name = st.text_input("Agent name")
#     if st.button("Add Agent"):
#         if not new_name:
#             st.warning("Nome inválido")
#         elif new_name in state.agents:
#             st.warning("Já existe")
#         else:
#             state.agents[new_name] = LLMConfig(model=models[0])
#             st.rerun()

# -----------------------------
# 🤖 CONFIG DOS AGENTES
# -----------------------------
DEEPSEEK_MODELS = ["deepseek-chat", "deepseek-reasoner","deepseek-v4-flash", "deepseek-v4-pro"]
OPENAPI_MODELS = ["gpt-5.5", "gpt-5.4", "gpt-5.4-mini"]

for agent_name, agent in state.llm_configs.items():
    with st.expander(f"{agent.icon} {agent_name}", expanded=True):

        # --- Tipo de LLM ---
        agent.type = st.radio(
            "Provider", ["ollama", "deepseek", "openai"],
            index=0 if agent.type == "ollama" else 1,
            horizontal=True,
            key=f"{agent_name}_type"
        )

        col1, col2, col3 = st.columns(3)

        with col1:
            if agent.type == "ollama":
                agent.model = st.selectbox(
                    "Model", models,
                    index=models.index(agent.model) if agent.model in models else 0,
                    key=f"{agent_name}_model"
                )
            if agent.type == "deepseek":
                agent.model = st.selectbox(
                    "Model", DEEPSEEK_MODELS,
                    index=DEEPSEEK_MODELS.index(agent.model) if agent.model in DEEPSEEK_MODELS else 0,
                    key=f"{agent_name}_model"
                )

            if agent.type == "openai":
                agent.model = st.selectbox(
                    "Model", OPENAPI_MODELS,
                    index=OPENAPI_MODELS.index(agent.model) if agent.model in OPENAPI_MODELS else 0,
                    key=f"{agent_name}_model"
                )

        with col2:
            agent.temperature = st.slider(
                "Temperature", 0.0, 2.0, float(agent.temperature), 0.05,
                key=f"{agent_name}_temp"
            )

        with col3:
            if agent.type == "ollama":
                agent.num_ctx = st.number_input(
                    "Context (num_ctx)", min_value=512, max_value=32768,
                    value=int(agent.num_ctx), step=512,
                    key=f"{agent_name}_ctx"
                )
            else:
                agent.max_tokens = st.number_input(
                    "Max Tokens", min_value=512, max_value=384000,
                    value=int(agent.max_tokens), step=512,
                    key=f"{agent_name}_max_tokens"
                )

        # top_k só faz sentido no Ollama
        col4, col5 = st.columns(2)

        with col4:
            if agent.type == "ollama":
                agent.top_k = st.number_input(
                    "top_k", min_value=1, max_value=200,
                    value=int(agent.top_k), step=1,
                    key=f"{agent_name}_topk"
                )
            else:
                st.info("top_k não suportado pelo DeepSeek")

        with col5:
            agent.top_p = st.slider(
                "top_p", 0.0, 1.0, float(agent.top_p), 0.01,
                key=f"{agent_name}_topp"
            )

        # API Key do DeepSeek (só mostra se necessário)
        if agent.type == "deepseek":
            api_key = st.text_input(
                "🔑 DeepSeek API Key",
                value=os.getenv("DEEPSEEK_API_KEY", ""),
                type="password",
                key=f"{agent_name}_apikey"
            )
            if api_key:
                os.environ["DEEPSEEK_API_KEY"] = api_key

        if agent.type == "openai":
            api_key = st.text_input(
                "🔑 OpenAI API Key",
                value=os.getenv("OPENAI_API_KEY", ""),
                type="password",
                key=f"{agent_name}_apikey"
            )
            if api_key:
                os.environ["OPENAI_API_KEY"] = api_key