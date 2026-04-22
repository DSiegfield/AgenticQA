
from pydantic import BaseModel, Field
from typing import Optional

from models.responses import RefactorPlan


# Graph
class SandboxResult(BaseModel):
    stdout: str
    stderr: str
    return_code: int
    tests_passed: int
    tests_failed: int
    tests_error: int
    duration_seconds: float
    failures_summary: Optional[str] = None


class AgentMemory(BaseModel):
    interation: int
    memory: str

    def retrieve_memory(self):
    #     return f"Memory #{self.interation} : {self.memory}"
        return self.memory


class Agent(BaseModel):
    current_output: Optional[str] = None
    memory_outputs: list[AgentMemory] = Field(default_factory=list)

    def retrieve_memories(self) -> str:
        if not len(self.memory_outputs): return "No memory outputs"
        memories = ""
        for memory in self.memory_outputs:
            memories += f" | {memory.retrieve_memory()}"
        return memories

    def retrieve_memory_from_iteration(self, iteration: int) -> str:

        memory_item = next(
            (m for m in self.memory_outputs if m.interation == iteration),
            None
        )

        if memory_item: return memory_item.retrieve_memory()
        return f"No memory found for iteration {iteration}"



class Agents(BaseModel):
    code_analysis: Agent = Field(default_factory=Agent)
    edge_cases: Agent = Field(default_factory=Agent)
    security_probe: Agent = Field(default_factory=Agent)
    chaos: Agent = Field(default_factory=Agent)

class IterationMidHistory(BaseModel):

    robustness_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Score assigned by the Arbitrator agent evaluating overall system robustness after this iteration (0 = broken, 100 = fully stable)"
    )

    sandbox_result: SandboxResult = Field(
        ...,
        description="Execution results from the sandbox environment, including test outcomes, errors, and failure summaries"
    )

    code_analyst: str = Field(
        ...,
        description="Static analysis of the codebase highlighting structural issues, bad patterns, or potential logic flaws"
    )

    edge_case: str = Field(
        ...,
        description="Findings related to edge cases, unusual inputs, and boundary conditions that may break the system"
    )

    security: str = Field(
        ...,
        description="Security analysis identifying vulnerabilities such as injection risks, unsafe operations, or missing validations"
    )

    chaos: str = Field(
        ...,
        description="Results from chaos testing, including system behavior under stress, unexpected inputs, or unstable conditions"
    )

    iteration: str = Field(
        "Iteration ",
        description="Everything was OK, no need for refactoring, just report"
    )


class HistoryRecord(BaseModel):
    """
    Represents a complete record of a single QA iteration,
    including test results, analysis outputs, code changes, and scoring.
    """

    iteration: int = Field(
        ...,
        ge=0,
        description="Sequential iteration number of the QA loop (starting from 0 or 1 depending on system design)"
    )

    sandbox_result: SandboxResult = Field(
        ...,
        description="Execution results from the sandbox environment, including test outcomes, errors, and failure summaries"
    )

    refactor_plan: RefactorPlan = Field(
        ...,
        description="Structured plan describing intended code changes, including root cause, affected files, and expected impact"
    )

    diff: dict[str, str] = Field(
        ...,
        description="File-level unified diffs representing the exact code changes applied during this iteration (before vs after refactor)"
    )

    robustness_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Score assigned by the Arbitrator agent evaluating overall system robustness after this iteration (0 = broken, 100 = fully stable)"
    )

    code_analyst: str = Field(
        ...,
        description="Static analysis of the codebase highlighting structural issues, bad patterns, or potential logic flaws"
    )

    edge_case: str = Field(
        ...,
        description="Findings related to edge cases, unusual inputs, and boundary conditions that may break the system"
    )

    security: str = Field(
        ...,
        description="Security analysis identifying vulnerabilities such as injection risks, unsafe operations, or missing validations"
    )

    chaos: str = Field(
        ...,
        description="Results from chaos testing, including system behavior under stress, unexpected inputs, or unstable conditions"
    )
