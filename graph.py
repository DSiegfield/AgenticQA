import os
import uuid

from dotenv import load_dotenv
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.sqlite import SqliteSaver

from FE_state import init_state
from llm import LLMChats
from models.global_settings import GlobalSettings
from state import QAState
from nodes import *
from nodes.routers import route_refactor_execute, route_error_analyst, route_after_arbitrator, route_after_test_judge, \
    route_test_writer, route_after_finish_iteration
from utils.runs import save_run
from utils.workspace import apply_patch, read_file, search_code, create_workspace

load_dotenv()

# ─────────────────────────────────────────────
# Graph definition
# ─────────────────────────────────────────────

builder = StateGraph(QAState)

refactor_tools_node = ToolNode(
    tools=[apply_patch, read_file],
    messages_key="refactor_messages",
)

test_tools_node = ToolNode(
    tools=[read_file],
    messages_key="test_messages",
)

error_analyst_node  = ToolNode([search_code, read_file])


# Code Context
builder.add_node("prepare_workspace",     prepare_workspace)
builder.add_node("build_test_context",    build_focused_context)
builder.add_node("build_error_context",   build_focused_context)
builder.add_node("capture_snapshot",      capture_snapshot)
builder.add_node("track_diff",            track_diff)
builder.add_node("finish_iteration",      finish_iteration)
builder.add_node("skip_analysts",         skip_analysts)

# Agents
builder.add_node("security_probe",      security_probe)
builder.add_node("chaos",               chaos)
builder.add_node("edge_case",           edge_case)
builder.add_node("code_analyst",        code_analyst)
builder.add_node("test_writer",         test_writer)
builder.add_node("test_executor",       test_executor)
builder.add_node("test_judge",          test_judge)
builder.add_node("test_manager",        test_manager)
builder.add_node("lessons_summarizer",  lessons_summarizer)
builder.add_node("refactor_plan",       refactor_plan)
builder.add_node("refactor_execute",    refactor_execute)
builder.add_node("arbitrator",          arbitrator)
builder.add_node("chronicler",          chronicler)
builder.add_node("error_analyst",       error_analyst)
builder.add_node("test_files_analyst",  test_files_analyst)


# Tools
builder.add_node("refactor_tools",      refactor_tools_node)
builder.add_node("error_analyst_tools", error_analyst_node)
#builder.add_node("test_tools",          test_tools_node)

# Entry
builder.set_entry_point("prepare_workspace")

builder.add_edge("prepare_workspace", "capture_snapshot")
builder.add_edge("capture_snapshot",  "code_analyst")
builder.add_edge("code_analyst",      "edge_case")
builder.add_edge("edge_case",         "security_probe")
builder.add_edge("security_probe",    "chaos")
builder.add_edge("chaos",             "test_files_analyst")
builder.add_edge("test_files_analyst","build_test_context")
builder.add_edge("build_test_context","test_manager")

# builder.add_conditional_edges(
#     "test_writer",
#     route_test_writer,
#     {
#         "test_tools":  "test_tools",
#         "test_executor":  "test_executor",
#     },
# )

#builder.add_edge("test_tools",        "test_writer")

builder.add_edge("test_manager", "test_writer")
builder.add_edge("test_writer",  "test_executor")
builder.add_edge("test_executor","test_judge")

builder.add_conditional_edges(
    "test_judge",
    route_after_test_judge,
    {
        "lessons_summarizer":    "lessons_summarizer",
        "test_manager":          "test_manager",
        "arbitrator":            "arbitrator",
    },
)

builder.add_edge("lessons_summarizer", "test_manager")

builder.add_conditional_edges(
    "arbitrator",
    route_after_arbitrator,
    {
        "error_analyst": "error_analyst",
        "chronicler":    "chronicler",
    },
)

# error_analyst ← custom router replaces tools_condition
builder.add_conditional_edges(
    "error_analyst",
    route_error_analyst,
    {
        "error_analyst_tools":  "error_analyst_tools",
        "build_focused_context": "build_error_context",
    },
)
builder.add_edge("error_analyst_tools",   "error_analyst")
builder.add_edge("build_error_context", "refactor_plan")
builder.add_edge("refactor_plan",         "refactor_execute")

# refactor_execute ← custom router replaces tools_condition
builder.add_conditional_edges(
    "refactor_execute",
    route_refactor_execute,
    {
        "refactor_tools": "refactor_tools",
        "track_diff":     "track_diff",
    },
)
builder.add_edge("refactor_tools",   "refactor_execute")
builder.add_edge("track_diff",       "finish_iteration")

builder.add_conditional_edges(
    "finish_iteration",
    route_after_finish_iteration,
    {
        "prepare_workspace": "prepare_workspace",
        "skip_analysts":     "skip_analysts",
    },
)

builder.add_edge("skip_analysts",    "test_manager")
builder.add_edge("chronicler",       END)


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

def start_graph(config: GlobalSettings = None, on_node=None):
    os.makedirs("data", exist_ok=True)

    if config is None:
        config = init_state()
    sandbox = config.sandbox

    workspace = create_workspace(
        source_path=sandbox.source_code_path,
        workspaces_root=sandbox.workspace_path,
    )

    state = QAState(
        # workspace / container
        source_path=sandbox.source_code_path,
        workspace=workspace,
        engine=sandbox.engine,
        container_timeout=sandbox.timeout,
        image=sandbox.image,

        # iterations
        max_iterations=config.max_iterations,
        max_test_attempts=config.max_test_attempts,

        # thresholds & analysis
        robustness_threshold=config.robustness_threshold,
        analysis_lvl=config.analysis_lvl,
        number_of_files_to_focus=config.number_of_files_to_focus,
        number_of_findings=config.number_of_findings,

        # lessons
        lessons_path=config.lessons_path,
        lessons_summarize_after=config.lessons_summarize_after,

        # llms
        llm_chats=LLMChats(),
    )

    with open("state.json", "w", encoding="utf-8") as f:
        f.write(state.model_dump_json(indent=4))

    run_config = RunnableConfig(
        configurable={"thread_id": str(uuid.uuid4())}
    )

    #exit()

    with SqliteSaver.from_conn_string("data/checkpoints.db") as memory:
        graph = builder.compile(checkpointer=memory)

        current_iteration = 0
        for chunk in graph.stream(state, config=run_config):
            node_name = next(iter(chunk))
            node_state = chunk[node_name]

            if isinstance(node_state, dict):
                raw_iter = node_state.get("iteration")
            else:
                raw_iter = getattr(node_state, "iteration", None)

            if raw_iter is not None and raw_iter > 0:
                current_iteration = raw_iter

            if on_node:
                on_node(node_name, current_iteration)

        # ← estado final completo, não o último chunk
        final_snapshot = graph.get_state(run_config)
        result = final_snapshot.values

    final_state = QAState(**result)
    save_run(state=final_state)
    return result.get("report"), result.get("history", [])


if __name__ == "__main__":
    app = builder.compile()
    print(app.get_graph().draw_mermaid())