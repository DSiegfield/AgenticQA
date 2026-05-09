import streamlit as st
from pathlib import Path

from dotenv import load_dotenv

from FE_state import init_state
from graph import start_graph
from models.global_settings import GlobalSettings
from utils.node_labels import NODE_LABELS

load_dotenv()
st.set_page_config(page_title="LLM Control Center", layout="wide")

SAVE_PATH = Path(".streamlit/config_state.json")
state: GlobalSettings = init_state()

# ─────────────────────────────────────────────
# Running state
# ─────────────────────────────────────────────

if "is_running" not in st.session_state:
    st.session_state.is_running = False

is_running = st.session_state.is_running

# ─────────────────────────────────────────────
# 🔒 Lock sidebar navigation while running
# ─────────────────────────────────────────────

if is_running:
    st.markdown("""
        <style>
            /* esconde os links de navegação do sidebar */
            [data-testid="stSidebarNav"] { pointer-events: none; opacity: 0.3; }
            /* bloqueia o botão de colapsar sidebar */
            [data-testid="collapsedControl"] { pointer-events: none; }
        </style>
    """, unsafe_allow_html=True)

    st.info("⏳ Agente em execução — navegação bloqueada até terminar.")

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
    if st.button("Save Current State", use_container_width=True, disabled=is_running):
        SAVE_PATH.parent.mkdir(parents=True, exist_ok=True)
        SAVE_PATH.write_text(state.model_dump_json(indent=2), encoding="utf-8")
        st.success(f"Estado guardado em `{SAVE_PATH}`")

with col2:
    st.markdown("#### 📂 Load")
    st.caption("Carrega uma configuração guardada anteriormente.")
    if SAVE_PATH.exists():
        if st.button("Load Last Saved State", use_container_width=True, disabled=is_running):
            loaded = GlobalSettings.model_validate_json(SAVE_PATH.read_text(encoding="utf-8"))
            st.session_state.app_config = loaded
            st.success("Estado carregado com sucesso!")
            st.rerun()
    else:
        st.button("Load Last Saved State", disabled=True, use_container_width=True)
        st.caption("⚠️ Nenhum ficheiro guardado encontrado.")

    st.markdown("Ou faz upload de um ficheiro:")
    uploaded = st.file_uploader(
        "Upload JSON config",
        type=["json"],
        label_visibility="collapsed",
        disabled=is_running,
    )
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
    if st.button("Reset to Default", use_container_width=True, disabled=is_running):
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

if st.button(
    "⏳ A executar..." if is_running else "Run LangGraph Agent",
    use_container_width=True,
    type="primary",
    disabled=is_running,
):
    st.session_state.is_running = True
    st.session_state._run_done = False
    st.rerun()

# ── Execução separada para garantir que o lock está ativo antes de correr ──
if st.session_state.is_running and not st.session_state.get("_run_done", False):
    import threading, queue

    if "q" not in st.session_state:
        st.session_state.q = queue.Queue()
    q = st.session_state.q

    def run():
        try:
            report, history = start_graph(
                config=state,
                on_node=lambda n, i: q.put(("node", (n, i))),
            )
            q.put(("done", (report, history)))
        except Exception as e:
            q.put(("error", str(e)))

    if "agent_thread" not in st.session_state:
        st.session_state.node_log = []
        t = threading.Thread(target=run, daemon=True)
        st.session_state.agent_thread = t
        t.start()

    with st.status("Agente a correr...", expanded=True) as run_status:
        log_placeholder = st.empty()

        while True:
            try:
                msg_type, payload = q.get()
            except queue.Empty:
                st.error("⏱️ Timeout.")
                break

            if msg_type == "node":
                node_name, iteration = payload
                label = NODE_LABELS.get(node_name, f"⚙️ {node_name}")
                call_num = len(st.session_state.node_log) + 1
                st.session_state.node_log.append(f"#{call_num}  🔁 iter {iteration}  —  {label}")

            with log_placeholder.container():
                rows = "\n".join(
                    f"<div style='padding:3px 0;border-bottom:1px solid #2e2e2e'>{entry}</div>"
                    for entry in st.session_state.node_log
                )
                st.markdown(
                    f"""
                    <div style="
                        height: 300px;
                        overflow-y: auto;
                        background: #1e1e1e;
                        border-radius: 6px;
                        padding: 10px;
                        font-family: monospace;
                        font-size: 0.85rem;
                        color: #d4d4d4;
                    " id="node-log">
                    {rows}
                    </div>
                    <script>
                        var el = document.getElementById('node-log');
                        if (el) el.scrollTop = el.scrollHeight;
                    </script>
                    """,
                    unsafe_allow_html=True
                )

            with log_placeholder.container():
                for entry in st.session_state.node_log:
                    st.write(entry)

            if msg_type == "done":
                report, history = payload
                st.session_state.last_report = report
                st.session_state.last_history = history
                run_status.update(label="✅ Concluído!", state="complete")
                del st.session_state["agent_thread"]
                del st.session_state["q"]
                st.session_state.is_running = False
                st.session_state._run_done = True
                if report:
                    st.switch_page("pages/5_Report.py")
                else:
                    st.rerun()
                break

            elif msg_type == "error":
                st.error(f"❌ Erro: {payload}")
                run_status.update(label="❌ Erro na execução", state="error")
                del st.session_state["agent_thread"]
                del st.session_state["q"]
                st.session_state.is_running = False
                st.session_state._run_done = True
                break
# ─────────────────────────────────────────────
# Report display (persists across reruns)
# ─────────────────────────────────────────────

# report: ChroniclerReport | None = st.session_state.get("last_report")

# if report:
#     st.divider()
#     st.subheader("📋 QA Audit Report")

#     # ── Status banner ────────────────────────────────────────────────────
#     status_color = {
#         "PASSED":         "success",
#         "FAILED":         "error",
#         "MAX_ITERATIONS": "warning",
#     }.get(report.final_status, "info")

#     getattr(st, status_color)(f"**{report.final_status}** — {report.total_iterations} iteration(s)")

#     # ── Top metrics ──────────────────────────────────────────────────────
#     m1, m2, m3 = st.columns(3)
#     m1.metric("Iterations",      report.total_iterations)
#     m2.metric("Vulnerabilities", len(report.vulnerabilities))
#     m3.metric("Recommendations", len(report.recommendations))

#     st.divider()

#     # ── Two-column detail ────────────────────────────────────────────────
#     left, right = st.columns(2)

#     with left:
#         st.markdown("#### 🔴 Key Risk Areas")
#         for risk in report.key_risk_areas:
#             st.markdown(f"- {risk}")

#         st.markdown("#### 🔁 Failure Patterns")
#         for pattern in report.failure_patterns:
#             st.markdown(f"- {pattern}")

#     with right:
#         st.markdown("#### ✅ Recommendations")
#         for rec in report.recommendations:
#             st.markdown(f"- {rec}")

#         st.markdown("#### 🛡️ Vulnerabilities")
#         for vuln in report.vulnerabilities:
#             with st.expander(vuln.title if hasattr(vuln, "title") else str(vuln)):
#                 st.write(vuln)

#     # ── Iteration timeline ───────────────────────────────────────────────
#     st.divider()
#     st.markdown("#### 🕐 Iteration Timeline")

#     for it in report.iteration_timeline:
#         with st.expander(f"Iteration {it.iteration if hasattr(it, 'iteration') else ''}"):
#             st.write(it)

#     # ── Raw JSON ─────────────────────────────────────────────────────────
#     with st.expander("🗂️ Raw JSON"):
#         st.json(report.model_dump())