import streamlit as st
from streamlit_agraph import agraph, Node, Edge, Config

st.set_page_config(page_title="Graph View", layout="wide")
st.title("🕸️ Agent Graph")

# ── Colour palette ──────────────────────────────────────────────────────────
C_INFRA     = "#e8e4ff"   # infrastructure / workspace
C_ANALYSIS  = "#ffd6e7"   # analysis agents
C_TEST      = "#d0f0ff"   # test pipeline
C_REFACTOR  = "#d4edda"   # refactor pipeline
C_DECISION  = "#d4c8ff"   # routers / decision nodes
C_TOOL      = "#ffe0b2"   # tool nodes
C_LEARNING  = "#fff3cd"   # learning / lessons
C_START_END = "#bfb6fc"   # start / end

# ── Layout constants ────────────────────────────────────────────────────────
CX   =    0   # centre column x
RX   =  380   # right branch x
LX   = -380   # left branch x
TLX  = -680   # tool nodes (far left)

SZ   = 25     # default node size
SZ_S = 20     # small node (tools, start/end)
DY   = 130    # vertical step between main nodes

nodes = [
    # ── Start ──────────────────────────────────────────────────────────────
    Node(id="__start__",             label="__start__",             size=SZ_S, color=C_START_END, x=CX,   y=0),

    # ── Infrastructure ─────────────────────────────────────────────────────
    Node(id="prepare_workspace",     label="prepare_workspace",     size=SZ,   color=C_INFRA,     x=CX,   y=1*DY),
    Node(id="capture_snapshot",      label="capture_snapshot",      size=SZ,   color=C_INFRA,     x=CX,   y=2*DY),

    # ── Analysis agents ────────────────────────────────────────────────────
    Node(id="code_analyst",          label="code_analyst",          size=SZ,   color=C_ANALYSIS,  x=CX,   y=3*DY),
    Node(id="edge_case",             label="edge_case",             size=SZ,   color=C_ANALYSIS,  x=CX,   y=4*DY),
    Node(id="security_probe",        label="security_probe",        size=SZ,   color=C_ANALYSIS,  x=CX,   y=5*DY),
    Node(id="chaos",                 label="chaos",                 size=SZ,   color=C_ANALYSIS,  x=CX,   y=6*DY),
    Node(id="test_files_analyst",    label="test_files_analyst",    size=SZ,   color=C_ANALYSIS,  x=CX,   y=7*DY),

    # ── Test context & orchestration ───────────────────────────────────────
    Node(id="build_test_context",    label="build_test_context",    size=SZ,   color=C_INFRA,     x=CX,   y=8*DY),
    Node(id="test_manager",          label="test_manager",          size=SZ,   color=C_DECISION,  x=CX,   y=9*DY),

    # ── Test pipeline ──────────────────────────────────────────────────────
    Node(id="test_writer",           label="test_writer",           size=SZ,   color=C_TEST,      x=CX,   y=10*DY),
    Node(id="test_executor",         label="test_executor",         size=SZ,   color=C_TEST,      x=CX,   y=11*DY),
    Node(id="test_judge",            label="test_judge",            size=SZ,   color=C_DECISION,  x=CX,   y=12*DY),

    # ── Lessons (right of test_judge) ──────────────────────────────────────
    Node(id="lessons_summarizer",    label="lessons_summarizer",    size=SZ,   color=C_LEARNING,  x=RX,   y=12*DY),

    # ── Arbitrator ─────────────────────────────────────────────────────────
    Node(id="arbitrator",            label="arbitrator",            size=SZ,   color=C_DECISION,  x=CX,   y=14*DY),

    # ── Happy path (right) ─────────────────────────────────────────────────
    Node(id="chronicler",            label="chronicler",            size=SZ,   color=C_INFRA,     x=RX,   y=16*DY),
    Node(id="__end__",               label="__end__",               size=SZ_S, color=C_START_END, x=RX,   y=17*DY),

    # ── Error / refactor loop (left) ───────────────────────────────────────
    Node(id="error_analyst",         label="error_analyst",         size=SZ,   color=C_REFACTOR,  x=LX,   y=16*DY),
    Node(id="error_analyst_tools",   label="error_analyst_tools",   size=SZ_S, color=C_TOOL,      x=TLX,  y=16*DY),
    Node(id="build_error_context",   label="build_error_context",   size=SZ,   color=C_INFRA,     x=LX,   y=17*DY),
    Node(id="refactor_plan",         label="refactor_plan",         size=SZ,   color=C_REFACTOR,  x=LX,   y=18*DY),
    Node(id="refactor_execute",      label="refactor_execute",      size=SZ,   color=C_REFACTOR,  x=LX,   y=19*DY),
    Node(id="refactor_tools",        label="refactor_tools",        size=SZ_S, color=C_TOOL,      x=TLX,  y=19*DY),
    Node(id="track_diff",            label="track_diff",            size=SZ,   color=C_INFRA,     x=LX,   y=20*DY),
    Node(id="finish_iteration",      label="finish_iteration",      size=SZ,   color=C_DECISION,  x=LX,   y=21*DY),

    # ── Skip analysts shortcut ─────────────────────────────────────────────
    Node(id="skip_analysts",         label="skip_analysts",         size=SZ_S, color=C_INFRA,     x=TLX,  y=21*DY),
]

