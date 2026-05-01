import os
from pathlib import Path
from typing import Optional, List, Dict, Literal, Annotated, Union

from langchain_core.messages import BaseMessage, AIMessage
from pydantic import BaseModel, Field, ConfigDict, model_validator

from llm import LLMChats
from models.codebase_context import CodebaseContext
from models.models import Agents, SandboxResult, HistoryRecord, IterationMidHistory
from models.responses import ChroniclerReport, RefactorPlan
from langgraph.graph.message import add_messages

from models.test_learning import Lesson, load_lessons


def merge_agents(old: Agents, new: dict) -> Agents:
    merged = old.model_dump()
    merged.update(new)
    return Agents.model_validate(merged)


class QAState(BaseModel):
    model_config = ConfigDict(ignored_types=(property,))
    # user_input: Optional[str] = None
    is_llm_local: Optional[bool] = False
    robustness_threshold : float = int(os.getenv("ROBUSTNESS_THRESHOLD", 95))

    # workspace
    code: CodebaseContext = Field(default_factory=CodebaseContext, exclude=True)
    project_tree: Optional[str] = None
    source_path: Optional[Path] = None
    workspace: Optional[Path] = None

    # container
    engine: Optional[Literal["Docker", "Podman"]] = None
    container_timeout: Optional[int] = None
    image: Optional[str] = None

    # llms
    llm_chats: Optional[LLMChats] = Field(default=None)

    # agentes
    agents: Annotated[Agents, merge_agents] = Field(default_factory=Agents, exclude=True)

    # tests
    test_lessons: list[Lesson] = Field(default_factory=lambda: load_lessons().lessons, exclude=True)
    test_attempts: int = Field(default=0, exclude=True)
    tests: Optional[str] = Field(default=None, exclude=True)
    test_results: Optional[str] = Field(default=None, exclude=True)
    errors: Optional[str] = Field(default=None, exclude=True)
    # current_test_message: Optional[AIMessage] = Field(default=None, exclude=True)
    # test_messages: Annotated[list[BaseMessage], add_messages] = Field(default_factory=list, exclude=True)

    # iterations
    iteration: int = Field(default=0, exclude=True)
    max_iterations: int =  Field(default=int(os.getenv("MAX_ITERATIONS", 2)))
    current_mid_history: Optional[IterationMidHistory] = Field(default=None, exclude=True)
    history: List[Union[IterationMidHistory, HistoryRecord]] = Field(
        default_factory=list,
        exclude=True,
        description="Chronological list of iteration outcomes, including both partial (no refactor) and full (with refactor) records"
    )

    # Current Data
    target_files: Optional[List[str]] = Field(default=None, exclude=True)
    iteration_start_snapshot: Optional[dict[str, str]] = Field(default=None, exclude=True)
    current_diff: Optional[Dict[str, str]] = Field(default=None, exclude=True)
    current_sandbox_result: Optional[SandboxResult] = Field(default=None, exclude=True)
    current_robustness_score: Optional[int] = Field(default=None, exclude=True)
    current_refactor_plan: Optional[RefactorPlan] = Field(default=None, exclude=True)
    current_refactor_actions: Optional[AIMessage] = Field(default=None, exclude=True)
    refactor_messages: Annotated[list[BaseMessage], add_messages] = Field(default_factory=list, exclude=True)
    report: Optional[ChroniclerReport] = Field(default=None, exclude=True)
    status: Literal["ON GOING", "MAX ITERATIONS REACHED", "PASSED"] = Field(default="ON GOING", exclude=True)

    @property
    def format_context(self):
        return self.code.format_for_local_llm() if self.is_llm_local else self.code.format_for_frontier_llm()
