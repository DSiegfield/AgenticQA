# arena/graph.py
import os
from pathlib import Path

from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.sqlite import SqliteSaver

from llm import activate_llms
from models.global_settings import GlobalSettings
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
builder.add_node("capture_snapshot", capture_snapshot)
builder.add_node("track_diff", track_diff)
builder.add_node("finish_iteration", finish_iteration)

# Agents
builder.add_node("security_probe", security_probe)
builder.add_node("chaos", chaos)
builder.add_node("edge_case", edge_case)
builder.add_node("code_analyst", code_analyst)
builder.add_node("test_writer", test_writer)
builder.add_node("refactor_plan", refactor_plan)
builder.add_node("refactor_execute", refactor_execute)
builder.add_node("arbitrator", arbitrator)
builder.add_node("chronicler", chronicler)
builder.add_node("error_analyst", error_analyst)

# Tools
builder.add_node("refactor_tools", refactor_tools_node)
builder.add_node("error_analyst_tools", error_analyst_node)

# Entry
builder.set_entry_point("prepare_workspace")

# After analysis → QA crew (sequential)
builder.add_edge("prepare_workspace", "capture_snapshot")
builder.add_edge("capture_snapshot", "code_analyst")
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
builder.add_edge("build_focused_context", "refactor_plan")
builder.add_edge("refactor_plan", "refactor_execute")

builder.add_conditional_edges(
    "refactor_execute",
    tools_condition,
    {
        "tools": "refactor_tools",
        "__end__": "track_diff",
    }
)
# 2. Depois de a tool rodar, volta para o refactor agent
# para ele ver o resultado e decidir o próximo passo
builder.add_edge("refactor_tools", "refactor_execute")

# Refactor → back to code analyst to re-analyse before next QA round
builder.add_edge("refactor_execute", "track_diff")
builder.add_edge("track_diff", "finish_iteration")
builder.add_edge("finish_iteration", "prepare_workspace")

# Chronicler → done
builder.add_edge("chronicler", END)



def start_graph():
    
    
    os.makedirs("data", exist_ok=True)
    with SqliteSaver.from_conn_string("") as memory:
        config = RunnableConfig(
            configurable={"thread_id": str(uuid.uuid4())}
        )

        # ── Compile ───────────────────────────────────────────────────────
        app = builder.compile(checkpointer=memory)

        # ── Start State  ──────────────────────────────────────────────────
        state = QAState()
        
        app.invoke(state, config=config)


if __name__ == "__main__":
    app = builder.compile()
    print(app.get_graph().draw_mermaid())