# ── Edge styles ─────────────────────────────────────────────────────────────
s = {"color": "#aaa",    "width": 2}
d = {"color": "#9c88ff", "width": 2, "dashes": True}

edges = [
    # Start
    Edge(source="__start__",             target="prepare_workspace",     **s),

    # Infrastructure
    Edge(source="prepare_workspace",     target="capture_snapshot",      **s),

    # Analysis chain
    Edge(source="capture_snapshot",      target="code_analyst",          **s),
    Edge(source="code_analyst",          target="edge_case",             **s),
    Edge(source="edge_case",             target="security_probe",        **s),
    Edge(source="security_probe",        target="chaos",                 **s),
    Edge(source="chaos",                 target="test_files_analyst",    **s),

    # Test context
    Edge(source="test_files_analyst",    target="build_test_context",    **s),
    Edge(source="build_test_context",    target="test_manager",          **s),

    # Test pipeline
    Edge(source="test_manager",          target="test_writer",           **s),
    Edge(source="test_writer",           target="test_executor",         **s),
    Edge(source="test_executor",         target="test_judge",            **s),

    # test_judge conditional
    Edge(source="test_judge",            target="lessons_summarizer",    label="↺ rewrite", **d),
    Edge(source="test_judge",            target="test_manager",          label="↺ retry",   **d),
    Edge(source="test_judge",            target="arbitrator",            label="✓ accept",  **d),
    Edge(source="lessons_summarizer",    target="test_manager",          **s),

    # Arbitrator conditional
    Edge(source="arbitrator",            target="chronicler",            label="✓ done",  **d),
    Edge(source="arbitrator",            target="error_analyst",         label="✗ retry", **d),

    # Happy path end
    Edge(source="chronicler",            target="__end__",               **s),

    # Error analyst tool loop
    Edge(source="error_analyst",         target="error_analyst_tools",   label="tools", **d),
    Edge(source="error_analyst_tools",   target="error_analyst",         **s),
    Edge(source="error_analyst",         target="build_error_context",   **s),

    # Refactor pipeline
    Edge(source="build_error_context",   target="refactor_plan",         **s),
    Edge(source="refactor_plan",         target="refactor_execute",      **s),

    # Refactor tool loop
    Edge(source="refactor_execute",      target="refactor_tools",        label="tools", **d),
    Edge(source="refactor_tools",        target="refactor_execute",      **s),
    Edge(source="refactor_execute",      target="track_diff",            **s),
    Edge(source="track_diff",            target="finish_iteration",      **s),

    # finish_iteration routes
    Edge(source="finish_iteration",      target="prepare_workspace",     label="nova iteração ↑", **d),
    Edge(source="finish_iteration",      target="skip_analysts",         label="saltar análise",  **d),
    Edge(source="skip_analysts",         target="test_manager",          label="→ test_manager",  **d),
]

config = Config(
    width=1300,
    height=2900,
    directed=True,
    physics=False,
    hierarchical=False,
    nodeHighlightBehavior=True,
    highlightColor="#9c88ff",
)

# ── Legend ──────────────────────────────────────────────────────────────────
with st.expander("🎨 Legenda de cores", expanded=False):
    cols = st.columns(4)
    legend = [
        (C_INFRA,     "Infraestrutura"),
        (C_ANALYSIS,  "Agentes de análise"),
        (C_TEST,      "Pipeline de testes"),
        (C_REFACTOR,  "Pipeline de refactorização"),
        (C_DECISION,  "Decisão / router"),
        (C_TOOL,      "Nós de ferramentas"),
        (C_LEARNING,  "Sistema de aprendizagem"),
        (C_START_END, "Início / Fim"),
    ]
    for i, (color, label) in enumerate(legend):
        cols[i % 4].markdown(
            f'<span style="background:{color};padding:2px 10px;border-radius:4px;'
            f'border:1px solid #ccc">&nbsp;</span> {label}',
            unsafe_allow_html=True,
        )

agraph(nodes=nodes, edges=edges, config=config)