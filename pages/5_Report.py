import json

import streamlit as st
from models.responses import ChroniclerReport
from utils.report import generate_pdf

st.set_page_config(page_title="QA Report", layout="wide")

report: ChroniclerReport | None = st.session_state.get("last_report")

if not report:
    st.warning("Nenhum report disponível.")
    st.caption("Corre o agente **ou** importa um JSON na página principal.")
    if st.button("← Voltar"):
        st.switch_page("AgenticQA.py")
    st.stop()

# ── Download buttons ──────────────────────────────────────────────────────────
col_pdf, col_json, col_back, _ = st.columns([1, 1, 1, 2])

with col_pdf:
    pdf_bytes = generate_pdf(report)
    st.download_button(
        label="📄 Download PDF",
        data=pdf_bytes,
        file_name="qa_report.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

with col_json:
    st.download_button(
        label="📦 Download JSON",
        data=json.dumps(report.model_dump(), indent=2, default=str),
        file_name="qa_report.json",
        mime="application/json",
        use_container_width=True,
    )

with col_back:
    if st.button("← Control Center", use_container_width=True):
        st.switch_page("AgenticQA.py")

# ── Status banner ─────────────────────────────────────────────────────────────
st.title("📋 QA Audit Report")

status_color = {
    "PASSED":         "success",
    "FAILED":         "error",
    "MAX_ITERATIONS": "warning",
}.get(report.final_status, "info")

getattr(st, status_color)(f"**{report.final_status}** — {report.total_iterations} iteration(s)")

st.divider()

# ── Top metrics ───────────────────────────────────────────────────────────────
m1, m2, m3, m4 = st.columns(4)
m1.metric("Iterations",      report.total_iterations)
m2.metric("Vulnerabilities", len(report.vulnerabilities))
m3.metric("Recommendations", len(report.recommendations))
m4.metric("Maturity",        report.final_assessment.maturity.upper())

st.divider()

# ── Convergence ───────────────────────────────────────────────────────────────
st.subheader("📈 Convergence Analysis")
col1, col2 = st.columns([1, 2])
with col1:
    st.metric("Trend", report.convergence.trend.upper())
    st.metric("Production Ready", "✅" if report.final_assessment.production_ready else "❌")
    # Score evolution mini-chart
    if report.convergence.score_evolution:
        import pandas as pd
        df = pd.DataFrame({
            "Iter": range(len(report.convergence.score_evolution)),
            "Score": report.convergence.score_evolution,
        })
        st.line_chart(df.set_index("Iter"), height=140)
with col2:
    st.write(report.convergence.assessment)

st.divider()

# ── Two-column detail ─────────────────────────────────────────────────────────
left, right = st.columns(2)

with left:
    st.markdown("#### 🔁 Failure Patterns")
    for p in report.failure_patterns:
        st.markdown(f"- {p}")

    st.markdown("#### ⚠️ Systemic Weaknesses")
    for w in report.systemic_weaknesses:
        st.markdown(f"- {w}")

    st.markdown("#### 🚧 Blockers")
    for b in report.final_assessment.blockers:
        st.markdown(f"- {b}")

with right:
    st.markdown("#### ✅ Recommendations")
    for r in report.recommendations:
        st.markdown(f"- {r}")

    st.markdown("#### 🛡️ Vulnerabilities")
    for vuln in report.vulnerabilities:
        status_emoji = {"open": "🔴", "fixed": "✅", "partial": "🟡"}.get(vuln.status, "")
        with st.expander(
            f"{status_emoji} [{vuln.status.upper()}] {vuln.id} — {vuln.category}"
        ):
            st.write(vuln.description)
            st.caption(
                f"Iteration {vuln.iteration_found} | "
                f"Files: {', '.join(vuln.affected_files)}"
            )

st.divider()

# ── Problematic files ─────────────────────────────────────────────────────────
st.subheader("📁 Most Problematic Files")
for f in report.problematic_files:
    severity_emoji = {
        "critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"
    }.get(f.severity, "")
    with st.expander(
        f"{severity_emoji} [{f.severity.upper()}] {f.file_path} — {f.failure_count} failure(s)"
    ):
        for r in f.reasons:
            st.markdown(f"- {r}")

st.divider()

# ── Refactor effectiveness ────────────────────────────────────────────────────
if report.refactor_effectiveness:
    st.subheader("🛠️ Refactor Effectiveness")
    r = report.refactor_effectiveness
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**✅ Successful**")
        for x in r.successful_fixes:
            st.markdown(f"- {x}")
    with c2:
        st.markdown("**❌ Ineffective**")
        for x in r.ineffective_refactors:
            st.markdown(f"- {x}")
    with c3:
        st.markdown("**⚙️ Over-engineering**")
        for x in r.over_engineering:
            st.markdown(f"- {x}")
    st.info(r.summary)

st.divider()

# ── Iteration timeline ────────────────────────────────────────────────────────
st.subheader("🕐 Iteration Timeline")
for it in report.iteration_timeline:
    label = "✅" if not it.errors else "❌"
    with st.expander(f"{label} Iteration {it.iteration} — {it.impact}"):
        st.markdown(f"**Errors:** {it.errors}")
        st.markdown(f"**Root Cause:** {it.root_cause}")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Planned Changes**")
            for c in it.planned_changes:
                st.markdown(f"- {c}")
        with col2:
            st.markdown("**Actual Changes**")
            for c in it.actual_changes:
                st.markdown(f"- {c}")

st.divider()

# ── Final assessment ──────────────────────────────────────────────────────────
st.subheader("🎯 Final Assessment")
fa = report.final_assessment
st.markdown(f"**{fa.summary}**")

st.divider()

# ── Raw JSON ──────────────────────────────────────────────────────────────────
with st.expander("🗂️ Raw JSON"):
    st.json(report.model_dump())