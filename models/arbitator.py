from typing import Optional, Literal, List
from pydantic import BaseModel, Field


class FailingTestFix(BaseModel):
    test_name: str
    category: Literal["code", "edge_case", "security", "chaos"]
    what_is_wrong: str
    what_to_do: str
    source_file: str
    lines: Optional[str] = None


class RefactorFeedback(BaseModel):
    summary: str
    fixes: List[FailingTestFix]


class TestBreakdown(BaseModel):
    code: int
    edge_case: int
    security: int
    chaos: int


class ArbitratorResponse(BaseModel):
    #breakdown: TestBreakdown
    refactor_feedback: RefactorFeedback