# PyBuild AI

PyBuild AI is a modular, AI-powered Python development assistant designed to turn natural-language programming requirements into validated, well-tested Python code.

> **Current Status: Milestone 4 — Code Generator**
> Milestones 1 (Project Foundation), 2A (LLM Provider Architecture), 2B (Ollama Local LLM Integration), 3 (`RequirementAnalyzer`), and 4 (`CodeGenerator` for generating Python source code from a `RequirementAnalysis`) are implemented. Code explanation, full AST validation, test generation, RAG, orchestration, and code execution remain planned.

---

## Project Objective

PyBuild AI is designed to accept natural-language programming requirements and progressively support:

1. Analyzing user requirements.
2. Creating an implementation plan.
3. Retrieving relevant Python programming knowledge.
4. Generating Python code using an LLM.
5. Explaining generated code.
6. Validating code using Python's AST.
7. Generating test cases.
8. Supporting safe, isolated code execution.

---

## Architecture & Project Structure

```text
pybuild-ai/
├── app/
│   ├── __init__.py          # Application entry-point package
│   └── main.py              # CLI startup, logging setup, directory initialization
├── src/
│   └── pybuild/
│       ├── __init__.py      # Top-level package exports and version
│       ├── core/
│       │   ├── __init__.py  # Core package exports
│       │   ├── config.py    # Environment & .env configuration loader + validation
│       │   └── exceptions.py# Base PyBuildError, ConfigurationError, LLM & agent exceptions
│       ├── llm/
│       │   ├── __init__.py        # Public LLM abstraction exports
│       │   ├── models.py          # Provider-neutral Message and LLMResponse models
│       │   ├── base.py            # Abstract LLMProvider interface (ABC)
│       │   ├── mock_provider.py   # Deterministic offline MockLLMProvider
│       │   ├── ollama_provider.py # Local Ollama HTTP provider (/api/chat)
│       │   └── provider.py        # Settings-driven create_llm_provider() factory
│       ├── agents/
│       │   ├── __init__.py             # Public agent exports
│       │   ├── models.py               # RequirementAnalysis and CodeGenerationResult models
│       │   ├── prompts.py              # Requirement analysis system prompt & message builders
│       │   ├── parsers.py              # Strict JSON parser & schema validator
│       │   ├── requirement_analyzer.py # RequirementAnalyzer agent (LLMProvider-injected)
│       │   ├── code_prompts.py         # Code-generation system prompt & message builders
│       │   ├── code_parser.py          # Strict code extraction & AST syntax check
│       │   └── code_generator.py       # CodeGenerator agent (LLMProvider-injected)
│       ├── knowledge/
│       │   └── __init__.py  # Placeholder for future Python knowledge retrieval (RAG)
│       ├── validation/
│       │   └── __init__.py  # Placeholder for future AST validation & static checks
│       └── workflow/
│           └── __init__.py  # Placeholder for future multi-step orchestration workflows
├── knowledge_base/
│   └── python/              # Storage directory for curated Python knowledge resources
├── tests/
│   ├── conftest.py          # Adds src/ and project root to sys.path for test discovery
│   ├── test_config.py         # Configuration loading, .env parsing, and validation tests
│   ├── test_initialization.py # Importability and startup initialization tests
│   ├── test_llm_provider.py        # LLM models, abstract interface, mock, and factory tests
│   ├── test_ollama_provider.py     # Mocked unit tests for OllamaProvider and error handling
│   ├── test_requirement_analyzer.py# RequirementAnalyzer, prompt, parser, and model tests
│   └── test_code_generator.py      # CodeGenerator, prompt, parser, and result tests
├── output/                  # Directory for future generated artifacts (contents git-ignored)
├── .env.example             # Documented template of supported environment variables
├── .gitignore               # Ignores .env, venvs, caches, and generated output artifacts
├── requirements.txt         # Minimal project dependencies
└── README.md                # Project documentation
```

---

## Configuration Handling

Configuration is managed centrally in [`src/pybuild/core/config.py`](src/pybuild/core/config.py) via the immutable `Settings` dataclass and `load_settings()`:

- **Environment variables first**: Settings are read from environment variables; if a `.env` file exists at the project root (or is explicitly passed), its values are loaded as defaults while OS environment variables take precedence.
- **No hardcoded credentials**: `PYBUILD_LLM_API_KEY` defaults to `None` and is hidden from `repr(settings)` (`repr=False`) so secrets are never leaked in logs.
- **Validation**: Invalid values (such as unknown `PYBUILD_ENV` or `PYBUILD_LOG_LEVEL`, non-positive `PYBUILD_LLM_TIMEOUT_SECONDS`, or invalid booleans for `PYBUILD_ALLOW_CODE_EXECUTION`) raise `ConfigurationError` with a clear message.
- **Safe defaults**: `PYBUILD_ALLOW_CODE_EXECUTION` defaults to `false`.

