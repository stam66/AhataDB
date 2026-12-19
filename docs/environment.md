# Development environment

AhataDB is developed and tested with the following. Exact dependency versions are pinned, with hashes, in [`requirements/`](../requirements/).

| Component | Requirement |
| --- | --- |
| Python | 3.12 or later; CI tests 3.12 and 3.13 on Linux and macOS |
| SQLite | 3.37 or later, for [STRICT tables](https://www.sqlite.org/stricttables.html), with foreign-key and JSON-function support |
| Faker | Base dependency, pinned to a patch version because it determines generated names |
| Pillow | Optional, for Media generation only |
| psycopg, PyMySQL | Optional, for the PostgreSQL and MySQL/MariaDB builders only |
| pytest, Hypothesis, Ruff, build | Development only |

Python's own SQLite runtime may differ from the `sqlite3` command-line tool on the same computer. Builds use Python's adapter and record its version in `meta_build`; check the version of any separate tool you query the files with.

## Setup

Create an isolated `.venv` and install with `python -m pip install --require-hashes -r requirements/dev.txt`, then `python -m pip install --no-deps --no-build-isolation -e .`, as in the [README quick start](../README.md#quick-start). Installing dependencies needs a package index or a prepared local wheelhouse; generation, validation and the default tests run offline.

Connection settings for the optional native builders, and the proposed asset client, are read from process environment variables only. [`.env.example`](../.env.example) lists their names with empty values; no `.env` file is loaded automatically.
