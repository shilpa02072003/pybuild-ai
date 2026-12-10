# PyBuild AI

PyBuild AI is a modular, AI-powered Python development assistant designed to turn natural-language programming requirements into validated, well-tested Python code.

> **Current Status: Milestone 2A — LLM Provider Architecture**
> Milestone 1 (project foundation) and Milestone 2A (provider-independent LLM abstraction, message/response models, deterministic mock provider, and factory) are implemented. Real external LLM APIs, RAG, agents, AST validation, and code execution are intentionally **not** implemented yet.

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
│       │   └── exceptions.py# Base PyBuildError, ConfigurationError, LLM exceptions
│       ├── llm/
│       │   ├── __init__.py      # Public LLM abstraction exports
│       │   ├── models.py        # Provider-neutral Message and LLMResponse models
│       │   ├── base.py          # Abstract LLMProvider interface (ABC)
│       │   ├── mock_provider.py # Deterministic offline MockLLMProvider
│       │   └── provider.py      # Settings-driven create_llm_provider() factory
│       ├── agents/
│       │   └── __init__.py  # Placeholder for future specialized agents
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
│   ├── test_config.py       # Configuration loading, .env parsing, and validation tests
│   ├── test_initialization.py # Importability and startup initialization tests
│   └── test_llm_provider.py # LLM models, abstract interface, mock, and factory tests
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
| `PYBUILD_LLM_PROVIDER` | `mock` | Selected LLM provider identifier (`mock` supported in Milestone 2A) |
| `PYBUILD_LLM_MODEL` | *(empty)* | Optional model override (defaults to `mock-llm-v1` for the mock provider) |
| `PYBUILD_LLM_API_KEY` | *(empty)* | Reserved for future LLM API credentials (never commit real keys) |
| `PYBUILD_LLM_TIMEOUT_SECONDS` | `30` | Positive integer timeout in seconds for future LLM requests |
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
2. `create_llm_provider(settings)` in [`src/pybuild/llm/provider.py`](src/pybuild/llm/provider.py) looks up the configured provider in an extensible factory registry and returns the matching `LLMProvider` instance (currently `MockLLMProvider`).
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

- **Milestone 1 (Completed):** Project structure, environment configuration, core exceptions, application entry point, and foundation tests.
- **Milestone 2A (Completed):** Provider-independent LLM abstraction (`LLMProvider`), `Message`/`LLMResponse` models, deterministic `MockLLMProvider`, settings-driven provider factory, and unit tests.
- **Milestone 2B+ (Planned):** Real external LLM provider integrations.
- **Milestone 3 (Planned):** Python knowledge base indexing and retrieval (RAG).
- **Milestone 4 (Planned):** Requirement analysis, planning, code generation, and explanation agents.
- **Milestone 5 (Planned):** AST-based syntax/safety validation and automated test-case generation.
- **Milestone 6 (Planned):** Orchestrated end-to-end workflows and isolated code execution sandbox.