### Environment Variables

Copy `.env.example` to `.env` before customizing locally:

| Variable | Default | Description |
| --- | --- | --- |
| `PYBUILD_APP_NAME` | `PyBuild AI` | Display name of the application |
| `PYBUILD_ENV` | `development` | Runtime environment (`development`, `testing`, `production`) |
| `PYBUILD_LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |
| `PYBUILD_OUTPUT_DIR` | `output` | Directory for generated outputs (relative to project root or absolute) |
| `PYBUILD_KNOWLEDGE_BASE_DIR` | `knowledge_base/python` | Directory for Python knowledge base files |
| `PYBUILD_LLM_PROVIDER` | `mock` | Selected LLM provider identifier (`mock` or `ollama`) |
| `PYBUILD_LLM_MODEL` | *(empty)* | Optional model override (defaults to `mock-llm-v1` for `mock`, `qwen2.5-coder:7b` for `ollama`) |
| `PYBUILD_LLM_API_KEY` | *(empty)* | Optional API credentials (not needed for `mock` or local `ollama`; never commit real keys) |
| `PYBUILD_LLM_TIMEOUT_SECONDS` | `30` | Positive integer timeout in seconds for LLM requests |
| `PYBUILD_OLLAMA_BASE_URL` | `http://localhost:11434` | Base URL for the local Ollama HTTP API |
| `PYBUILD_ALLOW_CODE_EXECUTION` | `false` | Boolean safety flag; code execution is disabled by default |

---

## LLM Provider Architecture

### What Is an LLM Provider Abstraction?

An **LLM provider abstraction** is a vendor-neutral interface (`LLMProvider` in [`src/pybuild/llm/base.py`](src/pybuild/llm/base.py)) paired with standardized data models (`Message` and `LLMResponse` in [`src/pybuild/llm/models.py`](src/pybuild/llm/models.py)). Instead of calling a specific vendor SDK directly, the rest of the application depends only on `LLMProvider.generate(messages)`.

### Why PyBuild AI Uses It

- **Decoupling**: Agents and workflows stay independent of any single model vendor or SDK.
- **Swappability**: Switching between local mocks and future external providers requires changing configuration rather than rewriting business logic.
- **Offline Testability**: Tests can exercise the full request/response contract deterministically without API keys or network calls.

### Role of the Mock Provider

[`MockLLMProvider`](src/pybuild/llm/mock_provider.py) is a deterministic, offline implementation of `LLMProvider` used for Milestone 2A development and testing.

> **Important:** `MockLLMProvider` does **not** perform real AI inference or call any external LLM service. It validates input messages and returns a deterministic mock response summarizing the request along with `"mock"` / `"mock-llm-v1"` metadata.

### How Provider Selection Works

1. `load_settings()` reads `PYBUILD_LLM_PROVIDER` from environment variables or `.env` (defaulting to `"mock"`), normalizes it to lowercase, and validates the identifier format.
2. `create_llm_provider(settings)` in [`src/pybuild/llm/provider.py`](src/pybuild/llm/provider.py) looks up the configured provider in an extensible factory registry and returns the matching `LLMProvider` instance (`MockLLMProvider` for `"mock"`, `OllamaProvider` for `"ollama"`).
3. Any unsupported provider name raises `UnsupportedProviderError` (a `ConfigurationError` subclass).

### Example Usage

```python
from pybuild.core.config import load_settings
from pybuild.llm import Message, create_llm_provider

settings = load_settings()  # Defaults to llm_provider="mock"
provider = create_llm_provider(settings)

response = provider.generate(
    [
        Message(role="system", content="You are a helpful Python assistant."),
        Message(role="user", content="Write a function that reverses a string."),
    ]
)

print(response.content)
print(response.provider, response.model, response.metadata)
```

---

## Local LLM Setup with Ollama

[`OllamaProvider`](src/pybuild/llm/ollama_provider.py) connects PyBuild AI to a locally running Ollama server via `POST http://localhost:11434/api/chat` (`stream=false`) using Python's standard library. **Ollama must be installed and running locally** before sending live requests.

### 1. Prerequisite: Install Ollama

