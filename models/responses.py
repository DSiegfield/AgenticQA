from typing import List, Literal
from pydantic import BaseModel, Field, field_validator


class FileChange(BaseModel):
    """
    Represents a single file modification planned by the refactor agent.
    """

    file_path: str = Field(
        description="Relative path to the file that should be modified or created (e.g., 'src/auth.py')"
    )

    change_type: Literal["modify", "create", "delete"] = Field(
        description="Type of change to apply: 'modify' for existing files, 'create' for new files, 'delete' to delete existing files"
    )

    description: str = Field(
        description="Detailed explanation of what will be changed in this file and why. No code, only intent. Explain WHAT changes, WHY it's needed, and WHICH part of the code is affected."
    )

class RefactorPlan(BaseModel):
    """
    High-level plan describing how to fix the codebase.
    """

    root_cause: str = Field(
        description="Precise explanation of the underlying issue causing the failures"
    )

    changes: List[FileChange] = Field(
        description="List of file-level changes required to fix the issue"
    )

    impact: str = Field(
        description="Expected impact of the changes (e.g., fixes bug, improves validation, prevents edge case)"
    )

    requires_patch: bool = Field(
        description="Whether actual code changes are required. False if no action is needed"
    )


class IterationReport(BaseModel):
    """
    Describes what happened during a single iteration of the QA loop.
    """

    iteration: int = Field(
        description="Iteration number (starting from 1)"
    )

    errors: str = Field(
        description="Summary of test failures or errors observed in this iteration"
    )

    root_cause: str = Field(
        description="Underlying cause of the failures identified during this iteration"
    )

    planned_changes: List[str] = Field(
        description="List of intended changes before execution"
    )

    actual_changes: List[str] = Field(
        description="List of actual changes observed in the diff"
    )

    impact: str = Field(
        description="Effect of the changes (e.g., bug fixed, partial fix, regression)"
    )

    @field_validator("planned_changes", "actual_changes", mode="before")
    @classmethod
    def coerce_to_list(cls, v):
        if isinstance(v, str):
            return [v] if v.strip() else []
        return v


class Vulnerability(BaseModel):
    """
    Represents a discovered issue across the QA process.
    """

    id: str = Field(
        description="Unique identifier for the vulnerability"
    )

    category: str = Field(
        description="Category (e.g., validation, security, logic, edge-case)"
    )

    description: str = Field(
        description="Clear explanation of the issue"
    )

    iteration_found: int = Field(
        description="Iteration where the issue was first detected"
    )

    status: Literal["open", "fixed", "partial"] = Field(
        description="Current status of the issue"
    )


class ChroniclerReport(BaseModel):
    """
    Final structured audit report of the QA system.
    """

    final_status: Literal["PASSED", "FAILED", "MAX_ITERATIONS"] = Field(
        description="Overall outcome of the QA process"
    )

    total_iterations: int = Field(
        description="Total number of iterations executed"
    )

    key_risk_areas: List[str] = Field(
        description="Top 3 areas of risk in the codebase"
    )

    iteration_timeline: List[IterationReport] = Field(
        description="Detailed breakdown of each iteration"
    )

    vulnerabilities: List[Vulnerability] = Field(
        description="List of identified vulnerabilities"
    )

    failure_patterns: List[str] = Field(
        description="Recurring issues or systemic weaknesses"
    )

    recommendations: List[str] = Field(
        description="Actionable improvements based on findings"
    )
