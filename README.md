# Sistema Autónomo de QA Adversarial

Um sistema multi-agente autónomo que analisa, testa e melhora iterativamente bases de código reais — sem intervenção humana.

Ao contrário das pipelines de CI tradicionais, este sistema gera testes adversariais, executa-os em contentores isolados, identifica as causas raiz das falhas, aplica refactorizações cirúrgicas e regista a evolução ao longo das iterações. Opera como um ciclo de feedback fechado, elevando continuamente a robustez do código.

---
> [!WARNING]
> **Estado actual da solução**
>
> - ✅ Funcional com **DeepSeek-v4-pro** (com fixes na configuração interna)
> - ✅ Funcional com modelos de **Ollama** treinados para código e tool calling
> - ❌ **OpenAI** tem problemas com tool calling — ainda não funcional
> - ⚠️ Apenas o modo de análise **`Lean`** está funcional neste momento
> - ⚠️ Para usar o LangSmith é necessário copiar o state.json, e o modelo e provider tem de estar configurados imperativamente no .env file.
> - 🔧 Existem ainda fixes pendentes a realizar
---

## Início Rápido

**Com o frontend Streamlit, tem settings que sobrescrevem as variáveis de ambiente:**
```shell
streamlit run AgenticQA.py
```

**Com o servidor de desenvolvimento LangGraph:**
```shell
langgraph dev
```

---

## Configuração

As variáveis de ambiente abaixo controlam o comportamento do sistema.

---

## 🐳 Execução e Sandbox

| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `ENGINE` | Motor de execução de contentores utilizado pelo sandbox (`Docker`, `Podman`). | `Podman` |
| `SANDBOX_IMAGE` | Imagem base usada para execução de testes e análises. | `arena-pytest` |
| `SANDBOX_TIMEOUT` | Tempo máximo de execução no sandbox (em segundos). | `60` |

---

## 📁 Directórios

| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `SOURCE_CODE_PATH` | Caminho do código-fonte do projecto. | `/home/projecto` |
| `WORK_SPACE_PATH` | Directório de trabalho temporário para execução e artefactos. | `/home/qa-workspace` |
| `LESSONS_PATH` | Directório onde estão armazenadas as lições ou datasets de aprendizagem. | `data/lessons` |

---

## ⚙️ Parâmetros de Execução

| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `MAX_ITERATIONS` | Número máximo de iterações do sistema. | `2` |
| `ROBUSTNESS_THRESHOLD` | Percentagem mínima de qualidade aceitável para aprovação. | `95` |
| `ANALYSIS_LVL` | Nível de profundidade da análise (`Lean`, `Full`). | `Lean` |
| `NUMBER_OF_FILES_TO_FOCUS` | Número de ficheiros prioritários para análise. | `3` |
| `NUMBER_OF_FINDINGS` | Número máximo de problemas reportados por execução. | `3` |

---

## 📚 Sistema de Aprendizagem

| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `LESSONS_SUMMARIZE_AFTER` | Número de lições após o qual é gerado um resumo automático. | `15` |
| `MAX_TEST_ATTEMPTS` | Número máximo de tentativas para execução de testes. | `5` |

---

## 🤖 Modelos de IA

| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `DEFAULT_LLM` | Modelo de linguagem padrão utilizado pelo sistema. | `deepseek-v4-pro` |
| `DEFAULT_PROVIDER` | Fornecedor do modelo de IA. | `deepseek` |

---

## 🔑 Chaves de API

> ⚠️ Estas chaves devem ser mantidas seguras e nunca expostas em repositórios públicos.

| Variável | Descrição |
|----------|-----------|
| `LANGSMITH_API_KEY` | Chave de API para rastreio e observabilidade de workflows LLM. |
| `DEEPSEEK_API_KEY` | Chave de API para acesso ao modelo DeepSeek. |
| `OPENAI_API_KEY` | Chave de API para acesso à API da OpenAI. |

---

## Conceito Central

```
Código → Análise → Geração de Testes → Execução → Detecção de Falhas → Refactorização → Repetir
```

Cada iteração produz um registo estruturado do que mudou, o que falhou e o que melhorou. O sistema para quando a pontuação de robustez excede o limiar configurado ou quando o limite de iterações é atingido.

---

## Arquitectura Central