Install Ollama on your machine from [ollama.com](https://ollama.com) and verify it is available:

```powershell
ollama --version
```

### 2. Download the Model

Pull the configured coding model (`qwen2.5-coder:7b`):

```powershell
ollama pull qwen2.5-coder:7b
```

### 3. Start the Local Model Server

Ollama Desktop normally starts the local server automatically on `http://localhost:11434`.

1. First, ensure Ollama Desktop is running.
2. Run `ollama serve` **only** if the server is not already running and you need to start it manually:

   ```powershell
   ollama serve
   ```

   Do not start a second server if port `11434` is already in use by Ollama.

You can optionally verify the model interactively in another terminal:

```powershell
ollama run qwen2.5-coder:7b
```

### 4. Configure PyBuild AI for Ollama

Set these values in `.env` (or as environment variables in PowerShell):

```ini
PYBUILD_LLM_PROVIDER=ollama
PYBUILD_LLM_MODEL=qwen2.5-coder:7b
PYBUILD_OLLAMA_BASE_URL=http://localhost:11434
PYBUILD_LLM_TIMEOUT_SECONDS=60
```

No API key is required for local Ollama.

### 5. Run PyBuild AI with Ollama

Verify initialization:

```powershell
py app/main.py
```

And send a programming request through the provider abstraction:

```powershell
$env:PYTHONPATH = "src"
$env:PYBUILD_LLM_PROVIDER = "ollama"
$env:PYBUILD_LLM_MODEL = "qwen2.5-coder:7b"
py -c "from pybuild.core.config import load_settings; from pybuild.llm import Message, create_llm_provider; provider = create_llm_provider(load_settings()); resp = provider.generate([Message(role='user', content='Write a Python function to check if a number is prime.')]); print(resp.content); print(resp.metadata)"
```

### 6. Switching Back to Mock

`mock` remains the default provider. To switch back at any time:

- In `.env`, set `PYBUILD_LLM_PROVIDER=mock` (and optionally clear `PYBUILD_LLM_MODEL=`).
- Or in PowerShell, remove the override:

```powershell
Remove-Item Env:PYBUILD_LLM_PROVIDER -ErrorAction SilentlyContinue
Remove-Item Env:PYBUILD_LLM_MODEL -ErrorAction SilentlyContinue
```

### 7. Troubleshooting Connection Errors

- **`Failed to connect to Ollama at http://localhost:11434/api/chat`**: Ensure the Ollama desktop app or `ollama serve` is running and listening on port `11434`.
- **HTTP 404 / model not found**: Run `ollama pull qwen2.5-coder:7b` and verify `PYBUILD_LLM_MODEL` matches `ollama list`.
- **Request timed out**: Cold-loading a 7B model into memory can take longer on the first request; increase `PYBUILD_LLM_TIMEOUT_SECONDS` (for example `60` or `120`).
- **Custom port or host**: Update `PYBUILD_OLLAMA_BASE_URL` to match your Ollama server URL.

---

## Requirement Analyzer

[`RequirementAnalyzer`](src/pybuild/agents/requirement_analyzer.py) converts a natural-language Python programming request into a validated [`RequirementAnalysis`](src/pybuild/agents/models.py) specification before any code generation happens.

- **Provider-agnostic**: Accepts any `LLMProvider` via dependency injection (`create_llm_provider(settings)`).
- **Schema-enforced JSON output**: Uses [`REQUIREMENT_ANALYZER_SYSTEM_PROMPT`](src/pybuild/agents/prompts.py) to instruct the model to return JSON only (no Python implementation code) and validates all nine required fields via [`parse_requirement_analysis()`](src/pybuild/agents/parsers.py): `problem_summary`, `functional_requirements`, `inputs`, `outputs`, `constraints`, `edge_cases`, `acceptance_criteria`, `assumptions`, and `clarification_questions`.
- **Strict error handling**: Rejects empty inputs, malformed JSON, missing fields, and invalid types with `RequirementAnalysisError`.

### Example Usage

```python
from pybuild.agents import RequirementAnalyzer
from pybuild.core.config import load_settings
from pybuild.llm import create_llm_provider

settings = load_settings()  # Configure PYBUILD_LLM_PROVIDER=ollama for live local inference
provider = create_llm_provider(settings)
analyzer = RequirementAnalyzer(provider=provider)

analysis = analyzer.analyze(
    "Write a Python function that computes the arithmetic mean of a list of numbers."
)
print(analysis.problem_summary)
print(analysis.functional_requirements)
print(analysis.edge_cases)
```

*(Note: `MockLLMProvider` returns deterministic non-JSON summary text, so `RequirementAnalyzer` requires a JSON-producing provider such as local `OllamaProvider` or a test provider.)*

---

## Code Generator

[`CodeGenerator`](src/pybuild/agents/code_generator.py) takes a validated [`RequirementAnalysis`](src/pybuild/agents/models.py) specification from Milestone 3 and generates Python source code through the injected `LLMProvider`.

### Responsibilities & Data Flow

1. **Input validation**: Verifies that the input is a `RequirementAnalysis` instance. By default, generation is rejected if `clarification_questions` is non-empty (pass `allow_unresolved_questions=True` to explicitly allow proceeding while recording the unresolved questions in `generation_notes`).
2. **Prompt construction**: [`build_code_generation_messages()`](src/pybuild/agents/code_prompts.py) formats all nine `RequirementAnalysis` fields (`problem_summary`, `functional_requirements`, `inputs`, `outputs`, `constraints`, `edge_cases`, `acceptance_criteria`, `assumptions`, and `clarification_questions`) into system and user `Message` objects.
3. **Provider invocation**: Calls `provider.generate(messages)` and propagates provider/network exceptions (`LLMError`) without swallowing them.
4. **Response parsing**: [`parse_generated_code()`](src/pybuild/agents/code_parser.py) accepts plain Python source code or a single clean outer Markdown code fence (` ```python `, ` ```py `, or ` ``` `), strips only the outer fence while preserving indentation and line breaks, and rejects empty output or prose mixed around the code.
5. **Result packaging**: Returns a [`CodeGenerationResult`](src/pybuild/agents/models.py) containing `source_code`, `language` (`"python"`), `generation_notes`, and carried-forward `assumptions`.

### Output Model (`CodeGenerationResult`)

- `source_code: str` — Generated Python source code with indentation and line breaks preserved.
- `language: str` — Target language identifier (`"python"`).
- `generation_notes: list[str]` — Factual notes about provider/model used, AST syntax-check scope, and any unresolved questions if explicitly permitted.
- `assumptions: list[str]` — Assumptions carried forward from `RequirementAnalysis`.
- `to_dict()` — Returns a plain dictionary with independent copied lists.

### Error Handling

- `CodeGenerationError` (subclass of `AgentError` and `ValueError`) is raised for invalid inputs, unresolved clarification questions (by default), empty responses, prose mixed with code, multiple code blocks, or Python syntax errors.
- Provider transport/HTTP errors (`LLMConnectionError`, `LLMResponseError`, `LLMValidationError`) propagate directly from `provider.generate()`.

### Syntax Validation Limitations & Execution Policy

- By default (`validate_syntax=True`), `parse_generated_code()` calls Python's `ast.parse()` to verify grammatical syntax.
- **Syntax parsing is not proof of correctness or security**: passing `ast.parse()` only confirms valid Python syntax and does not verify functional correctness, runtime behavior, edge-case handling, or safety.
- **Generated code is never executed**: PyBuild AI does not run `exec()`, `eval()`, or subprocess execution on generated Python code in this milestone.

### Example Usage

```python
from pybuild.agents import CodeGenerator, RequirementAnalyzer
from pybuild.core.config import load_settings
from pybuild.llm import create_llm_provider

settings = load_settings()  # Configure PYBUILD_LLM_PROVIDER=ollama for live local inference
provider = create_llm_provider(settings)

analyzer = RequirementAnalyzer(provider=provider)
generator = CodeGenerator(provider=provider)

analysis = analyzer.analyze(
    "Write a Python function that computes the arithmetic mean of a list of numbers."
)
result = generator.generate(analysis)

print(result.source_code)
print(result.generation_notes)
```

---

## Setup & Usage

1. **Create and activate a virtual environment** (Python 3.10+ recommended):

   ```powershell
   py -m venv .venv
   # Windows (PowerShell):
   .venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate
   ```

2. **Install dependencies**:

   ```powershell
   py -m pip install -r requirements.txt
   ```

3. **Configure environment** (optional for Milestone 1):

   ```powershell
   Copy-Item .env.example .env
   ```

4. **Run the foundation entry point**:

   ```powershell
   py app/main.py
   ```

---

## Running Tests

Run the test suite from the repository root:

```powershell
py -m pytest
```

Or with verbose output:

```powershell
py -m pytest -v
```

---

## Roadmap

- **Milestone 1: Project Foundation** — Completed.
- **Milestone 2A: LLM Provider Architecture** — Completed.
- **Milestone 2B: Ollama Local LLM Integration** — Completed.
- **Milestone 3: Requirement Analyzer** — Completed.
- **Milestone 4: Code Generator** — Completed.
- **Milestone 5: Code Explainer** — Planned.
- **Milestone 6: AST Code Validation** — Planned.
- **Milestone 7: Automated Test Generation** — Planned.
- **Milestone 8: Knowledge Base and RAG** — Planned.
- **Milestone 9: Agent Workflow and Orchestration** — Planned.
- **Milestone 10: User Interface** — Planned.
- **Milestone 11: Safety, Evaluation and Robustness** — Planned.
- **Milestone 12: README, Architecture Diagram, Demo and Portfolio Release** — Planned.
