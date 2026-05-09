 Autonomous Adversarial QA System
 
An autonomous multi-agent system that analyses, tests, and iteratively improves real-world codebases — without human intervention.
 
Unlike traditional CI pipelines, this system generates adversarial tests, executes them in isolated containers, identifies root causes of failures, applies targeted refactors, and tracks the evolution across iterations. It operates as a closed feedback loop, continuously raising code robustness.
 
---
 
## Getting Started
 
**With the Streamlit frontend:**
```shell
streamlit run AgenticQA.py
```
 
**With LangGraph dev server:**
```shell
langgraph dev
```
 
---

## 📦 Configuração

As variáveis de ambiente abaixo controlam o comportamento do sistema.

---

## 🐳 Execução e Sandbox

| Variável | Descrição                                                                   | Exemplo |
|----------|-----------------------------------------------------------------------------|---------|
| `ENGINE` | Motor de execução de containers utilizado pelo sandbox(`Docker`, `Podman`). | `Podman` |
| `SANDBOX_IMAGE` | Imagem base usada para execução de testes e análises.                       | `arena-pytest` |
| `SANDBOX_TIMEOUT` | Tempo máximo de execução no sandbox (em segundos).                          | `60` |

---

## 📁 Diretórios

| Variável | Descrição | Exemplo |
|----------|----------|---------|
| `SOURCE_CODE_PATH` | Caminho do código-fonte do projeto. | `/home/projeto` |
| `WORK_SPACE_PATH` | Diretório de trabalho temporário para execução e artefactos. | `/home/qa-workspace` |
| `LESSONS_PATH` | Diretório onde estão armazenadas lições ou datasets de aprendizagem. | `data/lessons` |

---

## ⚙️ Parâmetros de Execução

| Variável | Descrição                                                 | Exemplo |
|----------|-----------------------------------------------------------|---------|
| `MAX_ITERATIONS` | Número máximo de iterações do sistema.                    | `2` |
| `ROBUSTNESS_THRESHOLD` | Percentagem mínima de qualidade aceitável para aprovação. | `95` |
| `ANALYSIS_LVL` | Nível de profundidade da análise (`Lean`, `Full`).        | `Lean` |
| `NUMBER_OF_FILES_TO_FOCUS` | Número de ficheiros prioritários para análise.            | `3` |
| `NUMBER_OF_FINDINGS` | Número máximo de problemas reportados por execução.       | `3` |

---

## 📚 Sistema de Aprendizagem

| Variável | Descrição | Exemplo |
|----------|----------|---------|
| `LESSONS_SUMMARIZE_AFTER` | Número de lições após o qual é gerado um resumo automático. | `15` |
| `MAX_TEST_ATTEMPTS` | Número máximo de tentativas para execução de testes. | `5` |

---

## 🤖 Modelos de IA

| Variável | Descrição | Exemplo |
|----------|----------|---------|
| `DEFAULT_LLM` | Modelo de linguagem padrão usado no sistema. | `deepseek-v4-pro` |
| `DEFAULT_PROVIDER` | Provider do modelo de IA. | `deepseek` |

---

## 🔑 API Keys

> ⚠️ Estas chaves devem ser mantidas seguras e nunca expostas em repositórios públicos.

| Variável | Descrição |
|----------|----------|
| `LANGSMITH_API_KEY` | API key para tracing e observabilidade de workflows LLM. |
| `DEEPSEEK_API_KEY` | API key para acesso ao modelo DeepSeek. |
| `OPENAI_API_KEY` | API key para acesso à OpenAI API. |
 
## Core Concept
 
```
Codebase → Analysis → Test Generation → Execution → Failure Detection → Refactor → Repeat
```
 
Each iteration produces a structured record of what changed, what broke, and what improved. The system stops when the robustness score exceeds the configured threshold or the iteration limit is reached.
 
---
 
## Core Architecture
 
```
prepare_workspace
    ↓
capture_snapshot
    ↓
code_analyst → edge_case → security_probe → chaos
    ↓
build_test_context
    ↓
test_writer (one file per target)
    ↓
test_executor
    ↓
test_judge ──── needs rewrite? ──→ lessons_summarizer → test_writer
    ↓
arbitrator
    ↓
    ├── success  → chronicler → END
    └── retry    → error_analyst
                        ↓
                  build_focused_context
                        ↓
                  refactor_plan → refactor_execute
                        ↓
                  track_diff → finish_iteration → (loop)
```
 
---
 
## Agents
 
### Code Analyst
Reads the codebase and identifies logical flaws, incorrect assumptions, and unsafe patterns. Output feeds into the test writer and refactor planner.
 
### Edge Case Agent
Enumerates input boundary conditions: missing validations, extreme values, empty and null scenarios.
 
### Security Probe
Searches for injection vectors, auth bypasses, IDOR vulnerabilities, and unsafe data handling.
 
### Chaos Agent
Targets concurrency issues, race conditions, and unexpected state transitions under stress.
 
### Test Context Builder
Uses the outputs of the four agents above and the project tree to select the 5 highest-risk source files to focus test generation on. Prioritises files flagged by multiple agents.
 
