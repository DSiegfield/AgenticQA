import os
from pathlib import Path
from typing import Optional, List, Dict, Literal
from pydantic import BaseModel, Field, model_validator
from models.models import Agents, IterationRecord, SandboxResult
from utils.workspace import create_workspace


class QAState(BaseModel):
    user_input: Optional[str] = None

    # workspace
    code: Optional[str] = None
    project_tree: Optional[str] = None
    source_path: Path = Field(..., description="Target project directory")
    workspace : Path = Path(os.getenv("PROJECT_ROOT", ""))

    if not workspace: raise Exception("No workspace provided")

    # agentes
    agents : Agents = Field(default_factory=Agents)

    # tests
    tests: Optional[str] = None
    test_results: Optional[str] = None
    errors: Optional[str] = None

    # iterations
    iteration: int = 0
    max_iterations: int = int(os.getenv("MAX_ITERATIONS", 5))
    iteration_records: list[IterationRecord] = Field(default_factory=list)
    current_record : Optional[IterationRecord] = None
    target_files: Optional[list[str]] = None

    report: Optional[str] = None
    history: List[Dict] = Field(default_factory=list)
    status: Literal["ON GOING", "MAX ITERATIONS REACHED", "PASSED"] = "ON GOING"

    @model_validator(mode='after')
    def setup_workspace(self) -> 'QAState':
        if self.workspace is None:
            self.workspace = create_workspace(self.source_path)
        return self


def finish_iteration(state: QAState, result: SandboxResult, score: int):

    record = IterationRecord(
        iteration = state.iteration,
        sandbox_result=result,
        robustness_score=score
    )

    return {
        "iterations": state.iteration + 1,
        "iteration_records": state.iteration_records + [record],
        "current_record": record,
    }
