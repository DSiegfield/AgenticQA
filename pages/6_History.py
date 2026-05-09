import streamlit as st
from models.models import HistoryRecord, IterationMidHistory

st.set_page_config(page_title="Iteration History", layout="wide")
st.title("🕐 Iteration History")

history: list[HistoryRecord | IterationMidHistory] = st.session_state.get("last_history", [])

if not history:
    st.warning("Nenhum histórico disponível.")
    st.caption("Corre o agente **ou** importa um JSON na página principal.")
    if st.button("← Voltar"):
        st.switch_page("AgenticQA.py")
    st.stop()

# ── Summary metrics ───────────────────────────────────────────────────────────
full_iters = [h for h in history if isinstance(h, HistoryRecord)]
partial_iters = [h for h in history if isinstance(h, IterationMidHistory) and not isinstance(h, HistoryRecord)]

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Iterações",  len(history))
m2.metric("Com Refactor",     len(full_iters))
m3.metric("Sem Refactor",     len(partial_iters))
scores = [h.robustness_score for h in history if h.robustness_score is not None]
m4.metric("Score Final",      f"{scores[-1]}/100" if scores else "N/A")

if st.button("← Voltar ao Control Center"):
    st.switch_page("AgenticQA.py")

report = st.session_state.get("last_report")
if report:
    if st.button("📋 Ver Report Completo"):
        st.switch_page("pages/5_Report.py")

st.divider()

# ── Score evolution bar ───────────────────────────────────────────────────────
if len(scores) > 1:
    import pandas as pd
    df = pd.DataFrame({"Iteração": list(range(len(scores))), "Score": scores})
    st.line_chart(df.set_index("Iteração"), height=180)
    st.divider()

# ── Per-iteration expanders ───────────────────────────────────────────────────
for record in history:
    is_full = isinstance(record, HistoryRecord)
    score   = record.robustness_score

    score_color = "🟢" if score >= 80 else ("🟡" if score >= 50 else "🔴")
    tag   = "✅ Refactor aplicado" if is_full else "⏩ Sem refactor"
    label = f"{score_color} Iteração {record.iteration} — Score {score}/100  [{tag}]"

    with st.expander(label):

        # ── Test result metrics ──────────────────────────────────────────────
        sb = record.sandbox_result
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("✅ Passed",    sb.tests_passed)
        c2.metric("❌ Failed",    sb.tests_failed)
        c3.metric("⚠️ Errors",    sb.tests_error)
        c4.metric("⏱️ Duration",  f"{sb.duration_seconds:.1f}s")

        # ── Failures (collapsible) ───────────────────────────────────────────
        if sb.failures_summary:
            with st.expander("🔍 Failures"):
                st.code(sb.failures_summary, language="text")
        if sb.errors_summary:
            with st.expander("💥 Errors"):
                st.code(sb.errors_summary, language="text")

        st.divider()

        # ── Analysis columns ────────────────────────────────────────────────
        left, right = st.columns(2)

        with left:
            st.markdown("#### 🔍 Code Analyst")
            st.json(record.code_analyst, expanded=False)

            st.markdown("#### 🧪 Edge Cases")
            st.json(record.edge_case, expanded=False)

        with right:
            st.markdown("#### 🛡️ Security")
            st.json(record.security, expanded=False)

            st.markdown("#### 💥 Chaos")
            st.json(record.chaos, expanded=False)

        # ── Refactor feedback (arbitrator) ──────────────────────────────────
        if record.refactor_feedback:
            st.divider()
            st.markdown("#### 🤖 Arbitrator Feedback")
            fb = record.refactor_feedback
            st.info(fb.summary)

            if fb.fixes:
                with st.expander(f"🔧 {len(fb.fixes)} fix(es) sugerido(s)"):
                    for fix in fb.fixes:
                        cat_emoji = {
                            "security": "🛡️", "code": "🔧",
                            "edge_case": "🧪", "chaos": "💥",
                        }.get(fix.category, "📌")
                        st.markdown(
                            f"**{cat_emoji} {fix.test_name}** `{fix.source_file}`"
                        )
                        st.markdown(f"- **Problema:** {fix.what_is_wrong}")
                        st.markdown(f"- **Solução:** {fix.what_to_do}")
                        st.divider()

        # ── Refactor plan & diff (HistoryRecord only) ───────────────────────
        if is_full:
            st.divider()

            with st.expander("🗺️ Refactor Plan"):
                plan = record.refactor_plan
                st.markdown(f"**Root Cause:** {plan.root_cause}")
                st.markdown(f"**Impact:** {plan.impact}")
                if plan.changes:
                    st.markdown("**Changes planned:**")
                    for ch in plan.changes:
                        emoji = {"modify": "✏️", "create": "➕", "delete": "🗑️"}.get(
                            ch.change_type, "📄"
                        )
                        st.markdown(f"- {emoji} `{ch.file_path}` — {ch.description}")

            if record.diff:
                with st.expander(f"📝 Diff ({len(record.diff)} ficheiro(s))"):
                    for path, diff_text in record.diff.items():
                        st.markdown(f"**`{path}`**")
                        st.code(diff_text, language="diff")
        else:
            st.info("⏩ Nenhum refactor foi aplicado nesta iteração.")

        # ── Raw JSON ────────────────────────────────────────────────────────
        with st.expander("🗂️ Raw JSON"):
            st.json(record.model_dump())