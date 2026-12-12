# AGENTS.md

## Overview & Entrypoint
- Single-file Streamlit task and exam manager backed by SQLite.
- Entrypoint is `agendaLocal.py`. (Ignore outdated references to `agenda.py` or `streamlit_task_manager.py` in configs/docstrings).
- Run command:
  ```powershell
  streamlit run agendaLocal.py
  ```

## Dependencies & Environment
- Dependencies file: `requirements.txt`.
- Unlisted runtime dependency: `python-dotenv` is imported in `agendaLocal.py` (`from dotenv import load_dotenv`) but is missing from `requirements.txt`. Install with:
  ```powershell
  pip install -r requirements.txt python-dotenv
  ```
- Codebase import gotchas in `agendaLocal.py`:
  - `os` is used (`os.getenv(...)`) but `import os` is missing.
  - `io` is used in Excel export (`io.BytesIO()`) but `import io` is currently commented out.
- Environment variables: Notion credentials (`NOTION_TOKEN`, `NOTION_DB_*`) are loaded from `.env` if present, but active Notion sync is not yet implemented.

## Architecture & Data
- **Database:** Local SQLite database at `tasks.db` (`DB_PATH`).
  - Created and seeded with initial academic categories on startup via `init_db()`.
  - Schema migrations (e.g., adding `completed_date`) are handled inline in `init_db()` using `PRAGMA table_info` checks.
  - Tables: `tasks` (active tasks), `tasks_history` (archived tasks), `categories` (category names).
- **Priority & Escalation Logic:**
  - Tasks with deadlines: `< 7` days = red, `< 14` days = yellow, `>= 14` days = green, past deadline = red.
  - Tasks without deadlines: Stored color escalates one level toward red (`green` -> `yellow` -> `red`) per full week since `added_date`.
  - Types `examen` and `final` are treated as custom colors with `manual_override = 1`.

## Verification
- There is currently no automated test runner, linter, or typechecker configured in this repository.
- Verify basic syntax:
  ```powershell
  python -m py_compile agendaLocal.py
  ```
