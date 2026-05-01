from typing import List
from pydantic import BaseModel, Field
from state import QAState


class TestContextResponse(BaseModel):
    """Files most worth testing, ranked by risk based on code analysis and attack surface."""
    focused_files: List[str] = Field(
        description=(
            "Up to 5 relative file paths ordered by testing priority — "
            "prefer files with complex logic, external dependencies, security surface, "
            "or that were flagged by multiple analysis agents."
        )
    )


TEST_FILES_PROMPT = """
You are a senior QA engineer deciding where to focus testing effort.

Available tools:
read_file: inspect a specific file
search_code: try to find a piece of code in the codebase

You have the following analysis of the codebase:

Code Analysis:
{code_analyst}

Edge Cases:
{edge_case}

Security Probe:
{security}

Chaos Inputs:
{chaos}

Project tree:
{project_tree}

Select up to 5 source files that have the highest testing value.
Prioritise files that:
- Contain complex or branching business logic
- Were flagged by multiple agents above
- Handle external I/O, auth, or user input
- Are likely to break under edge cases or malicious input

Your Task:
Identify the files that need to be modified to tested. 
Output ONLY a comma-separated list of relative file paths (e.g., 'src/auth.py, models/user.py'). 
If no clear file is identified, point to the most likely entry point.
"""


def test_files_analyst(state: QAState) -> dict:
    """Select the highest-risk source files to focus test generation on."""
    prompt = TEST_FILES_PROMPT.format(
        code_analyst=state.agents.code_analysis.retrieve_memory_from_iteration(state.iteration),
        edge_case=state.agents.edge_cases.retrieve_memory_from_iteration(state.iteration),
        security=state.agents.security_probe.retrieve_memory_from_iteration(state.iteration),
        chaos=state.agents.chaos.retrieve_memory_from_iteration(state.iteration),
        project_tree=state.project_tree,
    )

    structured_llm = state.llm_chats.dev_llm.with_structured_output(TestContextResponse)
    response = structured_llm.invoke(prompt)

    return {"target_files": response.focused_files}