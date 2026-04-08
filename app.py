import streamlit as st

from FE_state import init_state
from models.models import LLMConfig, GlobalSettings

st.title("🛠️ Configurações Gerais")


init_state()

conf = init_state()

with st.form("settings_form"):
    # --- SANDBOX ---
    st.header("Sandbox")
    c1, c2 = st.columns(2)
    conf.sandbox.engine = c1.selectbox("Runtime", ["podman", "docker"],
                                       index=0 if conf.sandbox.engine == "podman" else 1)
    conf.sandbox.robustness_threshold = c2.slider("Robustness (%)", 0, 100, conf.sandbox.robustness_threshold)

    # --- AGENTES ---
    st.header("LLM Agents")
    for name, agent_cfg in conf.agents.items():
        with st.expander(f"Agente: {name.upper()}"):
            col1, col2 = st.columns(2)
            agent_cfg.model = col1.text_input("Model", value=agent_cfg.model, key=f"{name}_m")
            agent_cfg.temperature = col1.slider("Temp", 0.0, 1.0, value=agent_cfg.temperature, key=f"{name}_t")
            agent_cfg.num_ctx = col1.number_input("Context", value=agent_cfg.num_ctx, key=f"{name}_c")
            agent_cfg.top_k = col2.number_input("Top K", value=agent_cfg.top_k, key=f"{name}_tk")
            agent_cfg.top_p = col2.slider("Top P", 0.0, 1.0, value=agent_cfg.top_p, key=f"{name}_tp")

    if st.form_submit_button("Salvar Tudo"):
        st.success("Configurações persistidas no estado da sessão!")