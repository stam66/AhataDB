# AhataDB

A freely redistributable example database built around **Ahata Group**, an entirely fictional multinational organisation. For software development, testing, demonstrations and education.

**Phase 1 implemented: Ahata Core.** The owner approved the architecture on 17 December 2026. Core includes people, organisations, employees, departments, addresses, contacts, countries, currencies, locations and hierarchies. Retail, Media, Health and the six-file integrated build follow in later phases.

Local repository: `~/Developer/AhataDB`. Intended future GitHub repository: `stam66/AhataDB`, not yet created. Asset acquisition and publication are on hold.

## Quick start

Python 3.12+ and SQLite 3.37+ with foreign-key and JSON-function support are required. Python's SQLite runtime may differ from the `sqlite3` command-line tool. All generation and database validation run offline; installing dependencies requires a package index or a prepared local wheelhouse.

```sh
cd ~/Developer/AhataDB
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements/dev.txt
python -m pip install --no-deps --no-build-isolation -e .
ahatadb build --profile small
ahatadb validate databases/AhataCore.sqlite
```

The default output is `databases/AhataCore.sqlite`. Builds refuse to overwrite an existing file unless `--force` is supplied; replacement happens only after the new file passes validation. Generated databases, caches, snapshots and credentials are ignored by Git. Every application connection must enable foreign keys; the supplied adapter enables and verifies them before transactions.

## Generate or reuse a source snapshot

```sh
ahatadb snapshot --profile tiny --seed 1234 --output exports/core-tiny
ahatadb build --from-snapshot exports/core-tiny --output databases/CoreTiny.sqlite
ahatadb validate databases/CoreTiny.sqlite
```

Snapshots are immutable directories containing typed JSONL tables and a hashed manifest. The same source can later feed multiple distributions and engines. The loader verifies hashes, schema, row ordering, counts and semantic consistency. Existing snapshot directories are never overwritten.

Profiles `tiny`, `small` and `medium` contain 40, 2,000 and 20,000 people respectively. Counts, supported Faker locales/weights, seed and simulated date are explicit in [`config/`](config/tiny.toml). Use `--config path/to/profile.toml` for a custom profile, or override counts with `--people`, `--organisations`, `--employees`, `--departments` and `--locations`. For example:

```sh
ahatadb build --profile tiny --seed 42 --as-of-date 2025-06-30 --people 100 --employees 50 --output databases/Custom.sqlite
```

At least one organisation is required, with at least one department and location per organisation. Employees cannot exceed people in the initial generator. Entity counts must be below one billion to fit the versioned ID allocation scheme. Impossible configurations fail before rows are generated. Phase 1 assembles snapshots in memory; large-scale streaming generation is future work.

Reproducibility means identical logical records for the same effective configuration, source code, authored fixtures and pinned runtime/dependencies. Faker is pinned to a patch version. Build metadata records code/resource hashes, the runtime, dataset identity and per-table logical digests. SQLite file bytes are not promised identical across runtime versions.

## Explore and edit

[`docs/examples.sql`](docs/examples.sql) contains read-only example queries. Four supplied views are `vw_core_employee_directory`, `vw_core_organisation_tree`, `vw_core_department_tree` and `vw_core_primary_address`. Active employment uses the configured simulated date, never the wall clock.

```sh
sqlite3 databases/AhataCore.sqlite < docs/examples.sql
```

After deliberate data edits, use `ahatadb validate path.sqlite --no-digest-check` to check schema, referential integrity and semantic consistency without requiring the original generated counts/digests. Default validation also verifies source identity and stored digests. The validator opens the file read-only and does not repair it. Parent-party subtype completeness and cross-row temporal rules are validator checks; ordinary SQLite foreign keys do not enforce every such rule.

## Development checks

```sh
ruff check .
ruff format --check .
pytest -q
python -m build --no-isolation
python -m pip download --require-hashes --only-binary=:all: -r requirements/runtime.txt --dest work/wheelhouse
python scripts/smoke_wheel.py dist/ahatadb-0.1.0.dev0-py3-none-any.whl --wheelhouse work/wheelhouse
```

Tests block network calls in-process; fresh-process reproducibility and wheel smoke checks install explicit socket guards. The wheel smoke test installs hash-verified runtime dependencies from the local wheelhouse into a new virtual environment and builds outside the checkout. SQL/profile/reference/lock resources are mapped into the installed package with setuptools, keeping a single canonical copy in the repository. The GitHub Actions workflow is configuration only until publication is authorised.

See [Phase 1 notes](docs/phase1.md), [testing strategy](docs/testing.md) and [AGENTS.md](AGENTS.md). Dependency lock updates are explicit: use `pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host -o requirements/runtime.txt pyproject.toml` and the equivalent command with `--extra dev --allow-unsafe -o requirements/dev.txt`. Runtime lock changes alter dataset identity; review generated differences.

## Project design and roadmap

| Document | Purpose |
| --- | --- |
| [Architecture review](docs/review.md) | Approval and decisions |
| [Architecture](docs/architecture.md) | Repository, modules, source snapshots and distributions |
| [Naming conventions](docs/naming.md) | SQL names and representations |
| [Core relational schema](docs/core-schema.md) | Thirteen domain tables, keys and enforcement boundaries |
| [Roadmap](docs/roadmap.md) | Core → Retail → Media → Health → integrated v1.0; additional engines later |
| [Asset pipeline design](docs/assets.md) | Future optional CC0 verification and manual approval |
| [Licensing and synthetic data](docs/licensing.md) | MIT scope, CC0 and fictional-record policy |
| [Environment](docs/environment.md) | Initial local inspection |
| [References](docs/references.md) | Primary technical sources |

The planned distributions are `Ahata.sqlite` (all modules), `AhataCore.sqlite` (implemented), `AhataRetail.sqlite`, `AhataHealth.sqlite`, `AhataMedia.sqlite` and `AhataLite.sqlite`. Later distributions will preserve common rows/IDs from the same snapshot. Lite will retain all relational metadata with no BLOB payloads. Every distribution must work without downloaded assets.

## Licence and data policy

[MIT licence](LICENSE). Copyright © 2026 Stamatis Kapetanakis, confirmed by the owner. This applies to original project materials and original datasets to the extent applicable rights exist. External assets require verified CC0 provenance and manual approval; no assets have been acquired and [`assets/provenance.json`](assets/provenance.json) is empty.

All personal and clinical records must be synthetic. Names and addresses may coincidentally resemble real ones. Generated contacts use documentation domains; no phone numbers or real-person photographs are generated. Never associate photographs of real identifiable people with fictional personal or clinical records. No proprietary example databases are incorporated.
