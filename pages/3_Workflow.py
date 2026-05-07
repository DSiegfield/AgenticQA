import json
from pathlib import Path

import streamlit as st
from FE_state import init_state
from nodes.learning.test_summarizer import SummarizedLesson

st.set_page_config(page_title="Global Settings", layout="wide")
st.title("⚙️ Global Settings")
state = init_state()

analysis_lvl = ["Lean", "Full"]

# -----------------------------
# ⚙️ ANALYSIS CONFIG
# -----------------------------
st.subheader("🔍 Analysis")
col1, col2, col3 = st.columns(3)

with col1:
    state.max_iterations = st.number_input(
        "Max Iterations",
        min_value=1,
        max_value=50,
        value=state.max_iterations,
        help="Quantas Iterações devem ser feitas"
    )
with col2:
    state.robustness_threshold = st.slider(
        "Robustness Threshold",
        0, 100,
        state.robustness_threshold,
        help="Se o Arbitator der um valor superior ou igual ao Limiar, passa imediatamente com sucesso"
    )
with col3:
    state.analysis_lvl = st.selectbox(
        "Analysis Level",
        options=analysis_lvl,
        index=analysis_lvl.index(state.analysis_lvl),
        help="Se Lean, os analistas ativam uma vez, Se Full activam em todas a iterações"
    )

col4, col5 = st.columns(2)
with col4:
    state.number_of_files_to_focus = st.number_input(
        "Number of Files to Focus",
        min_value=1,
        max_value=20,
        value=state.number_of_files_to_focus,
        help="Configurado via variável de ambiente LESSONS_PATH"
    )
with col5:
    state.number_of_findings = st.number_input(
        "Number of Findings",
        min_value=1,
        max_value=20,
        value=state.number_of_findings,
        help="Numero de Falhas que cada analista deve encontrar"
    )

# -----------------------------
# 📚 LESSONS CONFIG
# -----------------------------
st.subheader("📚 Lessons")
col6, col7 = st.columns(2)

with col6:
    st.text_input(
        "Lessons Path",
        value=state.lessons_path,
        disabled=True,
        help="Configurado via variável de ambiente LESSONS_PATH"
    )
with col7:
    state.lessons_summarize_after = st.number_input(
        "Summarize After (N lessons)",
        min_value=1,
        max_value=100,
        value=state.lessons_summarize_after,
        help="Quantidade de Lessons até Fazer um Sumário"
    )

# -----------------------------
# 🧪 TEST CONFIG
# -----------------------------
st.subheader("🧪 Testing")
state.max_test_attempts = st.number_input(
    "Max Test Attempts",
    min_value=1,
    max_value=20,
    value=state.max_test_attempts,
    help="Quantidade de vezes que o Test Judge vai obrigar o Test Writer a fazer fix"
)

st.warning(
    "⚠️ As lessons devem ser resetadas sempre que se muda de projeto a ser analisado. "
    "As lessons de um projeto podem confundir os agentes quando estás num projeto diferente."
)
lessons_file = Path(state.lessons_path) / "lessons.json"

if lessons_file.exists():
    raw = json.loads(lessons_file.read_text(encoding="utf-8"))
    lessons = [SummarizedLesson(**l) for l in raw.get("lessons", [])]

    if lessons:
        for i, lesson in enumerate(lessons, 1):
            with st.expander(f"#{i} · {lesson.pattern}  —  🔁 {lesson.frequency}x"):
                st.markdown(f"**❌ Mistake:** {lesson.mistake}")
                st.markdown(f"**✅ Fix:** {lesson.fix}")

        st.caption(f"{len(lessons)} lesson(s) carregadas de `{lessons_file}`")

        st.divider()
        col_reset, _ = st.columns([1, 5])
        with col_reset:
            if st.button("🗑️ Reset Lessons", type="primary"):
                lessons_file.write_text(
                    json.dumps({"lessons": []}, indent=2),
                    encoding="utf-8"
                )
                st.warning("Lessons apagadas.")
                st.rerun()
    else:
        st.info("Sem lessons registadas ainda.")
else:
    st.warning(f"Ficheiro não encontrado: `{lessons_file}`")

# -----------------------------
# 💾 SAVE
# -----------------------------
st.divider()
if st.button("💾 Save Config"):
    st.success("Configuração salva com sucesso!")
    st.json(state.model_dump())