```
prepare_workspace
    ↓
capture_snapshot
    ↓
code_analyst → edge_case → security_probe → chaos
    ↓
test_files_analyst
    ↓
build_test_context
    ↓
test_manager
    ↓
test_writer
    ↓
test_executor
    ↓
test_judge ──── precisa reescrita? ──→ lessons_summarizer ──→ test_manager
           ──── repetir teste?     ──→ test_manager
    ↓
arbitrator
    ↓
    ├── sucesso  → chronicler → FIM
    └── retry    → error_analyst
                        ↓ (ciclo de ferramentas: search_code / read_file)
                  error_analyst_tools → error_analyst
                        ↓
                  build_error_context
                        ↓
                  refactor_plan → refactor_execute
                        ↓ (ciclo de ferramentas: apply_patch / read_file)
                  refactor_tools → refactor_execute
                        ↓
                  track_diff → finish_iteration
                        ↓
                  ├── nova iteração   → prepare_workspace
                  └── saltar análise → skip_analysts → test_manager
```

---

## Agentes

### Analista de Código
Lê a base de código e identifica falhas lógicas, pressupostos incorrectos e padrões inseguros. O resultado alimenta o analista de ficheiros de teste e o planeador de refactorizações.

### Agente de Casos Extremos
Enumera condições limite de entrada: validações em falta, valores extremos, cenários de vazio e nulo.

### Sonda de Segurança
Pesquisa vectores de injecção, contornos de autenticação, vulnerabilidades IDOR e tratamento inseguro de dados.

### Agente de Caos
Foca-se em problemas de concorrência, condições de corrida e transições de estado inesperadas sob stress.

### Analista de Ficheiros de Teste
Consolida os resultados dos quatro agentes de análise e a árvore do projecto para seleccionar os ficheiros de maior risco. Alimenta directamente o construtor de contexto de testes.

### Construtor de Contexto de Testes
Usa os ficheiros seleccionados pelo analista de ficheiros de teste para construir o contexto focado entregue ao gestor de testes. É reutilizado como `build_error_context` após o analista de erros, com o mesmo nó a servir ambos os caminhos.

### Gestor de Testes
Orquestra o ciclo de escrita de testes. Distribui ficheiros individuais ao escritor de testes e regista a conclusão de toda a lista de alvos.

### Escritor de Testes
Gera um ficheiro pytest completo para cada ficheiro alvo individualmente. Lê o ficheiro fonte directamente — nunca recebe a base de código completa. Em caso de falha, recebe um diagnóstico de correcção cirúrgico e reescreve apenas o ficheiro com problemas.

### Juiz de Testes
Classifica as falhas do pytest como erros de implementação de testes (teste defeituoso) ou falhas genuínas do código. Quando detecta um teste defeituoso, extrai uma lição estruturada e persiste-a em disco para execuções futuras. Encaminha para `lessons_summarizer`, de volta para `test_manager`, ou para o `arbitrator`.

### Resumidor de Lições
Activado quando o registo de lições excede um limiar configurável. Agrupa padrões duplicados, soma frequências e comprime o registo sem perder lições distintas. Devolve o controlo ao `test_manager`.

### Árbitro
Pontua os resultados dos testes de 0 a 100, decide se a base de código melhorou o suficiente para parar e encaminha para o cronista ou para o analista de erros.

### Analista de Erros
Analisa tracebacks usando as ferramentas `search_code` e `read_file` (ciclo de ferramentas via `error_analyst_tools`), mapeia falhas para ficheiros fonte e produz uma lista focada de ficheiros para o planeador de refactorizações.

### Planeador de Refactorizações
Produz um plano estruturado e sem código (modelo Pydantic) listando quais os ficheiros a alterar e porquê. Máximo de 5 ficheiros por plano.

### Executor de Refactorizações
Lê apenas os ficheiros listados no plano e aplica patches completos via `apply_patch`. Opera em ciclo de ferramentas (`refactor_tools`) até que todos os patches sejam aplicados.

### Cronista
Produz o relatório final de QA estruturado: historial de iterações, evolução da robustez, vulnerabilidades encontradas e patches aplicados.

---

## Sistema de Aprendizagem

O sistema mantém uma base de conhecimento persistente de erros de escrita de testes em `data/lessons/`.

**Armazenamento:** dois ficheiros mantidos sincronizados — `lessons.json` (fonte de verdade, sempre interpretado) e `lessons.md` (legível por humanos, usado apenas como input LLM, nunca interpretado).

**Fluxo:**

