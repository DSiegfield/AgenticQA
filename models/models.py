
from pydantic import BaseModel, Field
from typing import Dict, Optional

from models.arbitator import RefactorFeedback
from models.responses import RefactorPlan


# Graph
class SandboxResult(BaseModel):
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    return_code: int
    tests_passed: int
    tests_failed: int
    tests_error: int
    duration_seconds: float
    failures_summary: Optional[str] = None
    errors_summary: Optional[str] = None


class AgentMemory(BaseModel):
    iteration: int
    memory: Dict  # 👈 guarda serializado


class Agent(BaseModel):
    current_output: Optional[Dict] = None
    memory_outputs: list[AgentMemory] = Field(default_factory=list)

    def retrieve_memories(self) -> str:
        if not self.memory_outputs:
            return "No previous findings"

        return "\n\n".join(
            f"[Iteration {m.iteration}]\n{m.memory}"
            for m in self.memory_outputs
        )

    def get_memory_from_iteration(self, iteration: int) -> Optional[Dict]:
        return next(
            (m.memory for m in self.memory_outputs if m.iteration == iteration),
            None
        )

class Agents(BaseModel):
    code_analysis: Agent = Field(default_factory=Agent)
    edge_cases: Agent = Field(default_factory=Agent)
    security_probe: Agent = Field(default_factory=Agent)
    chaos: Agent = Field(default_factory=Agent)

class IterationMidHistory(BaseModel):
    """
    QA iteration BEFORE any refactors is applied.

    Contains only analysis + test execution results.
    """

    iteration: int = Field(
        ...,
        ge=0,
        description="Iteration index. Starts at 0 and increments by 1 each cycle."
    )

    # TODO Reduce information here
    sandbox_result: SandboxResult = Field(
        ...,
        description="Pytest execution result. Use this to understand failures, errors, and test outcomes."
    )

    refactor_feedback: Optional[RefactorFeedback] = Field(
        ...,
        description="Structured per-failure fix hints from the arbitrator. Null if arbitrator failed.",
    )

    robustness_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="System quality score. 0 = broken, 100 = stable. Used to decide if iteration should continue."
    )

    code_analyst: Dict = Field(
        ...,
        description="List of logic issues in the code. Focus on bugs, incorrect assumptions, and bad patterns."
    )

    edge_case: Dict = Field(
        ...,
        description="List of missing edge cases. Focus on boundary conditions and unusual inputs."
    )

    security: Dict = Field(
        ...,
        description="List of security issues. Focus on vulnerabilities like injection, auth bypass, unsafe data handling."
    )

    chaos: Dict = Field(
        ...,
        description="List of instability issues. Focus on concurrency, race conditions, and unpredictable behavior."
    )


class HistoryRecord(IterationMidHistory):
    """
    COMPLETE QA iteration.

    Includes:
    - analysis
    - test results
    - refactors decision
    - applied changes
    """

    refactor_plan: RefactorPlan = Field(
        ...,
        description="Planned fixes. Contains root cause, files to change, and intended solution."
    )

    # TODO Reduce information here
    diff: Dict[str, str] = Field(
        ...,
        description="Actual code changes. Key = file path, Value = unified diff. Use this to understand what changed."
    )