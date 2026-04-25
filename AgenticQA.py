import streamlit as st
from pathlib import Path

from dotenv import load_dotenv

from FE_state import init_state
from graph import start_graph
from models.global_settings import GlobalSettings
from models.responses import ChroniclerReport

load_dotenv()
st.set_page_config(page_title="LLM Control Center", layout="wide")

SAVE_PATH = Path(".streamlit/config_state.json")
state: GlobalSettings = init_state()

# ─────────────────────────────────────────────
# Intro
# ─────────────────────────────────────────────

st.title("🧠 LLM Control Center")
st.markdown("""
Bem-vindo ao **LLM Control Center** — configura e gere os teus agentes de linguagem num só lugar.
Usa o menu lateral para navegar entre:
- **Agents** — adicionar, configurar e remover agentes
- **Settings** — parâmetros globais e thresholds
""")
st.divider()

# ─────────────────────────────────────────────
# Save / Load
# ─────────────────────────────────────────────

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
    if SAVE_PATH.exists():
        if st.button("Load Last Saved State", use_container_width=True):
            loaded = GlobalSettings.model_validate_json(SAVE_PATH.read_text())
            st.session_state.app_config = loaded
            st.success("Estado carregado com sucesso!")
            st.rerun()
    else:
        st.button("Load Last Saved State", disabled=True, use_container_width=True)
        st.caption("⚠️ Nenhum ficheiro guardado encontrado.")

    st.markdown("Ou faz upload de um ficheiro:")
    uploaded = st.file_uploader("Upload JSON config", type=["json"], label_visibility="collapsed")
    if uploaded:
        try:
            loaded = GlobalSettings.model_validate_json(uploaded.read().decode("utf-8"))
            st.session_state.app_config = loaded
            st.success("Ficheiro carregado com sucesso!")
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao carregar ficheiro: {e}")

with col3:
    st.markdown("#### 🔄 Reset")
    st.caption("Volta à configuração padrão de fábrica.")
    if st.button("Reset to Default", use_container_width=True):
        del st.session_state.app_config
        st.success("Estado resetado para o default!")
        st.rerun()

# ─────────────────────────────────────────────
# Preview
# ─────────────────────────────────────────────

st.divider()
with st.expander("🔍 Preview do estado atual"):
    st.json(state.model_dump())

# ─────────────────────────────────────────────
# Agent Execution
# ─────────────────────────────────────────────

st.divider()
st.subheader("💻 Agent Execution")

if st.button("🤖 Run LangGraph Agent", use_container_width=True, type="primary"):
    with st.spinner("O Agente está a processar..."):
        try:
            report, history = start_graph()
            st.session_state.last_report = report
            st.session_state.last_history = history
        except Exception as e:
            st.error(f"Erro na execução do Grafo: {e}")
            st.session_state.last_report = None

# ─────────────────────────────────────────────
# Report display (persists across reruns)
# ─────────────────────────────────────────────

report: ChroniclerReport | None = st.session_state.get("last_report")

if report:
    st.divider()
    st.subheader("📋 QA Audit Report")

    # ── Status banner ────────────────────────────────────────────────────
    status_color = {
        "PASSED":         "success",
        "FAILED":         "error",
        "MAX_ITERATIONS": "warning",
    }.get(report.final_status, "info")

    getattr(st, status_color)(f"**{report.final_status}** — {report.total_iterations} iteration(s)")

    # ── Top metrics ──────────────────────────────────────────────────────
    m1, m2, m3 = st.columns(3)
    m1.metric("Iterations",     report.total_iterations)
    m2.metric("Vulnerabilities", len(report.vulnerabilities))
    m3.metric("Recommendations", len(report.recommendations))

    st.divider()

    # ── Two-column detail ────────────────────────────────────────────────
    left, right = st.columns(2)

    with left:
        st.markdown("#### 🔴 Key Risk Areas")
        for risk in report.key_risk_areas:
            st.markdown(f"- {risk}")

        st.markdown("#### 🔁 Failure Patterns")
        for pattern in report.failure_patterns:
            st.markdown(f"- {pattern}")

    with right:
        st.markdown("#### ✅ Recommendations")
        for rec in report.recommendations:
            st.markdown(f"- {rec}")

        st.markdown("#### 🛡️ Vulnerabilities")
        for vuln in report.vulnerabilities:
            with st.expander(vuln.title if hasattr(vuln, "title") else str(vuln)):
                st.write(vuln)

    # ── Iteration timeline ───────────────────────────────────────────────
    st.divider()
    st.markdown("#### 🕐 Iteration Timeline")

    for it in report.iteration_timeline:
        with st.expander(f"Iteration {it.iteration if hasattr(it, 'iteration') else ''}"):
            st.write(it)

    # ── Raw JSON ─────────────────────────────────────────────────────────
    with st.expander("🗂️ Raw JSON"):
        st.json(report.model_dump())