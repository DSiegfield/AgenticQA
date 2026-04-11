import os
from pathlib import Path
from typing import Optional, List, Dict, Literal
from pydantic import BaseModel, Field, model_validator

from models.models import Agents, SandboxResult, HistoryRecord
from models.responses import RefactorPlan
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
    history: List[HistoryRecord] = Field(default_factory=list)

    # Current Data
    target_files: Optional[List[str]] = None
    iteration_start_snapshot: Optional[dict[str, str]] = None
    current_diff : Optional[Dict[str, str]] = None
    current_sandbox_result: Optional[SandboxResult] = None
    current_robustness_score: Optional[int] = None
    current_refactor_plan: Optional[RefactorPlan] = None

    report: Optional[str] = None
    status: Literal["ON GOING", "MAX ITERATIONS REACHED", "PASSED"] = "ON GOING"

    @model_validator(mode='after')
    def setup_workspace(self) -> 'QAState':
        if self.workspace is None:
            self.workspace = create_workspace(self.source_path)
        return self


