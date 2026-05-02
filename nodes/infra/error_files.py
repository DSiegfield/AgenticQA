import tests
from state import QAState
from pydantic import BaseModel, Field
from typing import List


class ErrorAnalysisResponse(BaseModel):
    """List of files identified for correction based on error logs and project structure."""

    focused_files: List[str] = Field(
        description="A list of relative file paths that are most likely responsible for the failures and need modification."
    )

ERROR_ANALYSIS_PROMPT = """
You are a Debugging Specialist. 
Your job is to analyze error logs and the project structure to identify EXACTLY which files are responsible for the failures.

Always Ignore test_arena.py this is a testing file made from one test agent.

Available tools:
read_file: inspect a specific file
search_code: try to find a piece of code in the codebase

Project Structure:
{tree}

Error Logs/Traceback:
{errors}

Tess File:
{tests}

Your Task:
Identify the files that need to be modified to fix these errors. 
Output ONLY a comma-separated list of relative file paths (e.g., 'src/auth.py, models/user.py'). 
If no clear file is identified, point to the most likely entry point.
"""

def error_analyst(state: QAState):
    # 1. Prepara o contexto (Tree + Erros + Memória)
    prompt = ERROR_ANALYSIS_PROMPT.format(
        tree=state.project_tree,
        errors=state.current_sandbox_result.failures_summary,
        tests=state.tests
    )

    structured_llm = state.llm_chats.dev_llm.with_structured_output(ErrorAnalysisResponse)
    response = structured_llm.invoke(prompt)

    # 4. Retorno seguindo o seu padrão de State
    return {
        "target_files": response.focused_files,
    }