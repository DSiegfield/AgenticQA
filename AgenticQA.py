import json
import streamlit as st
from pathlib import Path
from FE_state import init_state
from graph import start_graph
from models.global_settings import GlobalSettings

st.set_page_config(page_title="LLM Control Center", layout="wide")

SAVE_PATH = Path(".streamlit/config_state.json")

state: GlobalSettings = init_state()

# -----------------------------
# 🧠 INTRO
# -----------------------------
st.title("🧠 LLM Control Center")
st.markdown("""
Bem-vindo ao **LLM Control Center** — configura e gere os teus agentes de linguagem num só lugar.

Usa o menu lateral para navegar entre:
- **Agents** — adicionar, configurar e remover agentes
- **Settings** — parâmetros globais e thresholds
""")

st.divider()

# -----------------------------
# 💾 SAVE / LOAD STATE
# -----------------------------
st.subheader("💾 Save / Load Configuration")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("#### 💾 Save")
    st.caption("Guarda a configuração atual num ficheiro JSON.")
    if st.button("Save Current State", use_container_width=True):
        SAVE_PATH.write_text(state.model_dump_json(indent=2))
        st.success(f"Estado guardado em `{SAVE_PATH}`")

with col2:
    st.markdown("#### 📂 Load")
    st.caption("Carrega uma configuração guardada anteriormente.")

    # Load do ficheiro padrão
    if SAVE_PATH.exists():
        if st.button("Load Last Saved State", use_container_width=True):
            loaded = GlobalSettings.model_validate_json(SAVE_PATH.read_text())
            st.session_state.app_config = loaded  # ← corrigido
            st.success("Estado carregado com sucesso!")
            st.rerun()

    else:
        st.button("Load Last Saved State", disabled=True, use_container_width=True)
        st.caption("⚠️ Nenhum ficheiro guardado encontrado.")

    # Upload manual de ficheiro
    st.markdown("Ou faz upload de um ficheiro:")
    uploaded = st.file_uploader("Upload JSON config", type=["json"], label_visibility="collapsed")
    if uploaded:
        try:
            loaded = GlobalSettings.model_validate_json(uploaded.read().decode("utf-8"))
            st.session_state.app_config = loaded  # ← corrigido
            st.success("Ficheiro carregado com sucesso!")
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao carregar ficheiro: {e}")

with col3:
    st.markdown("#### 🔄 Reset")
    st.caption("Volta à configuração padrão de fábrica.")
    if st.button("Reset to Default", use_container_width=True):
        del st.session_state.app_config  # força o init_state a recriar
        st.success("Estado resetado para o default!")
        st.rerun()

# -----------------------------
# 👁️ PREVIEW DO STATE ATUAL
# -----------------------------
st.divider()
with st.expander("🔍 Preview do estado atual"):
    st.json(state.model_dump())

    
# -----------------------------
# 🚀 EXECUÇÃO DO AGENTE (LangGraph)
# -----------------------------
st.divider()
st.subheader("🤖 Agent Execution")

if st.button("🚀 Run LangGraph Agent", use_container_width=True, type="primary"):
    with st.spinner("O Agente está a processar..."):
        try:
            
            start_graph(state)
            # 1. Se o teu grafo for síncrono (.invoke):
            # resultado = app.invoke({"input": "teu input aqui"})
            
            # 2. Se o teu grafo for assíncrono (.ainvoke):
            # resultado = asyncio.run(app.ainvoke({"input": "..."}))
            
            st.success("Execução concluída!")
            st.subheader("Resultados:")
            st.write("Aqui apareceria o output do teu LangGraph.")
            # st.json(resultado) 
            
        except Exception as e:
            st.error(f"Erro na execução do Grafo: {e}")