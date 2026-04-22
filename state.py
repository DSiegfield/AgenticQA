import os
from pathlib import Path
from typing import Optional, List, Dict, Literal

from pydantic import BaseModel, Field

from llm import OllamaChats
from models.models import Agents, SandboxResult, HistoryRecord, IterationMidHistory
from models.responses import RefactorPlan


class QAState(BaseModel):
    user_input: Optional[str] = None

    # workspace
    code: Optional[str] = None
    project_tree: Optional[str] = None
    source_path: Optional[Path] = None
    workspace: Optional[Path] = None

    # container
    engine: Optional[Literal["Docker", "Podman"]] = None
    container_timeout: Optional[int] = None
    image: Optional[str] = None

    # llms
    ollama_chats: Optional[OllamaChats] = None

    # agentes
    agents: Agents = Field(default_factory=Agents)

    # tests
    test_attempts: int = 0
    tests: Optional[str] = None
    test_results: Optional[str] = None
    errors: Optional[str] = None

    # iterations
    iteration: int = 0
    max_iterations: int = int(os.getenv("MAX_ITERATIONS", 5))
    current_mid_history: Optional[IterationMidHistory] = None
    history: List[HistoryRecord] = Field(default_factory=list)

    # Current Data
    target_files: Optional[List[str]] = None
    iteration_start_snapshot: Optional[dict[str, str]] = None
    current_diff: Optional[Dict[str, str]] = None
    current_sandbox_result: Optional[SandboxResult] = None
    current_robustness_score: Optional[int] = None
    current_refactor_plan: Optional[RefactorPlan] = None
    current_refactor_actions : Optional[str] = None
    report: Optional[str] = None
    status: Literal["ON GOING", "MAX ITERATIONS REACHED", "PASSED"] = "ON GOING"