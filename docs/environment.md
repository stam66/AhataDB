# Local development environment

Inspected 17 December 2026 in the supplied workspace. These observations apply to the `python3` interpreter on PATH, not every Python installation on the computer.

| Component | Observation |
| --- | --- |
| Workspace | Initially empty except for `work/` and `outputs/`; no existing repository or project files |
| Inherited instructions | No `AGENTS.md` found in the checked ancestor directories from filesystem root to workspace |
| Operating system | macOS 27.2.1, arm64, as reported by `platform.platform()` |
| Python | 3.13.7, `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3` |
| Python SQLite runtime | 3.50.4 |
| SQLite CLI | 3.45.1, `/Applications/ServBay/bin/sqlite3` |
| Git | 2.54.0 (Apple Git-157), `/usr/bin/git`; workspace is not a Git worktree |
| Pillow | 12.2.0 installed in inspected interpreter |
| Faker | Not installed in inspected interpreter |
| pytest, Ruff, build, httpx, jsonschema | Not installed in inspected interpreter |
| uv | Not found on PATH |
| pip3 | Available on PATH |

A disposable in-memory probe verified UTF-8 encoding, `PRAGMA foreign_keys = ON` read-back, JSON-function availability and STRICT-table creation. It did not implement or validate the AhataDB schema. No package was installed and no persistent database was created.

## Implications and proposed setup

Both observed SQLite versions meet the proposed 3.37 minimum for [STRICT tables](https://www.sqlite.org/stricttables.html). Build using Python's SQLite adapter and record its version; a separate CLI binary may use another runtime. Inspect runtime capabilities at startup and fail clearly if requirements are unmet.

After architecture approval, create an isolated `.venv` and a `pyproject.toml` with Python 3.12+ support, testing at least 3.12 and the observed 3.13 initially. Use `python -m pip` in that environment. Propose Faker as a base dependency; Pillow and an HTTP client as optional asset dependencies; pytest, Hypothesis, Ruff and a build tool as development dependencies. Choose and lock exact tested versions during Phase 1, including Faker patch versions and transitive dependencies. Do not reuse global Pillow as the release environment.

Use a documented pip-compatible, hash-locked requirements workflow initially; uv may be adopted later if wanted. No package manager installation is required for this review. Network access to reference documentation was used; no asset search, candidate discovery or download was performed.
