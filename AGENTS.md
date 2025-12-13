# Repository Guidelines

## Project Structure & Module Organization
- `src/telegram_bot/`: bot logic, handlers, validation; main entrypoint will live here.
- `src/google_sheets/`: integration helpers for Apps Script or API clients.
- `config/`: credentials templates, environment examples (no secrets committed).
- `scripts/`: one-off utilities (setup, lint, format).
- `docs/`: logs and decision records (e.g., onboarding notes and timestamps).

## Build, Test, and Development Commands
- Create a virtual environment: `python3 -m venv .venv && source .venv/bin/activate`.
- Install deps (once requirements are added): `pip install -r requirements.txt`.
- Run the bot locally (long polling target): `python -m src.telegram_bot.main`.
- Format/lint (when configured): `scripts/lint.sh` or `scripts/format.sh` if present.

## Coding Style & Naming Conventions
- Python: 4-space indentation, type hints encouraged; prefer `black` + `ruff` defaults if/when added.
- Filenames: snake_case for modules/scripts; CapWords for classes; lower_snake_case for functions/vars.
- Config/env: `.env.example` in `config/`; never commit real secrets.

## Testing Guidelines
- Preferred stack: `pytest` with tests under `tests/` mirroring package structure.
- Test naming: `test_<module>.py` files, `test_<behavior>()` functions.
- Run all tests (once added): `pytest`.

## Commit & Pull Request Guidelines
- Commits: concise imperative subject (e.g., “add bot skeleton”, “wire sheet client”); keep related changes together.
- PRs: clear summary of changes, mention affected commands/config, include setup or run notes; add screenshots/log snippets when altering bot behavior.

## Security & Configuration Tips
- Secrets: keep bot tokens and API keys in `.env` (not committed) and load via env vars.
- Apps Script endpoint: protect with a shared key in query params; rotate if leaked.
- Principle of least privilege: service accounts should have minimal sheet access needed.
- Feature logs: per new feature, add a log file in `docs/` named `YYYY-MM-DD/hh:mm-**featureName**` with a short description, files to be modified, and how to run tests for that feature.
- Feature updates: when changing an existing feature, update its corresponding log file in `docs/` (if present) before implementing changes, recording the planned modifications and test steps.
- Before making changes, state explicitly what is and isn’t possible, how it will be implemented, and alternatives if not feasible; proceed only after user confirmation.
- After completing any implementation or modification, add a new log entry in `docs/` with the actions taken, files touched, and test steps/results.
