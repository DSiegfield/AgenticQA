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
for agent_name, agent in state.agents.items():
    with st.expander(f"{agent.icon} {agent_name}", expanded=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            agent.model = st.selectbox(
                "Model", models,
                index=models.index(agent.model) if agent.model in models else 0,
                key=f"{agent_name}_model"
            )
        with col2:
            agent.temperature = st.slider(
                "Temperature", 0.0, 2.0, float(agent.temperature), 0.05,
                key=f"{agent_name}_temp"
            )
        with col3:
            agent.num_ctx = st.number_input(
                "Context (num_ctx)", min_value=512, max_value=32768,
                value=int(agent.num_ctx), step=512,
                key=f"{agent_name}_ctx"
            )
        col4, col5 = st.columns(2)
        with col4:
            agent.top_k = st.number_input(
                "top_k", min_value=1, max_value=200,
                value=int(agent.top_k), step=1,
                key=f"{agent_name}_topk"
            )
        with col5:
            agent.top_p = st.slider(
                "top_p", 0.0, 1.0, float(agent.top_p), 0.01,
                key=f"{agent_name}_topp"
            )
        # if st.button(f"❌ Remove {agent_name}", key=f"rm_{agent_name}"):
        #     del state.agents[agent_name]
        #     st.rerun()