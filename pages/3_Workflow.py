import streamlit as st
from FE_state import init_state

st.set_page_config(page_title="Global Settings", layout="wide")
st.title("⚙️ Global Settings")
state = init_state()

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
        value=state.max_iterations
    )
with col2:
    state.robustness_threshold = st.slider(
        "Robustness Threshold",
        0, 100,
        state.robustness_threshold
    )
with col3:
    state.analysis_lvl = st.selectbox(
        "Analysis Level",
        options=["Lean", "Standard", "Deep"],
        index=["Lean", "Standard", "Deep"].index(state.analysis_lvl)
    )

col4, col5 = st.columns(2)
with col4:
    state.number_of_files_to_focus = st.number_input(
        "Number of Files to Focus",
        min_value=1,
        max_value=20,
        value=state.number_of_files_to_focus
    )
with col5:
    state.number_of_findings = st.number_input(
        "Number of Findings",
        min_value=1,
        max_value=20,
        value=state.number_of_findings
    )

# -----------------------------
# 📚 LESSONS CONFIG
# -----------------------------
st.subheader("📚 Lessons")
col6, col7 = st.columns(2)

with col6:
    state.lessons_path = st.text_input(
        "Lessons Path",
        value=state.lessons_path
    )
with col7:
    state.lessons_summarize_after = st.number_input(
        "Summarize After (N lessons)",
        min_value=1,
        max_value=100,
        value=state.lessons_summarize_after
    )

# -----------------------------
# 🧪 TEST CONFIG
# -----------------------------
st.subheader("🧪 Testing")
state.max_test_attempts = st.number_input(
    "Max Test Attempts",
    min_value=1,
    max_value=20,
    value=state.max_test_attempts
)

# -----------------------------
# 💾 SAVE
# -----------------------------
st.divider()
if st.button("💾 Save Config"):
    st.success("Configuração salva com sucesso!")
    st.json(state.model_dump())