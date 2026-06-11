# Repository Guidelines

## Project Overview

jitap is a Python TUI application powered by local LLMs (Ollama, Anthropic). It accepts user commands via a Textual-based terminal interface, uses an AI agent to generate or match scripts, and executes or edits them. The project uses `uv` for dependency management and targets Python 3.14.

## Project Structure

```
jitap/
├── main.py              # Application entry point — launches the TUI
├── jitap_version.py     # Reads version from pyproject.toml
├── i18n.py              # Lightweight t(key) translation lookup
├── Agent/               # AI agent logic and prompt templates
│   ├── main.py
│   └── prompt/
├── ASR/                 # Speech recognition module
├── Memory/              # Configuration, vector store (ChromaDB), and script library
│   ├── settings.py      # Dynaconf-based config and platformdirs paths
│   ├── vector_store.py  # ChromaDB vector store singleton + Ollama assert
│   ├── lib.py           # PyPI package README vector memory
│   ├── script.py        # Script data model and CRUD
│   ├── seed_scripts.py  # Pre-seeded scripts
│   ├── Config/          # Default config.toml and user instructions
│   ├── Cache/           # Local cache files
│   └── data/            # Runtime data (ChromaDB, saved scripts)
├── TUI/                 # Textual UI screens and widgets
│   ├── main.py          # JitapApp and slash command handlers
│   └── screens.py       # Modal / browser / status bar
├── locales/             # i18n message dicts (zh.py / en.py / ja.py)
├── tests/               # Pytest test suite (default skips @pytest.mark.tui)
├── pyproject.toml       # Project metadata and dependencies
└── uv.lock              # Locked dependency versions
```

## Build, Test, and Development Commands

- 如果更改未涉及TUI,请不要对TUI进行测试，TUI测试花费的时间较长

| Command | Purpose |
|---|---|
| `uv sync` | Install all dependencies (including dev group) |
| `uv run python main.py` | Launch the TUI application |
| `uv run pytest` | Run the full test suite |
| `uv run pytest tests/test_settings.py` | Run a single test file |
| `uv run textual console` | Open Textual dev console for TUI debugging |
| `uv run textual run TUI/main.py:JitapApp` | Run TUI with live reload during development |

## Coding Style & Conventions

- **Formatter/Linter:** No enforced formatter yet. Follow PEP 8 style.
- **Indentation:** 4 spaces, no tabs.
- **Type hints:** Use `from __future__ import annotations` at the top of every module. Prefer modern union syntax (`X | None` over `Optional[X]`).
- **Docstrings:** Write docstrings and comments in the language already used in the module (currently Chinese for most modules). Keep them brief.
- **Naming:** `snake_case` for functions and variables, `PascalCase` for classes, `_leading_underscore` for module-level private state (e.g. `_cfg`, `_vector_store`).
- **Imports:** Group stdlib, third-party, and local imports in that order with a blank line between groups.

## Testing Guidelines

- **Framework:** pytest (dev dependency).
- **Isolation:** Every test runs in a temporary directory via the autouse `_isolate_settings` fixture in `tests/conftest.py`. It monkeypatches `Memory.settings.get_paths` to point at `tmp_path`, sets `JITAP_EMBED_MODEL`, and resets singletons after each test.
- **Naming:** Test files are named `test_<module_or_feature>.py`. Test functions use `test_<behavior>` names.
- **Running tests:** `uv run pytest` for the full suite; add `-k <pattern>` to filter, `-x` to stop on first failure.
- **Embed model:** Tests default to the `nomic-embed-text` Ollama model. Override with the `JITAP_TEST_EMBED_MODEL` environment variable.

## Commit & Pull Request Guidelines

- **Commit messages:** Use short, descriptive summaries in the dominant language of the project (Chinese). One sentence is fine for small changes.
- **Pull requests:** Include a brief description of what changed and why. Link related issues when applicable. Add screenshots or terminal output for TUI changes.

## Configuration & Runtime

- **Config files:** Dynaconf loads from `Memory/Config/config.toml` (bundled default) **and** a user-level file in the platform config directory. Both are passed in `settings_files`; the user's file wins when present, otherwise the bundled default is used (Dynaconf "first existing wins" pattern). Override any value with `JITAP_` prefixed environment variables.
- **Ollama:** Required for local LLM inference and embeddings. `Memory.vector_store.VectorStore.__init__` asserts ollama is running and the embed model is pulled; on failure the user sees an `AssertionError` with a three-step fix (install / `ollama serve` / `ollama pull <model>`). Start it with `ollama serve` before running jitap.
- **Data directory:** Scripts, vector store, and cache are stored under the platform data directory (managed by `platformdirs`; users can override via the standard `XDG_DATA_HOME` / `APPDATA` env vars, not a JITAP-specific one).
