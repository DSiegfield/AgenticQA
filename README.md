# 🧪 Autonomous Adversarial QA System

## Overview

This project implements an **autonomous, multi-agent QA system** designed to analyze, test, and iteratively improve real-world codebases.

Unlike traditional CI pipelines, this system:

- **Generates adversarial tests**
- **Executes them in isolated environments**
- **Identifies root causes of failures**
- **Applies targeted refactors**
- **Tracks evolution across iterations**

The system operates as a **closed feedback loop**, continuously improving code robustness.

---

## 🧠 Core Concept

```text
Codebase → Analysis → Test Generation → Execution → Failure Detection → Refactor → Repeat
```

This loop is orchestrated via a **graph-based agent system**, where each node has a specialized responsibility.

---

## 🏗️ Architecture

### High-Level Flow

```text
prepare_workspace
    ↓
capture_snapshot
    ↓
QA Agents:
    code_analyst → edge_case → security_probe → chaos
    ↓
test_writer
    ↓
sandbox (pytest in container)
    ↓
arbitrator
    ↓
┌───────────────┬────────────────┐
│ needs fixing  │ success        │
↓               ↓
error_analyst   chronicler (END)
↓
build_focused_context
↓
refactor_plan
↓
refactor_execute (tool-based)
↓
track_diff
↓
finish_iteration
↓
(loop)
```

---

## 🤖 Agents

### 1. Code Analyst

Focus: **logic and correctness**

- Detects logical flaws
- Identifies incorrect assumptions
- Flags unsafe patterns

---

### 2. Edge Case Agent

Focus: **input boundaries**

- Missing validations
- Extreme values
- Empty/null scenarios

---

### 3. Security Probe

Focus: **vulnerabilities**

- Injection vectors
- Auth bypasses
- Unsafe data handling

---

### 4. Chaos Agent

Focus: **system stress**

- Concurrency issues
- Race conditions
- Unexpected state transitions

---

### 5. Test Writer

Focus: **adversarial test generation**

Constraints:

- Uses only allowed libraries (pytest, httpx, etc.)
- Must produce valid Python code
- Targets weaknesses identified by previous agents

---

### 6. Arbitrator

Focus: **quality scoring**

- Evaluates test results
- Assigns robustness score (0–100)
- Decides whether to continue iteration

---

### 7. Error Analyst

Focus: **root cause localization**

- Parses traceback
- Maps failures to files
- Outputs focused file list

---

### 8. Refactor Planner

Focus: **decision-making (no code)**

- Identifies root cause
- Defines minimal changes
- Produces structured plan (Pydantic)

---

### 9. Refactor Executor

Focus: **code modification**

- Uses tools:
  - `read_file`
  - `apply_patch`

- Applies full-file patches
- Must follow plan strictly

---

### 10. Chronicler

Focus: **final audit report**

- Tracks iteration evolution
- Documents vulnerabilities
- Produces structured QA report

---

## 🔁 Iteration Model

Each iteration produces a structured record:

```python
class HistoryRecord(BaseModel):
    iteration: int
    sandbox_result: SandboxResult
    diff: dict[str, str]
    robustness_score: int

    code_analyst: str
    edge_case: str
    security: str
    chaos: str
```

---

## 🐳 Sandbox Execution

Tests are executed in **isolated containers**:

### Features

- No network access
- Read-only filesystem
- CPU/memory limits
- Timeout protection

### Execution Flow

```text
workspace (bind mount)
    ↓
container
    ↓
pytest execution
    ↓
result parsing
```

---

## 📦 Dynamic Image Builder

Automatically builds container images based on project type.

### Supported

- Python (requirements.txt, pyproject.toml)
- Node (planned)

### Features

- Dependency detection
- Runtime version detection
- Hash-based caching
- Pre-installed test tooling

### Python Test Tooling

```text
pytest
pytest-asyncio
pytest-mock
pytest-cov
httpx
requests
freezegun
hypothesis
```

---

## 🧠 LLM Design

### Key Principles

- **Separation of planning and execution**
- **Structured outputs (Pydantic)**
- **Tool-based actions (no raw code output)**
- **Minimal, targeted changes**

---

## 🔒 Safety & Robustness

### 1. Syntax Guard (Critical)

Before running tests:

```text
test_writer → syntax_check → sandbox
```

Validation layers:

- `ast.parse`
- `compile()`

Prevents execution crashes due to syntax errors.

---

### 2. Controlled Environment

- Strict dependency control
- Known toolset for test generation
- Deterministic execution

---

### 3. Retry Logic

- Test generation retries (bounded)
- Refactor retries via plan-execute loop

---

## 📊 Diff Tracking

Each iteration captures:

```text
before snapshot vs after snapshot
```

Used for:

- Debugging agent behavior
- Chronicler reporting
- Regression detection

---

## 🧩 Graph Orchestration

Built using:

- LangGraph
- ToolNode for tool execution
- Conditional edges for routing
- Persistent state via SQLite

---

## 🚨 Known Challenges

### 1. Small LLM Limitations

- Syntax errors
- Incomplete reasoning
- Instruction drift

Mitigation:

- Structured prompts
- Syntax validation
- Smaller task scopes

---

### 2. Test Instability

- Invalid imports
- Wrong assumptions

Mitigation:

- Explicit tool constraints
- Pre-installed test libraries

---

### 3. Dependency Drift

Refactors may introduce new dependencies.

Mitigation:

- Rebuild image when dependency files change
- Hash-based invalidation

---

## 🚀 Future Improvements

- Dependency auto-detection from errors
- MCP-based debugging integration
- Multi-language support
- Smarter test minimization
- Parallel execution of agents
- Heuristic-based agent routing

---

## 💡 Vision

This system aims to become:

> **A fully autonomous QA engineer capable of stress-testing and improving any codebase without human intervention.**

---

## 🧠 TL;DR

- Multi-agent QA system
- Iterative improvement loop
- Containerized test execution
- Structured LLM orchestration
- Autonomous debugging and refactoring

---

## 📌 Status

> Experimental / Research-grade system
> Not production-ready (yet)

---

## 👨‍💻 Author Notes

This project explores the limits of:

- LLM-driven software engineering
- Autonomous debugging systems
- Adversarial QA pipelines

---

# Starting the Project

## Getting Started

With FrontEnd

```shell
streamlit run AgenticQA.py
```

With Lang

```shell
langgraph dev
```
