# PyBuild AI

PyBuild AI is a modular, AI-powered Python development assistant designed to turn natural-language programming requirements into validated, well-tested Python code.

> **Current Status: Milestone 1 — Project Foundation**
> Only the project structure, environment-based configuration, core exceptions, application entry point, and foundation tests are implemented. LLM integration, RAG, agents, AST validation, and code execution are intentionally **not** implemented yet.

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
│       │   └── exceptions.py# Base PyBuildError, ConfigurationError, InitializationError
│       ├── llm/
│       │   └── __init__.py  # Placeholder for future LLM provider clients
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
│   └── test_initialization.py # Importability and startup initialization tests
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
| `PYBUILD_LLM_PROVIDER` | *(empty)* | Reserved for future LLM provider selection |
| `PYBUILD_LLM_MODEL` | *(empty)* | Reserved for future LLM model selection |
| `PYBUILD_LLM_API_KEY` | *(empty)* | Reserved for future LLM API credentials (never commit real keys) |
| `PYBUILD_LLM_TIMEOUT_SECONDS` | `30` | Positive integer timeout in seconds for future LLM requests |
| `PYBUILD_ALLOW_CODE_EXECUTION` | `false` | Boolean safety flag; code execution is disabled by default |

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
- **Milestone 2 (Planned):** LLM provider abstraction and prompt/client integration.
- **Milestone 3 (Planned):** Python knowledge base indexing and retrieval (RAG).
- **Milestone 4 (Planned):** Requirement analysis, planning, code generation, and explanation agents.
- **Milestone 5 (Planned):** AST-based syntax/safety validation and automated test-case generation.
- **Milestone 6 (Planned):** Orchestrated end-to-end workflows and isolated code execution sandbox.