```
test_judge detecta teste defeituoso
    → chama LLM com output estruturado → ExtractedLesson { pattern, mistake, fix }
    → carrega lessons.json → adiciona ou incrementa frequência se mesmo padrão
    → guarda lessons.json + lessons.md

router verifica len(lessons) >= SUMMARIZE_AFTER (padrão: 10)
    → sim → lessons_summarizer
              → chama LLM com output estruturado → SummarizedLog
              → agrupa duplicados, soma frequências
              → guarda registo comprimido
    → não → test_manager

test_writer carrega lessons.md em cada chamada
    → injeta como bloco "LIÇÕES DE EXECUÇÕES ANTERIORES" no prompt
    → aplica tanto à geração inicial como ao modo de correcção
```

As lições acumulam **entre execuções**. Um erro cometido na execução 1 é visível na execução 10. O LLM nunca interpreta markdown — output estruturado é usado em cada passo de escrita.

Exemplo de entrada de lição:
```
## [003] dependency_overrides string key
- Date: 2025-01-15  Seen: 4x
- Mistake: Passed a string to app.dependency_overrides instead of a function reference
- Fix: Use the actual function object as key: app.dependency_overrides[get_db] = override
```

---

## Geração de Testes

Os testes são gerados um ficheiro fonte de cada vez, evitando problemas de limite de tokens:

```
target_files = [auth.py, orders.py, services.py]

test_manager distribui → test_writer chamada 1 → lê auth.py     → escreve test_auth.py     (≤ 300 linhas)
test_manager distribui → test_writer chamada 2 → lê orders.py   → escreve test_orders.py   (≤ 300 linhas)
test_manager distribui → test_writer chamada 3 → lê services.py → escreve test_services.py (≤ 300 linhas)
    ↓
combinados numa única execução pytest → test_executor
```

O escritor de testes nunca recebe a base de código completa — apenas o ficheiro fonte que está a testar, juntamente com os sinais dos agentes e as lições.

---

## Execução em Sandbox

Os testes correm em contentores isolados sem acesso à rede, sistema de ficheiros só de leitura (excepto o bind mount do workspace), limites de CPU e memória, e um timeout configurável.

### Runtimes suportados
- Python (detecção automática de `requirements.txt` / `pyproject.toml`)
- Node (planeado)

### Ferramentas de teste pré-instaladas
```
pytest, pytest-asyncio, pytest-mock, pytest-cov
httpx, requests, freezegun, hypothesis
```

As imagens são construídas uma vez e cached por hash. A imagem é reconstruída automaticamente quando os ficheiros de dependências mudam.

---

## Modelo de Iteração

Cada iteração produz um registo estruturado:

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

Os diffs são calculados entre o snapshot tirado no início da iteração e o estado após a refactorização, dando uma visão precisa do que o sistema alterou e porquê.

Nas iterações seguintes, `finish_iteration` pode encaminhar para `skip_analysts` em vez de reiniciar a pipeline de análise completa, enviando o controlo directamente para `test_manager` quando uma re-análise completa não é necessária.

---

## Princípios de Design LLM

- Planeamento e execução estão separados — o planeador de refactorizações não produz código
- Outputs estruturados (Pydantic + `with_structured_output`) são usados sempre que o resultado precisa de ser interpretado
- O uso de ferramentas é intencionalmente delimitado — cada agente recebe apenas as ferramentas de que necessita (`error_analyst` recebe `search_code` + `read_file`; `refactor_execute` recebe `apply_patch` + `read_file`)
- As lições são injectadas como contexto, não como exemplos few-shot, para evitar inchaço do prompt

---

## Desafios Conhecidos

**Instabilidade dos testes.** O modelo por vezes produz imports inválidos ou padrões de fixtures incorrectos. Mitigado pelo ciclo juiz/lições e restrições rígidas no prompt.

**Expansão do âmbito da refactorização.** O executor pode modificar ficheiros fora do plano. Mitigado ao injectar apenas o conteúdo dos ficheiros planeados e ao remover chamadas especulativas a `read_file` do conjunto de ferramentas do executor.

**Limites de tokens.** Bases de código grandes causavam anteriormente ficheiros de teste truncados. Mitigado ao gerar um ficheiro por ficheiro fonte alvo, orquestrado através do `test_manager`.

**Deriva de dependências.** As refactorizações podem introduzir novos imports. Mitigado por invalidação de imagem baseada em hash e reconstrução automática quando os ficheiros de dependências mudam.

---

## Roadmap

- Detecção automática de dependências a partir de tracebacks de erros
- Execução paralela dos quatro agentes de análise
- Suporte multi-linguagem (Node, Go)
- Minimização inteligente de testes — remover testes que passam sempre
- Integração de debugging baseada em MCP
- Frontend com streaming
- RAG sobre documentação do projecto

---

## Estado

Experimental / nível de investigação. Ainda não está pronto para produção.