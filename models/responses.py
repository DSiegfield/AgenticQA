from typing import List, Literal
from pydantic import BaseModel, Field, field_validator


from typing import List, Literal, Optional, Dict
from pydantic import BaseModel, Field, field_validator


class FileChange(BaseModel):
    file_path: str = Field(
        description="Relative path to the file (e.g., 'src/auth.py')"
    )
    change_type: Literal["modify", "create", "delete"] = Field(
        description="Type of change to apply"
    )
    description: str = Field(
        description="WHAT changes, WHY it's needed, WHICH part is affected. No code."
    )


class RefactorPlan(BaseModel):
    root_cause: str = Field(
        description="Precise explanation of the underlying issue"
    )
    changes: List[FileChange] = Field(
        description="List of file-level changes required"
    )
    impact: str = Field(
        description="Expected impact of the changes"
    )
    # requires_patch: bool = Field(
    #     description="Whether actual code changes are required"
    # )


# ─── Chronicler Models ────────────────────────────────────────────────────────

class IterationReport(BaseModel):
    """What happened during a single iteration."""

    iteration: int = Field(description="Iteration number (starting from 1)")
    errors: str = Field(description="Summary of test failures or errors")
    root_cause: str = Field(description="Underlying cause of the failures")
    planned_changes: List[str] = Field(description="Intended changes before execution")
    actual_changes: List[str] = Field(description="Actual changes observed in the diff")
    impact: str = Field(description="Effect of the changes: bug fixed, partial fix, regression, etc.")
    refactor_happened: bool = Field(description="Whether a refactors was actually executed in this iteration")

    @field_validator("planned_changes", "actual_changes", mode="before")
    @classmethod
    def coerce_to_list(cls, v):
        if isinstance(v, str):
            return [v] if v.strip() else []
        return v


class Vulnerability(BaseModel):
    """A discovered issue across the QA process."""

    id: str = Field(description="Unique identifier (e.g., VULN-001)")
    category: str = Field(description="Category: validation, security, logic, edge-case, etc.")
    description: str = Field(description="Clear explanation of the issue")
    affected_files: List[str] = Field(description="Files where the vulnerability was found")
    iteration_found: int = Field(description="Iteration where first detected")
    status: Literal["open", "fixed", "partial"] = Field(description="Current resolution status")


class ProblematicFile(BaseModel):
    """A file ranked by failure frequency and severity."""

    file_path: str = Field(description="Relative path to the file")
    failure_count: int = Field(description="Number of iterations where this file was involved in failures")
    severity: Literal["low", "medium", "high", "critical"] = Field(description="Overall severity of issues in this file")
    reasons: List[str] = Field(description="Main reasons this file is problematic")


class ConvergenceAnalysis(BaseModel):
    """Analysis of system improvement over iterations."""

    trend: Literal["improving", "stagnating", "regressing", "oscillating"] = Field(
        description="Overall trend of the system across iterations"
    )
    score_evolution: List[int] = Field(
        description="""
                Robustness score (0-100). 
                WEIGHTING: 80% weight on vulnerability resolution, 20% on test pass rate.
                If a test passes but a vulnerability was ignored, the score should stagnate or drop.
                The last iteration (verification only) should maintain the previous score unless tests fail.
                """
    )
    assessment: str = Field(
        description="Detailed explanation of convergence behavior"
    )


class RefactorEffectiveness(BaseModel):
    """Analysis of how effective the refactors were."""

    successful_fixes: List[str] = Field(description="Changes that resolved issues")
    ineffective_refactors: List[str] = Field(description="Changes that had no effect or were incomplete")
    over_engineering: List[str] = Field(description="Changes that were unnecessary or too complex")
    summary: str = Field(description="Overall assessment of refactors quality")


class FinalAssessment(BaseModel):
    """Overall system maturity and production readiness."""

    maturity: Literal["early", "unstable", "stabilizing", "robust"] = Field(
        description="Overall system maturity level"
    )
    production_ready: bool = Field(
        description="Whether the system is ready for production"
    )
    blockers: List[str] = Field(
        description="Key issues blocking production-grade quality"
    )
    summary: str = Field(
        description="Concise final verdict on the codebase"
    )


class ChroniclerReport(BaseModel):
    """Final structured audit report of the QA system."""

    final_status: Literal["PASSED", "FAILED", "MAX_ITERATIONS"] = Field(
        description="Overall outcome of the QA process"
    )
    total_iterations: int = Field(description="Total number of iterations executed")

    iteration_timeline: List[IterationReport] = Field(
        description="Chronological breakdown of each iteration"
    )
    vulnerabilities: List[Vulnerability] = Field(
        description="All identified vulnerabilities with status"
    )
    problematic_files: List[ProblematicFile] = Field(
        description="Top files ranked by failure frequency and severity"
    )
    convergence: ConvergenceAnalysis = Field(
        description="Analysis of system improvement over time"
    )
    refactor_effectiveness: Optional[RefactorEffectiveness] = Field(
        default=None,
        description="Analysis of refactors quality — None if no refactors happened"
    )
    systemic_weaknesses: List[str] = Field(
        description="Recurring patterns like missing validation, bad abstractions, poor error handling"
    )
    failure_patterns: List[str] = Field(
        description="Recurring failure signatures across iterations"
    )
    recommendations: List[str] = Field(
        description="Actionable improvements prioritized by impact"
    )
    final_assessment: FinalAssessment = Field(
        description="Overall maturity verdict and production readiness"
    )