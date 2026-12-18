# Phase 6 — PostgreSQL and MySQL/MariaDB

This records the development delivery of 0.6.0.dev0. For the current stable baseline, package names and exact release source, use [v1.0 release instructions](release.md) and [compatibility policy](compatibility.md).

Authorised by the owner on 17 December 2026. Package **0.6.0.dev0** adds native schemas, optional Python drivers, fresh-namespace builders, source/digest validation and live conformance tests for all six projections. Native dialect version is **0.1.0**. Asset acquisition, commits/pushes and publication remain on hold.

## Supported engines and setup

| Engine | Minimum accepted family | Local conformance version | Namespace |
| --- | --- | --- | --- |
| PostgreSQL | 17+ | 17.12 (Postgres.app) | A new schema inside the connected database |
| MySQL | 8.4+ | 8.4.8 | A new InnoDB database |
| MariaDB | 11.8+ | 11.8.10 | A new InnoDB database |

The builder verifies the server family/version; MySQL and MariaDB are distinct dialect selections. Only the listed local patch versions have been exercised here. Additional engines/versions and server upgrade/migration guarantees require separate conformance work.

Install the hash-locked optional drivers into the existing environment:

```sh
python -m pip install --require-hashes -r requirements/servers.txt
python -m pip install --no-deps --no-build-isolation -e .
```

The server lock is compiled with Python 3.12 to include conditional dependencies needed by the minimum Python version; it also installs on 3.13. Drivers are `psycopg[binary]` **3.3.10** and `PyMySQL[rsa]` **1.2.4**. PostgreSQL-only and MySQL/MariaDB-only package extras are `postgresql` and `mysql`; `servers` includes both. Source generation remains Faker-based and backend-independent. Full sources containing Media retain the optional pinned Pillow requirement. Base-only Core/Health SQLite generation does not load native drivers.

## Connections and builds

Credentials belong in process environment variables. They are never embedded in source snapshots, reports, DDL or `.env.example`, and no `.env` file is automatically loaded.

| Default variable | Value format |
| --- | --- |
| `AHATADB_POSTGRES_DSN` | A libpq connection string, including an existing database |
| `AHATADB_MYSQL_JSON` | A JSON object of PyMySQL connection options |
| `AHATADB_MARIADB_JSON` | A JSON object of PyMySQL connection options |

Use `--connection-env VARIABLE_NAME` to select a different environment variable. MySQL/MariaDB support a local `unix_socket`, or a host/port plus normal authentication/TLS options. PostgreSQL supports normal libpq authentication/TLS settings. The CLI reports connection failures without echoing DSNs or authentication messages.

Use the **same source snapshot** used for SQLite:

```sh
ahatadb build-server-set --engine postgresql --from-snapshot exports/integrated-small-final --prefix ahata_demo
ahatadb build-server-set --engine mysql --from-snapshot exports/integrated-small-final --prefix ahata_demo
ahatadb build-server-set --engine mariadb --from-snapshot exports/integrated-small-final --prefix ahata_demo
```

Each creates `ahata_demo_all`, `_core`, `_retail`, `_health`, `_media` and `_lite` in its respective server. Distribution metadata retains `Ahata`, `AhataCore`, `AhataRetail`, `AhataHealth`, `AhataMedia` and `AhataLite`. There are no foreign keys across these namespaces. Every projection preserves source keys, values and dataset ID; Lite has zero BLOB rows and identical other domain rows to Full.

```sh
ahatadb build-server --engine postgresql --from-snapshot exports/integrated-small-final --namespace ahata_full --module all
ahatadb validate-server --engine postgresql --namespace ahata_full
ahatadb validate-server --engine mysql --namespace ahata_demo_lite
```

Namespace names use 1–48 lowercase ASCII letters/digits/underscores, starting with a letter; a six-file prefix is limited to 38 characters. New namespaces only: **existing schemas/databases are never replaced**, and there is no native `--force` option. The database account needs creation privileges, table/index/view/trigger privileges and sufficient ownership to remove its failed new namespaces. PostgreSQL creates schemas, so it does not require `CREATE DATABASE` rights. Validation needs SELECT and visibility of the schema catalogue, views, triggers and routines; catalogue-hidden objects cannot silently count as a valid build.

## Transaction and completion policy

PostgreSQL creates its schema, native objects, rows and completion metadata in one transaction. A failed build rolls back that new namespace. MySQL/MariaDB DDL commits implicitly: the builder creates a fresh database, applies DDL with foreign keys/CHECKs enabled, loads InnoDB rows in a transaction and validates before committing completion metadata. On failure it removes the database that this invocation successfully created. It never drops an already-existing target.

A six-projection native build preflights all names and completes each projection independently. If a later projection fails, it removes earlier namespaces created by that set invocation. This is not a cross-database atomic DDL transaction. Wait for the completed report and validate the set's source IDs before using it. The SQLite staged-directory workflow retains its original atomic-file/directory behaviour.

Generation is a single writer into fresh namespaces. Native foreign keys, CHECKs, unique indexes and serial-edit trigger cases are tested. The Python validator remains responsible for whole-graph completeness and domain/timeline/financial consistency. Applications that introduce concurrent business edits must define their transaction/locking policy; these example schemas do not claim that arbitrary concurrent application workflows are proven correct. Use `validate-server --no-digest-check` after deliberate data edits to retain semantic/schema checks while relaxing original counts/digests.

## Native representations and enforcement

