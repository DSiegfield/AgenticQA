from typing import Optional, Literal, List
from pydantic import BaseModel, Field, model_validator


class FailingTestFix(BaseModel):
    test_name: str
    category: Optional[Literal["code", "edge_case", "security", "chaos"]] = None
    what_is_wrong: Optional[str] = None
    what_to_do: Optional[str] = None
    source_file: str = "unknown"
    lines: Optional[str] = None


class RefactorFeedback(BaseModel):
    summary: str
    fixes: List[FailingTestFix]

    @model_validator(mode="after")
    def filter_incomplete_fixes(self):
        """Drop fixes where the LLM couldn't populate required fields (e.g. errored tests)."""
        self.fixes = [
            f for f in self.fixes
            if f.category and f.what_is_wrong and f.what_to_do
        ]
        return self


class TestBreakdown(BaseModel):
    code: int
    edge_case: int
    security: int
    chaos: int


class ArbitratorResponse(BaseModel):
    # breakdown: TestBreakdown
    refactor_feedback: RefactorFeedback
