from typing import Literal

TestModeType = Literal["INIT", "FIX", "HOLD", "EXPAND"]
EngineType = Literal["Docker", "Podman"]
StatusType = Literal["ON GOING", "MAX ITERATIONS REACHED", "PASSED"]
AnalysisLvLType = Literal["Full", "Lean"]
LLMProviderType = Literal["ollama", "deepseek", "openai"]
