# AhataDB 1.0

A freely redistributable example database built around **Ahata Group**, an entirely fictional multinational organisation. For software development, testing, demonstrations and education.

**All six distributions are implemented.** Core provides people, organisations, employees, addresses, contacts, countries, currencies, locations and hierarchies. Retail adds products, customers/suppliers, orders, shipments, invoices/payments, inventory, discounts, returns, credit notes and refunds. Media adds original PNG/SVG, audio/video/PDF fixtures, optional BLOB storage, collections, tags and provenance. Health adds synthetic patients/clinicians, visits, diagnoses/procedures, medication orders/administrations, labs, measurements and factual reports. Integration adds explicit product, patient-placeholder and educational-document bridges; Lite retains all relational data with zero BLOB payload rows.

Download **[AhataDB v1.0.1](https://github.com/stam66/AhataDB/releases/tag/v1.0.1)** for ready-to-query databases and source packages. [Release packages and verification](docs/release.md), [compatibility policy](docs/compatibility.md), [changelog](CHANGELOG.md) and [dependency notices](THIRD_PARTY_NOTICES.md) describe this baseline. External asset acquisition remains on hold.

## Use the release databases

The SQLite release ZIP contains all six ready-to-query files, a build manifest, licence and original-asset provenance. Extract it, open `Ahata.sqlite` in any compatible SQLite tool and run the examples in `docs/`. Enable foreign keys on every connection (`PRAGMA foreign_keys = ON`). The source-data ZIP preserves the exact canonical source; the native ZIP includes that same source with dialects and connection/build instructions. No credentials or native server binaries are bundled. See [release instructions](docs/release.md).

## Quick start

Python 3.12+ and SQLite 3.37+ with foreign-key and JSON-function support are required. Python's SQLite runtime may differ from the `sqlite3` command-line tool. All generation and database validation run offline; installing dependencies requires a package index or a prepared local wheelhouse.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements/dev.txt
python -m pip install --no-deps --no-build-isolation -e .
ahatadb build --module retail --profile small
ahatadb validate databases/AhataRetail.sqlite
```

Default `--module all` output is `Ahata.sqlite`; `--module lite` is `AhataLite.sqlite`. Other output names follow `--module`: `AhataCore.sqlite`, `AhataRetail.sqlite`, `AhataMedia.sqlite` or `AhataHealth.sqlite` under `databases/`. Media generation needs the optional Pillow extra, included in the development lock. Builds refuse to overwrite an existing file unless `--force` is supplied; replacement happens only after the new file passes validation. Generated databases, caches, snapshots and credentials are ignored by Git. Every application connection must enable foreign keys; the supplied adapter enables and verifies them before transactions.

## Generate or reuse a source snapshot

```sh
ahatadb snapshot --module retail --profile small --output exports/retail-small
ahatadb build --from-snapshot exports/retail-small --module core --output databases/AhataCore.sqlite --force
ahatadb build --from-snapshot exports/retail-small --module retail --output databases/AhataRetail.sqlite --force
ahatadb validate databases/AhataCore.sqlite
ahatadb validate databases/AhataRetail.sqlite
```

Snapshots are immutable directories containing typed JSONL tables and a hashed manifest. Each source feeds its applicable projections, and a complete integration source feeds all six files, preserving identical shared rows and one dataset ID. The full source manifest is stored in each file; Core stores only Core table data. PostgreSQL, MySQL and MariaDB use the same mechanism. The loader verifies hashes, schema, row ordering, counts and semantic consistency. Existing snapshot directories are never overwritten.

Profiles `tiny`, `small` and `medium` contain 40, 2,000 and 20,000 people respectively. Counts, supported Faker locales/weights, seed and simulated date are explicit in [`config/`](config/tiny.toml). Use `--config path/to/profile.toml` for a custom profile, or override counts with `--people`, `--organisations`, `--employees`, `--departments` and `--locations`. For example:

```sh
ahatadb build --profile tiny --seed 42 --as-of-date 2025-06-30 --people 100 --employees 50 --output databases/Custom.sqlite
```

At least one organisation is required, with at least one department and location per organisation. Employees cannot exceed people in the initial generator. Entity counts must be below one billion to fit the versioned ID allocation scheme. Impossible configurations fail before rows are generated. Generation assembles snapshots in memory; large-scale streaming generation is future work.

Retail profiles in `config/retail-{tiny,small,medium}.toml` contain 50, 5,000 and 100,000 orders, and 30, 500 and 5,000 products. Use `--retail-config` for a separate custom Retail TOML file, or `--customers`, `--suppliers`, `--categories`, `--products`, `--warehouses`, and `--orders` to override counts. Warehouses cannot exceed Core locations, and customer/supplier roles cannot exceed available Core parties excluding the group root. Orders require customers, products and warehouses; products require suppliers, categories and warehouses.

AhataDB **1.0.1** uses Core and Media schemas **0.2.0** and Retail, Health and integration schemas **0.1.0** (unreleased `main` only; release 1.0.1 has Media 0.1.0). Source format is **2** without Media and **3** with Media; SQLite format remains **2**. Compatible Phase 2–6 sources/databases remain supported. Format-1 Core development data must be regenerated. Package, module and source versions are independent; see the [compatibility policy](docs/compatibility.md) for the stable baseline and rebuild path.

Reproducibility means identical logical records for the same effective configuration, source code, authored fixtures and pinned runtime/dependencies. Faker is pinned to a patch version. Build metadata records code/resource hashes, the runtime, dataset identity and per-table logical digests. SQLite file bytes are not promised identical across runtime versions.

## Original synthetic Media

```sh
ahatadb snapshot --module media --with-retail --profile small --output exports/media-small
ahatadb build --from-snapshot exports/media-small --module media
ahatadb export-media --from-snapshot exports/media-small --output exports/original-media
```

This generates 20 original fixtures (PNG/SVG illustrations, WAV tones, AVI animations and PDF documents) plus raster previews/thumbnails, and a picture for every person and organisation through `vw_media_party_avatar`: 93 portraits generated with Grok by xAI (52 formal for employees, 41 casual for everyone else) and 12 drawn organisation emblems. The portraits ship with the package, depict no real person and are recorded as `ai_generated`; nothing is downloaded. Use the same snapshot with `--module core` or `--module retail` to project those files. Without `--with-retail`, Media requires only Core. `--without-blobs` retains metadata/provenance while omitting payloads; see [Phase 3](docs/phase3.md). No external acquisition or publication command is implemented.

## Synthetic Health

```sh
ahatadb build --module health --profile small
ahatadb validate databases/AhataHealth.sqlite
sqlite3 databases/AhataHealth.sqlite < docs/health-examples.sql
```

Health needs only the base dependencies. Four bounded adult scenarios cover preventive visits, established hypertension, established type 2 diabetes and minor ankle sprain with review. Timeline, age, units, BMI, lab flags, medication and factual report checks enforce documented internal coherence. No real clinical records or restricted terminology are imported. These are educational software fixtures; independent clinical validation has not been performed. See [Health schema and scenario limits](docs/health-schema.md).

Health profiles specify 12/500/5,000 patients and 24/1,000/10,000 encounters. Configure them with `--health-config` or the count/window flags in [Phase 4](docs/phase4.md). A shared source for all four modular distributions is available with `ahatadb snapshot --module health --with-retail --with-media --profile small --output exports/health-small`; project each file using `--module core`, `retail`, `media` or `health`. Default projection selects Health when present. Integrated/Lite commands are below.

## Integrated database and all six files

```sh
ahatadb snapshot --module all --profile small --output exports/integrated-small
ahatadb build-set --from-snapshot exports/integrated-small --output databases/six-small
ahatadb validate-set databases/six-small
```

The new directory contains `Ahata.sqlite`, `AhataCore.sqlite`, `AhataRetail.sqlite`, `AhataHealth.sqlite`, `AhataMedia.sqlite` and `AhataLite.sqlite`, plus a hash/identity manifest, MIT licence and original-asset provenance. Files are staged and checked before the completed directory appears; existing directories are never overwritten. All six use one source, with identical shared rows and keys. Lite has an empty `media_blob` table, including no thumbnails, while retaining all integrated relational rows and bridges.

Use `build --module all` or `build --module lite` for individual files. Integration links products to original illustrations, patients to non-identifying placeholders and reports to explicitly general educational documents. Clinical report text remains in Health. [Phase 5](docs/phase5.md) documents bridge rules, payload policy, failure handling and compatibility. Source snapshots with both bridge modules default to the integrated projection; older source defaults are preserved.

## PostgreSQL and MySQL/MariaDB

Native schemas and builders support PostgreSQL 17+, MySQL 8.4+ and MariaDB 11.8+, with conformance exercised on 17.12, 8.4.8 and 11.8.10. Install the optional hash-locked drivers from `requirements/servers.txt`, supply connection settings through `AHATADB_POSTGRES_DSN`, `AHATADB_MYSQL_JSON` or `AHATADB_MARIADB_JSON`, then build from the same source:

```sh
ahatadb build-server-set --engine postgresql --from-snapshot exports/integrated-small --prefix ahata_demo
ahatadb validate-server --engine postgresql --namespace ahata_demo_all
```

Use `--engine mysql` or `mariadb` with their respective connection settings. Native builders create fresh schemas/databases and refuse existing targets. IDs, values, source identity and Lite's zero-payload policy are preserved. [Phase 6](docs/phase6.md) documents setup, dialect differences, metadata, failure behaviour, limits and live conformance commands. External acquisition remains on hold; the v1.0.0 GitHub release is authorised.

## Explore and edit

[`docs/examples.sql`](docs/examples.sql) and [`docs/retail-examples.sql`](docs/retail-examples.sql), [`docs/media-examples.sql`](docs/media-examples.sql) and [`docs/health-examples.sql`](docs/health-examples.sql) and [`docs/integration-examples.sql`](docs/integration-examples.sql) contain read-only example queries. Four supplied views are `vw_core_employee_directory`, `vw_core_organisation_tree`, `vw_core_department_tree` and `vw_core_primary_address`. Active employment uses the configured simulated date, never the wall clock.

```sh
sqlite3 databases/AhataRetail.sqlite < docs/retail-examples.sql
```

After deliberate data edits, use `ahatadb validate path.sqlite --no-digest-check` to check schema, referential integrity and semantic consistency without requiring the original generated counts/digests. Default validation also verifies source identity and stored digests. The validator opens the file read-only and does not repair it. Parent-party subtype completeness and cross-row temporal rules are validator checks; ordinary SQLite foreign keys do not enforce every such rule.

## Development checks

```sh
ruff check .
ruff format --check .
pytest -q
python -m build --no-isolation
python -m pip download --require-hashes --only-binary=:all: -r requirements/media.txt --dest work/wheelhouse
python scripts/smoke_wheel.py dist/ahatadb-1.0.1-py3-none-any.whl --wheelhouse work/wheelhouse
```

Tests block network calls in-process; fresh-process reproducibility and wheel smoke checks install explicit socket guards. The wheel smoke test checks base-only Core and Health first, then installs hash-verified Media dependencies and builds all six projections and a staged build set, a metadata-only file and an asset export outside the checkout. SQL/profile/reference/lock resources are mapped into the installed package with setuptools, keeping a single canonical copy in the repository. The GitHub Actions workflow covers all modules and six-distribution builds. These local workflow changes have not been run on GitHub.

See [Phase 6 and native engines](docs/phase6.md), [Phase 5 and six-file builds](docs/phase5.md), [Phase 4 and Health commands](docs/phase4.md), [Health schema and scenarios](docs/health-schema.md), [Media schema and original assets](docs/media-schema.md), [Phase 3 notes](docs/phase3.md), [Retail schema and accounting rules](docs/retail-schema.md), [Phase 2 notes](docs/phase2.md), [Phase 1 notes](docs/phase1.md), [testing strategy](docs/testing.md) and [AGENTS.md](AGENTS.md). Dependency lock updates are explicit: use `pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host -o requirements/runtime.txt pyproject.toml` and the equivalent command with `--extra dev --allow-unsafe -o requirements/dev.txt`. Runtime lock changes alter dataset identity; review generated differences.

## Project design and roadmap

| Document | Purpose |
| --- | --- |
| [Architecture review](docs/review.md) | Approval and decisions |
| [Architecture](docs/architecture.md) | Repository, modules, source snapshots and distributions |
| [Naming conventions](docs/naming.md) | SQL names and representations |
| [Core relational schema](docs/core-schema.md) | Thirteen domain tables, keys and enforcement boundaries |
| [Roadmap](docs/roadmap.md) | Implemented modules, native engines and remaining scope |
| [Asset pipeline design](docs/assets.md) | Future optional CC0 verification and manual approval |
| [Licensing and synthetic data](docs/licensing.md) | MIT scope, CC0 and fictional-record policy |
| [Environment](docs/environment.md) | Requirements and setup |
| [References](docs/references.md) | Primary technical sources |

The implemented distributions are `Ahata.sqlite` (all modules and bridges), `AhataCore.sqlite`, `AhataRetail.sqlite`, `AhataHealth.sqlite`, `AhataMedia.sqlite` and `AhataLite.sqlite`. All six preserve common rows/IDs from the same snapshot. Lite retains all integrated relational data and metadata with no BLOB payloads. Every distribution must work without downloaded assets.

## Licence and data policy

[MIT licence](LICENSE). Copyright © 2026 Stamatis Kapetanakis, confirmed by the owner. This applies to original project materials and original datasets to the extent applicable rights exist. External assets require verified CC0 provenance and manual approval; no external assets have been acquired. [`assets/provenance.json`](assets/provenance.json) records original generated assets under MIT, with their recipes/hashes.

All personal and clinical records must be synthetic. Names and addresses may coincidentally resemble real ones. Generated contacts use documentation domains; no phone numbers or real-person photographs are generated. Portraits are AI-generated and depict no real person; any resemblance is coincidental. Never associate photographs of real identifiable people with fictional personal or clinical records. No proprietary example databases are incorporated.
