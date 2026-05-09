import json
import threading
import queue

import streamlit as st
from pathlib import Path

from dotenv import load_dotenv

from FE_state import init_state
from graph import start_graph
from models.global_settings import GlobalSettings
from models.models import HistoryRecord, IterationMidHistory
from models.responses import ChroniclerReport
from utils.node_labels import NODE_LABELS

load_dotenv()
st.set_page_config(page_title="LLM Control Center", layout="wide")

SAVE_PATH = Path(".streamlit/config_state.json")
state: GlobalSettings = init_state()


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _parse_history_record(item: dict) -> HistoryRecord | IterationMidHistory:
    """
    Distinguish a full HistoryRecord (has refactor_plan + diff)
    from a partial IterationMidHistory (no refactor was applied).
    """
    if item.get("refactor_plan") is not None and "diff" in item:
        return HistoryRecord.model_validate(item)
    return IterationMidHistory.model_validate(item)


def _load_from_dict(data: dict) -> tuple[ChroniclerReport | None, list]:
    """
    Accept either:
      • raw QAState dict    → keys at root level
      • LangSmith run dict  → keys under data["outputs"]
    Returns (report | None, history_list).
    """
    state_data = data.get("outputs", data)   # LangSmith wraps in "outputs"

    report = None
    report_raw = state_data.get("report")
    if report_raw:
        report = ChroniclerReport.model_validate(report_raw)

    history_raw = state_data.get("history") or []
    history = [_parse_history_record(h) for h in history_raw if h]

    return report, history


# ─── Running state ────────────────────────────────────────────────────────────

if "is_running" not in st.session_state:
    st.session_state.is_running = False

is_running = st.session_state.is_running

# ─── Lock sidebar while running ───────────────────────────────────────────────

if is_running:
    st.markdown("""
        <style>
            [data-testid="stSidebarNav"] { pointer-events: none; opacity: 0.3; }
            [data-testid="collapsedControl"] { pointer-events: none; }
        </style>
    """, unsafe_allow_html=True)
    st.info("⏳ Agente em execução — navegação bloqueada até terminar.")

# ─── Intro ────────────────────────────────────────────────────────────────────

st.title("🧠 LLM Control Center")
st.markdown("""
Bem-vindo ao **LLM Control Center** — configura e gere os teus agentes de linguagem num só lugar.
Usa o menu lateral para navegar entre:
- **Agents** — adicionar, configurar e remover agentes
- **Settings** — parâmetros globais e thresholds
""")
st.divider()

# ─── Save / Load Configuration ────────────────────────────────────────────────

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
        key="config_uploader",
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

# ─── Preview ──────────────────────────────────────────────────────────────────

st.divider()
with st.expander("🔍 Preview do estado atual"):
    st.json(state.model_dump())

# ─── Import Results from JSON ─────────────────────────────────────────────────

st.divider()
st.subheader("📥 Import Results from JSON")
st.caption(
    "Aceita **QA State JSON** (export direto do agente) "
    "ou **LangSmith Run JSON** (download do studio). "
    "O formato é detectado automaticamente pelo campo `outputs`."
)

imp_col1, imp_col2 = st.columns([2, 3])

with imp_col1:
    uploaded_results = st.file_uploader(
        "Upload QA Results JSON",
        type=["json"],
        label_visibility="collapsed",
        disabled=is_running,
        key="results_uploader",
    )

    if uploaded_results:
        btn_load, btn_preview = st.columns(2)

        with btn_load:
            if st.button("📥 Load", use_container_width=True, disabled=is_running):
                try:
                    raw = json.loads(uploaded_results.read().decode("utf-8"))
                    report, history = _load_from_dict(raw)

                    if report:
                        st.session_state.last_report = report
                    if history:
                        st.session_state.last_history = history

                    msgs = []
                    if report:
                        msgs.append(f"report ({report.final_status})")
                    if history:
                        msgs.append(f"{len(history)} iteração(ões)")

                    if msgs:
                        st.success(f"✅ {', '.join(msgs)}")
                    else:
                        st.warning("JSON válido mas sem report/histórico.")

                    st.rerun()

                except Exception as exc:
                    st.error(f"❌ {exc}")

        with btn_preview:
            if st.button("🔍 Preview", use_container_width=True, disabled=is_running):
                try:
                    raw = json.loads(uploaded_results.getvalue().decode("utf-8"))
                    if "outputs" in raw:
                        st.json({
                            "format": "LangSmith",
                            "top_keys": list(raw.keys()),
                            "outputs_keys": list(raw["outputs"].keys()),
                        })
                    else:
                        st.json({
                            "format": "QA State",
                            "top_keys": list(raw.keys()),
                        })
                except Exception as exc:
                    st.error(f"❌ {exc}")

with imp_col2:
    # Live status of what's currently in session
    report_loaded: ChroniclerReport | None = st.session_state.get("last_report")
    history_loaded: list = st.session_state.get("last_history") or []

    st.markdown("#### 📦 Sessão atual")

    if report_loaded:
        status_emoji = {"PASSED": "✅", "FAILED": "❌", "MAX_ITERATIONS": "⚠️"}.get(
            report_loaded.final_status, "ℹ️"
        )
        st.info(
            f"{status_emoji} **Report** disponível — "
            f"`{report_loaded.final_status}` · "
            f"{report_loaded.total_iterations} iteração(ões) · "
            f"{len(report_loaded.vulnerabilities)} vuln(s)"
        )
        if st.button("📋 Ver Report", use_container_width=True):
            st.switch_page("pages/5_Report.py")
    else:
        st.warning("Nenhum report em sessão.")

    if history_loaded:
        full = sum(1 for h in history_loaded if isinstance(h, HistoryRecord))
        partial = len(history_loaded) - full
        st.info(
            f"🕐 **Histórico** disponível — "
            f"{full} iteração(ões) completa(s), "
            f"{partial} parcial(ais)"
        )
        if st.button(f"🕐 Ver Histórico ({len(history_loaded)})", use_container_width=True):
            st.switch_page("pages/6_History.py")
    else:
        st.warning("Nenhum histórico em sessão.")

# ─── Agent Execution ──────────────────────────────────────────────────────────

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

if st.session_state.is_running and not st.session_state.get("_run_done", False):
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
                    unsafe_allow_html=True,
                )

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