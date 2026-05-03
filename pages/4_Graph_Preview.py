import streamlit as st
from streamlit_agraph import agraph, Node, Edge, Config

st.set_page_config(page_title="Graph View", layout="wide")
st.title("🕸️ Agent Graph")

nodes = [
    # Fluxo principal — coluna central
    Node(id="__start__",             label="__start__",             size=20, color="#ffffff", x=0,    y=-150),
    Node(id="prepare_workspace",     label="prepare_workspace",     size=25, color="#e8e4ff", x=0,    y=0),
    Node(id="capture_snapshot",      label="capture_snapshot",      size=25, color="#e8e4ff", x=0,    y=150),
    Node(id="code_analyst",          label="code_analyst",          size=25, color="#e8e4ff", x=0,    y=300),
    Node(id="edge_case",             label="edge_case",             size=25, color="#e8e4ff", x=0,    y=450),
    Node(id="security_probe",        label="security_probe",        size=25, color="#e8e4ff", x=0,    y=600),
    Node(id="chaos",                 label="chaos",                 size=25, color="#e8e4ff", x=0,    y=750),
    Node(id="test_writer",           label="test_writer",           size=25, color="#e8e4ff", x=0,    y=900),
    Node(id="test_executor",         label="test_executor",         size=25, color="#d0f0ff", x=0,    y=1050),  # novo
    Node(id="test_judge",            label="test_judge",            size=25, color="#d0f0ff", x=0,    y=1200),  # novo
    Node(id="arbitrator",            label="arbitrator",            size=25, color="#d4c8ff", x=0,    y=1400),

    # Ramo direito — caminho feliz
    Node(id="chronicler",            label="chronicler",            size=25, color="#e8e4ff", x=300,  y=1550),
    Node(id="__end__",               label="__end__",               size=20, color="#bfb6fc", x=300,  y=1700),

    # Ramo esquerdo — loop de correção
    Node(id="error_analyst",         label="error_analyst",         size=25, color="#e8e4ff", x=-300, y=1550),
    Node(id="error_analyst_tools",   label="error_analyst_tools",   size=20, color="#ffe0b2", x=-600, y=1550),
    Node(id="build_focused_context", label="build_focused_context", size=25, color="#e8e4ff", x=-300, y=1700),
    Node(id="refactor_plan",         label="refactor_plan",         size=25, color="#e8e4ff", x=-300, y=1850),
    Node(id="refactor_execute",      label="refactor_execute",      size=25, color="#e8e4ff", x=-300, y=2000),
    Node(id="refactor_tools",        label="refactor_tools",        size=20, color="#ffe0b2", x=-600, y=2000),
    Node(id="track_diff",            label="track_diff",            size=25, color="#e8e4ff", x=-300, y=2150),
    Node(id="finish_iteration",      label="finish_iteration",      size=25, color="#e8e4ff", x=-300, y=2300),
]

s = {"color": "#aaa", "width": 2}
d = {"color": "#9c88ff", "width": 2, "dashes": True}

edges = [
    # Fluxo principal
    Edge(source="__start__",             target="prepare_workspace",     **s),
    Edge(source="prepare_workspace",     target="capture_snapshot",      **s),
    Edge(source="capture_snapshot",      target="code_analyst",          **s),
    Edge(source="code_analyst",          target="edge_case",             **s),
    Edge(source="edge_case",             target="security_probe",        **s),
    Edge(source="security_probe",        target="chaos",                 **s),
    Edge(source="chaos",                 target="test_writer",           **s),
    Edge(source="test_writer",           target="test_executor",         **s),   # novo
    Edge(source="test_executor",         target="test_judge",            **s),   # novo

    # test_judge condicional
    Edge(source="test_judge",            target="test_writer",           label="↺ rewrite", **d),
    Edge(source="test_judge",            target="arbitrator",            label="✓ accept",  **d),

    # Arbitrator condicional
    Edge(source="arbitrator",            target="chronicler",            label="✓ done",  **d),
    Edge(source="arbitrator",            target="error_analyst",         label="✗ retry", **d),

    # Fim
    Edge(source="chronicler",            target="__end__",               **s),

    # Loop error analyst
    Edge(source="error_analyst",         target="error_analyst_tools",   label="tools", **d),
    Edge(source="error_analyst_tools",   target="error_analyst",         **s),
    Edge(source="error_analyst",         target="build_focused_context", **s),

    # Loop refactors
    Edge(source="build_focused_context", target="refactor_plan",         **s),
    Edge(source="refactor_plan",         target="refactor_execute",      **s),
    Edge(source="refactor_execute",      target="refactor_tools",        label="tools", **d),
    Edge(source="refactor_tools",        target="refactor_execute",      **s),
    Edge(source="refactor_execute",      target="track_diff",            **s),
    Edge(source="track_diff",            target="finish_iteration",      **s),

    # Volta ao início
    Edge(source="finish_iteration",      target="prepare_workspace",     label="retry ↑", **d),
]

config = Config(
    width=1200,
    height=1200,
    directed=True,
    physics=False,
    hierarchical=False,
    nodeHighlightBehavior=True,
    highlightColor="#9c88ff",
)

agraph(nodes=nodes, edges=edges, config=config)