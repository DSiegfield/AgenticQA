import streamlit as st
from FE_state import init_state

st.set_page_config(page_title="Global Settings", layout="wide")
st.title("⚙️ Global Settings")

state = init_state()

# -----------------------------
# ⚙️ CONFIG GLOBAL EXTRA
# -----------------------------
col1, col2 = st.columns(2)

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

# -----------------------------
# 💾 SAVE
# -----------------------------
st.divider()
if st.button("💾 Save Config"):
    st.success("Configuração salva com sucesso!")
    st.json(state.model_dump())