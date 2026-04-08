import streamlit as st
import json

from models.models import GlobalSettings, SandboxConfig, LLMConfig

st.title("⚙️ System Control Panel")

# --- INICIALIZAÇÃO DOS DEFAULTS NO SESSION STATE ---
if "app_config" not in st.session_state:
    # Criamos o objeto inicial com seus defaults
    st.session_state.app_config = GlobalSettings(
        sandbox=SandboxConfig(),
        agents={
            "developer": LLMConfig(model="qwen2.5-coder:7b", temperature=0.1),
            "refactor": LLMConfig(model="qwen2.5-coder:7b", temperature=0.1),
            "hacker": LLMConfig(model="deepseek-r1:7b", temperature=0.7),
            "judge": LLMConfig(model="phi3.5:latest", temperature=0.0, num_ctx=2048),
        }
    )

tab_exec, tab_config = st.tabs(["🚀 Execution", "🛠️ Settings"])

with tab_config:
    with st.form("global_settings_form"):
        st.subheader("Sandbox Environment")
        c1, c2 = st.columns(2)
        runtime = c1.selectbox("Runtime", ["podman", "docker"],
                               index=0 if st.session_state.app_config.sandbox.engine == "podman" else 1)
        timeout = c2.number_input("Timeout", value=st.session_state.app_config.sandbox.timeout)

        st.divider()
        st.subheader("LLM Agents Configuration")

        # Loop para criar os campos de cada agente dinamicamente
        new_agents_data = {}
        for name, cfg in st.session_state.app_config.agents.items():
            with st.expander(f"Agent: {name.upper()}", expanded=False):
                col1, col2 = st.columns(2)
                model = col1.text_input(f"Model", value=cfg.model, key=f"{name}_m")
                temperature = col1.slider(f"Temperature", 0.0, 1.0, value=cfg.temperature, key=f"{name}_t")
                ctx = col1.number_input(f"Context", value=cfg.num_ctx, step=1024, key=f"{name}_c")

                top_k = col2.number_input(f"Top K", value=cfg.top_k, key=f"{name}_tk")
                top_p = col2.slider(f"Top P", 0.0, 1.0, value=cfg.top_p, key=f"{name}_tp")

                # Guardamos os dados temporariamente
                new_agents_data[name] = LLMConfig(
                    model=model, temperature=temperature, num_ctx=ctx, top_k=top_k, top_p=top_p
                )

        if st.form_submit_button("Save All Settings"):
            # Atualizamos o objeto Pydantic no Session State
            st.session_state.app_config.sandbox.engine = runtime
            st.session_state.app_config.sandbox.timeout = timeout
            st.session_state.app_config.agents = new_agents_data
            st.success("Configurações salvas localmente!")

with tab_exec:
    st.subheader("Run Task")
    with st.form("run_form"):
        path = st.text_input("Target Path", value=st.session_state.app_config.target_path)
        img = st.selectbox("Container Image", ["image_a:latest", "image_b:latest"])  # Mock

        if st.form_submit_button("🚀 Dispatch to Backend"):
            # Atualiza o path no objeto final
            st.session_state.app_config.target_path = path

            # --- ENVIO PARA O BACKEND ---
            # Aqui você transforma o objeto Pydantic em Dict ou JSON
            payload = st.session_state.app_config.model_dump()

            st.info("Enviando o seguinte objeto para o Backend:")
            st.json(payload)

            # Ex: requests.post("http://api:8000/run", json=payload)