### Test Writer
Generates a complete pytest file for each target file individually. Reads the source file directly — never receives the full codebase. On failure, receives a targeted fix diagnosis and rewrites only the broken file.
 
### Test Judge
Classifies pytest failures as either test implementation errors (broken test) or genuine code failures. When it detects a broken test, it extracts a structured lesson and persists it to disk for future runs.
 
### Lessons Summarizer
Triggered when the lessons log exceeds a configurable threshold. Merges duplicate patterns, sums frequencies, and compresses the log without dropping distinct lessons.
 
### Arbitrator
Scores the test results from 0 to 100, decides whether the codebase has improved enough to stop, and routes to either the chronicler or the error analyst.
 
### Error Analyst
Parses tracebacks, maps failures to source files, and produces a focused file list for the refactor planner.
 
### Refactor Planner
Produces a structured, code-free plan (Pydantic model) listing which files to change and why. Max 5 files per plan.
 
### Refactor Executor
Reads only the files listed in the plan, then applies full-file patches via `apply_patch`. Does not use `read_file` speculatively.
 
### Chronicler
Produces the final structured QA report: iteration history, robustness evolution, vulnerabilities found, and patches applied.
 
---
 
## Learning System
 
The system maintains a persistent knowledge base of test-writing mistakes at `data/lessons/`.
 
**Storage:** two files kept in sync — `lessons.json` (source of truth, always parsed) and `lessons.md` (human-readable, only used as LLM input, never parsed).
 
**Flow:**
 
```
test_judge detects broken test
    → calls LLM with structured output → ExtractedLesson { pattern, mistake, fix }
    → loads lessons.json → adds or increments frequency if same pattern
    → saves lessons.json + lessons.md
 
router checks len(lessons) >= SUMMARIZE_AFTER (default: 10)
    → yes → lessons_summarizer
              → calls LLM with structured output → SummarizedLog
              → merges duplicates, sums frequencies
              → saves compressed log
    → no  → test_writer
 
test_writer loads lessons.md on every call
    → injects as "LESSONS FROM PAST RUNS" block into prompt
    → applies to both fresh generation and fix mode
```
 
Lessons accumulate **across runs**. A mistake made on run 1 is visible on run 10. The LLM never parses markdown — structured output is used at every write step.
 
Example lesson entry:
```
## [003] dependency_overrides string key
- Date: 2025-01-15  Seen: 4x
- Mistake: Passed a string to app.dependency_overrides instead of a function reference
- Fix: Use the actual function object as key: app.dependency_overrides[get_db] = override
```
 
---
 
## Test Generation
 
Tests are generated one source file at a time, avoiding token limit issues:
 
```
target_files = [auth.py, orders.py, services.py]
 
test_writer call 1 → reads auth.py     → writes test_auth.py     (≤ 300 lines)
test_writer call 2 → reads orders.py   → writes test_orders.py   (≤ 300 lines)
test_writer call 3 → reads services.py → writes test_services.py (≤ 300 lines)
    ↓
combined into single pytest file → test_executor
```
 
The test writer never receives the full codebase — only the source file it is currently testing plus the agent signals and lessons.
 
---
 
## Sandbox Execution
 
Tests run in isolated containers with no network access, a read-only filesystem (except the workspace bind mount), CPU and memory limits, and a configurable timeout.
 
### Supported runtimes
- Python (auto-detects `requirements.txt` / `pyproject.toml`)
- Node (planned)
### Pre-installed test tooling
```
pytest, pytest-asyncio, pytest-mock, pytest-cov
httpx, requests, freezegun, hypothesis
```
 
Images are built once and cached by hash. The image is rebuilt automatically when dependency files change.
 
---
 
## Iteration Model
 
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
 
Diffs are computed between the snapshot taken at the start of the iteration and the state after refactoring, giving a precise view of what the system changed and why.
 
---
 
## LLM Design Principles
 
- Planning and execution are separated — the refactor planner produces no code
- Structured outputs (Pydantic + `with_structured_output`) are used wherever the result needs to be parsed
- Tool use is intentionally limited — agents only receive the tools they need
- Lessons are injected as context, not as few-shot examples, to avoid prompt bloat
---
 
## Known Challenges
 
**Test instability.** The model sometimes produces invalid imports or wrong fixture patterns. Mitigated by the judge/lessons loop and strict prompt constraints.
 
**Refactor scope creep.** The executor can modify files outside the plan. Mitigated by injecting only the planned files' contents and removing `read_file` from the executor's toolset.
 
**Token limits.** Large codebases previously caused truncated test files. Mitigated by generating one file per target source file.
 
**Dependency drift.** Refactors may introduce new imports. Mitigated by hash-based image invalidation and rebuild on dependency file changes.
 
---
 
## Roadmap
 
- Dependency auto-detection from error tracebacks
- Parallel execution of the four analysis agents
- Multi-language support (Node, Go)
- Smarter test minimisation — remove tests that always pass
- MCP-based debugging integration
- Streaming frontend
- RAG over project documentation
---
 
## Status
 
Experimental / research-grade. Not production-ready yet.