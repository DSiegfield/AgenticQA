import os
from typing import List
from pydantic import BaseModel, Field
from state import QAState

N_FILES = int(os.getenv("NUMBER_OF_FILES_TO_FOCUS",3))

class TestContextResponse(BaseModel):
    """Files most worth testing, ranked by risk based on code analysis and attack surface."""
    focused_files: List[str] = Field(
        description=(
            "prefer files with complex logic, external dependencies, security surface, "
            "or that were flagged by multiple analysis agents."
        )
    )


TEST_FILES_PROMPT = """
You are a senior QA engineer deciding where to focus testing effort.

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

Select up to {n_files} source files with the highest testing value.
Prioritise files that:
- Contain complex or branching business logic
- Were flagged by multiple agents above
- Handle external I/O, auth, or user input
- Are likely to break under edge cases or malicious input

If no clear file is identified, return the most likely entry point.
"""


def test_files_analyst(state: QAState) -> dict:
    """Select the highest-risk source files to focus test generation on."""
    prompt = TEST_FILES_PROMPT.format(
        code_analyst=state.agents.code_analysis.get_memory_from_iteration(state.iteration),
        edge_case=state.agents.edge_cases.get_memory_from_iteration(state.iteration),
        security=state.agents.security_probe.get_memory_from_iteration(state.iteration),
        chaos=state.agents.chaos.get_memory_from_iteration(state.iteration),
        project_tree=state.project_tree,
        n_files=N_FILES,
    )

    structured_llm = state.llm_chats.dev_llm.with_structured_output(TestContextResponse)
    response = structured_llm.invoke(prompt)

    return {"target_files": response.focused_files}