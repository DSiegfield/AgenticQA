from typing import Literal, List

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from models.responses import RefactorPlan
from state import QAState
from utils.workspace import read_file, apply_patch

REFACTOR_PLAN_PROMPT = """
You are a senior engineer fixing a real codebase.

Full Sandbox Result:
{sandbox}

History:
{history}

Focus files:
{focus_files}

Rules:
Be consistent with the schema descriptions.

No code
Be precise
Max 5 files
"""

REFACTOR_EXEC_PROMPT = """
You are implementing fixes in a real codebase.

Workspace path: {workspace}

Project structure:
{tree}

Current file contents:
{code}

Apply the following changes:
{instructions}

Rules:
- Call read_file first if you need to verify the current content of a file
- Call apply_patch with the workspace_path above to write changes
- File paths MUST match exactly the paths shown in the project structure above
- Send FULL file contents for every modified file — never partial
- Only modify files listed in the instructions
- Keep changes minimal — do not refactor unrelated code
- After ALL files have been patched, respond with a plain text summary of what was changed — do NOT call any more tools
"""

def refactor_plan(state: QAState):
    """
    Step 1: Decide what to change (NO code)
    """
    structured_llm = state.llm_chats.refactor_llm.with_structured_output(RefactorPlan)

    _code_analyst = state.agents.code_analysis.retrieve_memory_from_iteration(state.iteration)
    _edge_case = state.agents.edge_cases.retrieve_memory_from_iteration(state.iteration)
    _security = state.agents.security_probe.retrieve_memory_from_iteration(state.iteration)
    _chaos = state.agents.chaos.retrieve_memory_from_iteration(state.iteration)

    response = structured_llm.invoke(
        REFACTOR_PLAN_PROMPT.format(
            sandbox=state.current_sandbox_result,
            history=state.current_mid_history,
            focus_files=state.target_files,
        )
    )

    return {
        "current_refactor_plan": response
    }

def refactor_execute(state: QAState):
    plan: RefactorPlan = state.current_refactor_plan
    if not plan or not plan.requires_patch:
        return {}

    refactor_llm_with_tools = state.llm_chats.refactor_llm.bind_tools(tools=[read_file, apply_patch])

    if not state.refactor_messages:
        instructions = "\n".join([
            f"{c.file_path}: {c.description}"
            for c in plan.changes
        ])
        initial_message = HumanMessage(content=REFACTOR_EXEC_PROMPT.format(
            workspace=str(state.workspace),
            tree=state.project_tree,
            code=state.format_context,
            instructions=instructions,
        ))
        messages = [initial_message]
    else:
        messages = state.refactor_messages  # already accumulated by add_messages

    response = refactor_llm_with_tools.invoke(messages)

    new_messages = ([initial_message] if not state.refactor_messages else []) + [response]

    return {
        "current_refactor_actions": response,  # ✅ full AIMessage
        "refactor_messages": new_messages,     # ✅ only new messages, add_messages appends
    }