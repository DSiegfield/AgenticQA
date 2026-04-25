import os
from pathlib import Path
from typing import Optional, List, Dict, Literal, Annotated

from langchain_core.messages import BaseMessage, AIMessage
from pydantic import BaseModel, Field, ConfigDict, model_validator

from llm import LLMChats
from models.codebase_context import CodebaseContext
from models.models import Agents, SandboxResult, HistoryRecord, IterationMidHistory
from models.responses import RefactorPlan
from langgraph.graph.message import add_messages


class QAState(BaseModel):
    model_config = ConfigDict(ignored_types=(property,))
    user_input: Optional[str] = None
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
    agents: Agents = Field(default_factory=Agents, exclude=True)

    # tests
    test_attempts: int = Field(default=0, exclude=True)
    tests: Optional[str] = Field(default=None, exclude=True)
    test_results: Optional[str] = Field(default=None, exclude=True)
    errors: Optional[str] = Field(default=None, exclude=True)

    # iterations
    iteration: int = Field(default=0, exclude=True)
    max_iterations: int =  Field(default=int(os.getenv("MAX_ITERATIONS", 2)))
    current_mid_history: Optional[IterationMidHistory] = Field(default=None, exclude=True)
    history: List[HistoryRecord] = Field(default_factory=list, exclude=True)

    # Current Data
    target_files: Optional[List[str]] = Field(default=None, exclude=True)
    iteration_start_snapshot: Optional[dict[str, str]] = Field(default=None, exclude=True)
    current_diff: Optional[Dict[str, str]] = Field(default=None, exclude=True)
    current_sandbox_result: Optional[SandboxResult] = Field(default=None, exclude=True)
    current_robustness_score: Optional[int] = Field(default=None, exclude=True)
    current_refactor_plan: Optional[RefactorPlan] = Field(default=None, exclude=True)
    current_refactor_actions: Optional[AIMessage] = Field(default=None, exclude=True)
    refactor_messages: Annotated[list[BaseMessage], add_messages] = Field(default_factory=list, exclude=True)
    report: Optional[str] = Field(default=None, exclude=True)
    status: Literal["ON GOING", "MAX ITERATIONS REACHED", "PASSED"] = Field(default="ON GOING", exclude=True)

    @property
    def format_context(self):
        return self.code.format_for_local_llm() if self.is_llm_local else self.code.format_for_frontier_llm()