Explicit DDL is checked in under `schema/postgresql/`, `schema/mysql/` and `schema/mariadb/`, including each integration subdirectory. Builders execute those dialect files. The authoring utility `scripts/render_server_schemas.py` reads the audited canonical schema catalogue and emits native definitions; `--check` detects drift. It is not SQL sent unchanged to another engine. Native loading/validation does not open a SQLite database; SQLite is used only by authoring and independent conformance reference checks.

- IDs, money, scaled quantities and integer flags use signed **BIGINT**, with explicit source IDs and no serial/auto-increment allocation. Coordinates use **DOUBLE PRECISION/DOUBLE**, preserving Python/SQLite double precision.
- PostgreSQL text uses UTF-8 with `C` collation. MySQL/MariaDB use `utf8mb4` and case-sensitive, non-padding binary collations (`utf8mb4_0900_bin` / `utf8mb4_nopad_bin`). Unicode, case, accents and trailing spaces round-trip without normalisation.
- MySQL/MariaDB indexed/FK text is `VARCHAR(191)` to keep complete composite keys inside InnoDB index limits; overlong indexed text is rejected before connection. Unindexed text uses LONGTEXT. PostgreSQL uses TEXT, subject to its ordinary index limits. Text containing NUL is rejected by the portable server preflight. These bounds do not restrict generated profiles.
- Dates, UTC instants and JSON remain canonical text, retaining exact logical hashes. Native checks enforce the supported string/JSON shape; Python validation checks actual dates and cross-row chronology. JSON is not reserialized by JSON/JSONB storage.
- Payloads use PostgreSQL BYTEA and MySQL/MariaDB LONGBLOB. Length/hash/MIME/physical representation checks remain in the domain validator. Only actual source bytes are loaded, with no downloads or external cache references.
- Every canonical CHECK, FK, unique key, supporting index and trigger is emitted. PostgreSQL uses PL/pgSQL trigger functions. MySQL/MariaDB use native triggers and nullable generated guard keys for partial uniqueness. Guard columns are **invisible**; public views have explicit columns and match SQLite results.
- MySQL/MariaDB sessions require strict modes, foreign-key enforcement and CHECK enforcement. CHECK regexes use absolute, newline-safe guards without the backslash form affected by MySQL bug 112179. Negative cases test both lowercase and trailing-newline codes.

Native Full/Lite have 70 tables (66 domain + three shared metadata + `meta_backend`), 19 public views, 413 CHECKs and 89 triggers. PostgreSQL also has 89 trigger functions. `meta_build`, `meta_module` and `meta_table_digest` retain the shared source identity and projected logical digests. `meta_backend` records the native schema hash/version, catalogue fingerprint, actual server/driver versions, adapter code hash and optional-driver lock hash. This metadata is outside domain digests and does not change the canonical source ID.

The validator checks object inventory, the recorded catalogue fingerprint, source/config/module identity, exact logical row digests and domain semantics. Catalogue fingerprints detect subsequent object-definition changes, including changing a view body while retaining its name. This is build-integrity metadata, not a cryptographic signature against a database owner. Rebuild from the canonical source when changing server family, namespace or incompatible DDL, rather than editing provenance fields.

## Conformance workflow

Default tests remain offline; live tests require `AHATADB_TEST_SERVERS=1` and explicit **local** connection settings. They create randomly named fresh test namespaces and remove them afterward. Test socket guards permit only Unix sockets or loopback when live mode is enabled; external endpoints are rejected by the live fixture.

An optional disposable container lab is supplied in `config/servers.compose.yml`:

```sh
docker compose -f config/servers.compose.yml up -d --wait
export AHATADB_POSTGRES_DSN='host=127.0.0.1 port=55432 dbname=postgres user=postgres'
export AHATADB_MYSQL_JSON='{"host":"127.0.0.1","port":53306,"user":"root"}'
export AHATADB_MARIADB_JSON='{"host":"127.0.0.1","port":53307,"user":"root"}'
AHATADB_TEST_SERVERS=1 pytest tests/test_server_live.py -q
docker compose -f config/servers.compose.yml down --volumes
```

The lab uses isolated, disposable test services without passwords, with ports bound only to loopback; use normal connection authentication settings for your own servers. The local verification for this phase used private native Unix-socket instances, not Docker. CI adds the same three engine families as service containers; its updated workflow has not been run remotely.

For the actual small source and its completed SQLite set:

```sh
python scripts/check_server_conformance.py --engine postgresql --from-snapshot exports/integrated-small-final --sqlite-set databases/phase5-small --prefix verified_demo --report exports/postgresql-conformance.json
```

Repeat with `mysql` or `mariadb`. This builds six fresh namespaces, verifies their source identity and exact table values against SQLite, and compares every view's column order and normalised result multiset. Use `--use-existing` for a read-only recheck of namespaces already created with that prefix. Reports contain no connection credentials. Actual outcomes and remaining scope are in `phase6-validation.md`.

## Compatibility and remaining scope

Core/sibling/integration logical schemas and SQLite/source formats are unchanged. The Phase 5 source and SQLite files are retained, and native projections use that exact source ID. Original Media and clinical records are unchanged; existing Health scenario limits and internal-consistency scope remain in effect.

This adds source-driven native builders and native DDL, not engine backup/restore/migration tooling or an ORM. Use these builders to recreate distributions on a configured server. Larger streaming builds, additional versions/engines, report-specific PDF generation, external acquisition and an explicitly authorised public release remain future work.
