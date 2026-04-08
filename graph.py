# arena/graph.py
import os
from pathlib import Path

from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.sqlite import SqliteSaver

from state import QAState
from nodes import *
from utils.workspace import apply_patch, read_file, search_code
import uuid


builder = StateGraph(QAState)
refactor_tools_node = ToolNode([apply_patch, read_file])
error_analyst_node = ToolNode([search_code, read_file])

# Code Context
builder.add_node("prepare_workspace", prepare_workspace)
builder.add_node("build_focused_context", build_focused_context)

# Agents
builder.add_node("security_probe", security_probe)
builder.add_node("chaos", chaos)
builder.add_node("edge_case", edge_case)
builder.add_node("code_analyst", code_analyst)
builder.add_node("test_writer", test_writer)
builder.add_node("refactor", refactor)
builder.add_node("arbitrator", arbitrator)
builder.add_node("chronicler", chronicler)
builder.add_node("error_analyst", error_analyst)

# Tools
builder.add_node("refactor_tools", refactor_tools_node)
builder.add_node("error_analyst_tools", error_analyst_node)

# Entry
builder.set_entry_point("prepare_workspace")

# After analysis → QA crew (sequential)
builder.add_edge("prepare_workspace", "code_analyst")
builder.add_edge("code_analyst", "edge_case")
builder.add_edge("edge_case", "security_probe")
builder.add_edge("security_probe", "chaos")


# QA crew done → test synthesis
builder.add_edge("chaos", "test_writer")
builder.add_edge("test_writer", "arbitrator")


# Conditional edge from arbitrator
builder.add_conditional_edges(
    "arbitrator",
    route_after_arbitrator,
    {
        "error_analyst": "error_analyst",
        "chronicler": "chronicler",
    },
)

builder.add_conditional_edges(
    "error_analyst",
    tools_condition,
    {
        "tools": "error_analyst_tools",
        "__end__": "build_focused_context",
    }
)

builder.add_edge("error_analyst_tools", "error_analyst")
builder.add_edge("error_analyst", "build_focused_context")
builder.add_edge("build_focused_context", "refactor")

builder.add_conditional_edges(
    "refactor",
    tools_condition,
    {
        "tools": "refactor_tools",
        "__end__": "error_analyst",
    }
)
# 2. Depois de a tool rodar, volta para o refactor agent
# para ele ver o resultado e decidir o próximo passo
builder.add_edge("refactor_tools", "refactor")

# Refactor → back to code analyst to re-analyse before next QA round
builder.add_edge("refactor", "prepare_workspace")

# Chronicler → done
builder.add_edge("chronicler", END)

os.makedirs("data", exist_ok=True)
# ── Memory ───────────────────────────────────────────────────────
with SqliteSaver.from_conn_string("") as memory:
    config = RunnableConfig(
        configurable={"thread_id": str(uuid.uuid4())}
)
# ── Compile ───────────────────────────────────────────────────────
    app = builder.compile(checkpointer=memory)

    print(app.get_graph().draw_mermaid())
    state = QAState(source_path=Path("/"))
    #app.invoke(state,config=config)