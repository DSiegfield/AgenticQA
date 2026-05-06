import os
from pathlib import Path
from typing import Optional, List, Dict, Annotated, Union

from langchain_core.messages import BaseMessage, AIMessage
from pydantic import BaseModel, Field, ConfigDict

from llm import LLMChats
from models.codebase_context import CodebaseContext
from models.models import Agents, SandboxResult, HistoryRecord, IterationMidHistory
from models.responses import ChroniclerReport, RefactorPlan
from langgraph.graph.message import add_messages

from models.test_learning import Lesson, load_lessons
from utils.types import TestModeType, StatusType, EngineType, AnalysisLvLType


def merge_agents(old: Agents, new: dict) -> Agents:
    merged = old.model_dump()
    merged.update(new)
    return Agents.model_validate(merged)

def add_messages_with_reasoning(left: list[BaseMessage], right: list[BaseMessage]) -> list[BaseMessage]:
    merged = add_messages(left, right)
    # Restaura reasoning_content que o add_messages possa ter perdido
    right_by_id = {m.id: m for m in right if hasattr(m, "id") and m.id}
    result = []
    for msg in merged:
        original = right_by_id.get(getattr(msg, "id", None))
        if (
            original
            and isinstance(original, AIMessage)
            and "reasoning_content" in original.additional_kwargs
            and "reasoning_content" not in msg.additional_kwargs
        ):
            msg = AIMessage(
                content=msg.content,
                additional_kwargs={**msg.additional_kwargs, "reasoning_content": original.additional_kwargs["reasoning_content"]},
                tool_calls=msg.tool_calls,
                id=msg.id,
            )
        result.append(msg)
    return result


class QAState(BaseModel):
    model_config = ConfigDict(ignored_types=(property,))
    is_llm_local: Optional[bool] = False
    robustness_threshold : float = int(os.getenv("ROBUSTNESS_THRESHOLD", 95))

    # analysis
    analysis_lvl: AnalysisLvLType = Field(default=os.getenv("ANALYSIS_LVL", "Lean"))
    number_of_files_to_focus: int = Field(default=int(os.getenv("NUMBER_OF_FILES_TO_FOCUS", 3)))
    number_of_findings: int = Field(default=int(os.getenv("NUMBER_OF_FINDINGS", 3)))

    # workspace
    code: CodebaseContext = Field(default_factory=CodebaseContext)
    project_tree: Optional[str] = None
    source_path: Optional[Path] = None
    workspace: Optional[Path] = None

    # container
    engine: Optional[EngineType] = None
    container_timeout: Optional[int] = None
    image: Optional[str] = None

    # llms
    llm_chats: Optional[LLMChats] = Field(default=None)

    # agentes
    agents: Annotated[Agents, merge_agents] = Field(default_factory=Agents)

    # tests
    test_mode: Optional[TestModeType] = Field(default=None)
    test_attempts: int = Field(default=0)
    tests: Optional[str] = Field(default=None)
    test_results: Optional[str] = Field(default=None)
    errors: Optional[str] = Field(default=None)
    previous_diagnoses: List[str] = Field(default_factory=list)
    max_test_attempts: int = Field(default=int(os.getenv("MAX_TEST_ATTEMPTS", 5)))

    # lessons
    lessons_path: str = Field(default=os.getenv("LESSONS_PATH", "data/lessons"))
    lessons_summarize_after: int = Field(default=int(os.getenv("LESSONS_SUMMARIZE_AFTER", 15)))
    test_lessons: list[Lesson] = Field(default_factory=lambda: load_lessons().lessons)

    # iterations
    iteration: int = Field(default=0)
    max_iterations: int = Field(default=int(os.getenv("MAX_ITERATIONS", 2)))
    current_mid_history: Optional[IterationMidHistory] = Field(default=None)
    history: List[Union[IterationMidHistory, HistoryRecord]] = Field(
        default_factory=list,
        description="Chronological list of iteration outcomes, including both partial (no refactors) and full (with refactors) records"
    )

    # Current Data
    target_files: Optional[List[str]] = Field(default=None)
    iteration_start_snapshot: Optional[dict[str, str]] = Field(default=None)
    current_diff: Optional[Dict[str, str]] = Field(default=None)
    current_sandbox_result: Optional[SandboxResult] = Field(default=None)
    current_robustness_score: Optional[int] = Field(default=None)
    current_refactor_plan: Optional[RefactorPlan] = Field(default=None)
    current_refactor_actions: Optional[AIMessage] = Field(default=None)
    refactor_messages: Annotated[list[BaseMessage], add_messages] = Field(default_factory=list)
    report: Optional[ChroniclerReport] = Field(default=None)
    status: StatusType = Field(default="ON GOING")

    @property
    def format_context(self):
        return self.code.format_for_local_llm() if self.is_llm_local else self.code.format_for_frontier_llm()