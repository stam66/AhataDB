# Phase 6 verification — PostgreSQL and MySQL/MariaDB

Completed locally on 17 December 2026 in `~/Developer/AhataDB`. Earlier Phase 2–5 changes and the original six SQLite distributions are preserved. No asset acquisition, commit, push or publication was performed. The standard MIT licence retains the confirmed copyright holder, Stamatis Kapetanakis.

## Delivered

Package **0.6.0.dev0** adds explicit PostgreSQL, MySQL and MariaDB schemas for every module/bridge; optional pinned drivers; fresh-namespace single/six-projection builders; native validation and metadata; a schema-authoring/drift utility; live conformance tests; a reusable SQLite/native comparison script; installed-wheel native checks; and an optional local container configuration. See `phase6.md` for commands, enforcement boundaries, transaction differences and representation limits.

All **18 actual small native projections** (six per engine) were built from the **unchanged Phase 5 source** and compared with its existing SQLite set. **702 table projections** matched exactly, including IDs, integer precision, Unicode, floating coordinates and payload bytes. **198 view comparisons** matched in column order and normalised result multisets. No engine regenerated or renumbered domain records.

| Engine | Actual local version | Small projections | Full/Lite objects |
| --- | --- | ---: | --- |
| PostgreSQL | 17.12 (Postgres.app) | 6 | 70 tables, 19 views, 413 CHECKs, 89 triggers, 89 trigger functions |
| MySQL | 8.4.8 | 6 | 70 tables, 19 views, 413 CHECKs, 89 triggers |
| MariaDB | 11.8.10-MariaDB | 6 | 70 tables, 19 views, 413 CHECKs, 89 triggers |

The extra native table is `meta_backend`; source domain tables and shared metadata remain compatible. Full and Media each contain the original 28 BLOB rows (247,733 bytes). Lite contains zero payload rows/bytes and identical other domain rows to Full. The source still contains 2,000 Core people, 500 products, 5,000 Retail orders, 500 Health patients, 1,000 encounters and 20 original Media assets.

## Executed checks

| Check | Result |
| --- | --- |
| Python 3.13.7 offline suite / SQLite 3.50.4 | **375 passed**, 32.92 seconds; native cases skip by default |
| Python 3.12.4 offline suite / SQLite 3.45.3 | **375 passed**, 35.25 seconds |
| Python 3.13 live suite | **79 passed**, 2 capability-specific skips, 80.43 seconds |
| Python 3.12 final live suite | **79 passed**, 2 capability-specific skips, 84.92 seconds |
| Earlier regressions | All 352 Phase 5 tests retained; 23 offline native-schema/preflight tests added |
| Source/data equality | All six projections on all three servers preserve the Phase 5 source ID and exact typed rows; 702 table projections checked |
| Views | All 198 actual small view comparisons match SQLite; generated helper columns do not leak into results |
| Constraint/trigger negatives | Wrong subtype/FK, lowercase/newline codes, invalid ranges, quantity, appointment status, bridge safety, immutable keys, hierarchy/derivative cycles and duplicate primary roles rejected |
| Unicode and precision | Non-Latin text, emoji, composed/decomposed accents, case/trailing-space distinctions and IDs above 32-bit range round-trip |
| Domain consistency after edits | Clinical lab/report contradictions and altered payload hashes detected with digest checks disabled; Lite rejects even an otherwise valid payload |
| Schema/completion integrity | Native object inventory, catalogue fingerprint, metadata/digests checked; changed view body and MySQL per-constraint `NOT ENFORCED` detected |
| Output safety | Existing namespace refused; injected load failure removes only its newly created namespace; other completed test namespaces remain intact |
| No-asset source | Full relational builds work with zero assets and empty optional bridges on all three engines |
| Cross-Python actual-data validation | Python 3.12 validated all 18 small native namespaces created by Python 3.13 |
| SQLite installed wheel | Base-only Core/Health, all six projections, staged set/validation and Media export pass offline outside the checkout |
| Native installed wheel | A fresh wheel-only environment with hash-verified drivers built and validated six projections on each engine; all three native families passed outside the checkout with local-only connection guards |
| Schema/package integrity | Checked-in native DDL matches the authoring utility; nested SQL and optional-driver resources are packaged |
| Dependency/format checks | Both environments pass `pip check`; Ruff, formatting and Git whitespace pass; optional Compose file parses successfully |

The two live capability skips are the PostgreSQL and MariaDB instances of the MySQL-specific per-CHECK `NOT ENFORCED` test. They are not missing database-family runs. Default tests do not connect to servers; live mode explicitly permits only local sockets/loopback and requires connection environment variables.

The MySQL CHECK regex path was tested directly after discovering its backslash reparsing behaviour. The emitted absolute, newline-safe patterns avoid that form. MySQL/MariaDB partial uniqueness uses invisible nullable generated guards; ordinary logical columns and view outputs remain aligned with PostgreSQL/SQLite.

## Canonical source and reports

- Source: `exports/integrated-small-final`, unchanged from Phase 5.
- Dataset ID: `a6fcf8eb51b9cc83687b71e03b3274267acd427c81f2de18624cf95cf55a9e74`.
- SQLite reference: `databases/phase5-small`, with original file hashes retained.
- Seed `20260101`; simulated date `2026-01-01`; original source runtime Python 3.13.7, SQLite 3.50.4, Faker 40.69.0 and existing Pillow 12.2.0 encoders.
- Native dialect **0.1.0**; unchanged Core **0.2.0**, sibling/integration schemas **0.1.0**, SQLite format **2**, combined source format **3**.
- Native namespace prefix used for the actual small checks: `phase6_small` on each private server, with `_all`, `_core`, `_retail`, `_health`, `_media` and `_lite` suffixes.
- Optional drivers: Psycopg/psycopg-binary **3.3.10**, PyMySQL **1.2.4**; transitive dependencies are hash-locked in the new `requirements/servers.txt`. Existing runtime/Media/development locks are unchanged by Phase 6.

Detailed current-code comparisons are in `exports/phase6-{postgresql,mysql,mariadb}-conformance-final.json`; the aggregate report is `exports/phase6-build-report.json`. These contain counts, view checks and source identity, never connection credentials. Native `meta_backend` records actual schema/catalogue, adapter, driver/server and driver-lock identities separately from the source ID.

Verification used private, freshly initialised native Unix-socket instances under ignored `work/p6/`. Existing PostgreSQL/MySQL services were not modified. The private instances are stopped after verification; their development data directories remain under `work/`. Recreate native distributions with the documented builders on a configured server. The optional Docker configuration was parsed but was not used for these local results. Updated CI service-container jobs have not run on GitHub.

## Limits and remaining scope

Tiny and small profiles were exercised; medium has not been benchmarked. Generation/loading remain in memory. Native text/index limits, transactional-DDL differences, single-writer generation and validator enforcement boundaries are documented in `phase6.md`. These are source-driven example databases, with no backup/restore/migration or arbitrary concurrent business-workflow guarantee. Existing Health records and scenario limits are unchanged; software consistency checks are not clinical validation.

Additional engines/versions, streaming/performance work, report-specific PDF assets, external acquisition and an authorised public release remain future work. No public release, GitHub push or asset acquisition occurred.
