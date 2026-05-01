import streamlit as st
from models.models import HistoryRecord, IterationMidHistory

st.set_page_config(page_title="Iteration History", layout="wide")
st.title("🕐 Iteration History")

history: list[HistoryRecord| IterationMidHistory] = st.session_state.get("last_history", [])

if not history:
    st.info("Nenhuma história disponível. Corre o agente primeiro.")
    st.stop()

for record in history:
    with st.expander(f"🔁 Iteration {record.iteration} — Score {record.robustness_score}/100"):

        # Métricas rápidas
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Tests Passed",  record.sandbox_result.tests_passed)
        m2.metric("Tests Failed",  record.sandbox_result.tests_failed)
        m3.metric("Errors",        record.sandbox_result.tests_error)
        m4.metric("Duration (s)",  record.sandbox_result.duration_seconds)

        st.divider()
        left, right = st.columns(2)

        with left:
            st.markdown("#### 🔍 Code Analyst")
            st.write(record.code_analyst)
            st.markdown("#### 🧪 Edge Cases")
            st.write(record.edge_case)

        with right:
            st.markdown("#### 🛡️ Security")
            st.write(record.security)
            st.markdown("#### 💥 Chaos")
            st.write(record.chaos)

        st.divider()
        st.markdown("#### 🛠️ Refactor Plan")
        st.write(record.refactor_plan)

        st.markdown("#### 📝 Diff")
        for path, diff in record.diff.items():
            with st.expander(path):
                st.code(diff, language="diff")