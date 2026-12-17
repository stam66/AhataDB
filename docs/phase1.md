# Phase 1: infrastructure and Ahata Core

Authorised 17 December 2026 in the local repository `~/Developer/AhataDB`. The intended remote is `stam66/AhataDB`; it has not been created or configured. Asset acquisition and publication remain on hold.

## Implementation

- Python package/CLI, explicit custom TOML configuration and tiny/small/medium profiles.
- Thirteen immutable typed Core record types and three SQLite metadata tables.
- Canonical [`schema/core.sql`](../schema/core.sql), STRICT typing, composite foreign keys, partial unique indexes, immutable primary keys/party kinds, and insert/update cycle guards.
- Four directory/hierarchy/address views, with a fixed simulated date for active employment.
- Faker-based names across weighted locales, optional name components, original international address templates, shared addresses and optional synthetic contacts.
- Independent SHA-256-derived random streams, explicit IDs and recorded source/runtime/lock identities.
- Canonical JSONL source export/import; hash, ordering, count and semantic verification; immutable exports.
- Atomic local SQLite assembly with validation before commit and verification through a fresh connection before replacing output.
- Read-only validator for schema, SQLite integrity/FKs, subtype completeness, hierarchies, real dates, employment chronology, time zones and digests.
- Hash-locked runtime/development dependencies, sdist/wheel packaging, offline wheel smoke test and local CI configuration.

## Packaging decision

Setuptools maps root `schema`, `reference`, `config` and `requirements` directories into resource packages `ahatadb.schema`, `ahatadb.reference`, `ahatadb.profiles` and `ahatadb.requirements`. This preserves the approved repository layout and one canonical copy of each data file. `importlib.resources` resolves them in both editable installs and ordinary wheels; no current-working-directory lookup is used.

## Important boundaries

Core represents one organisational snapshot, with employment start/end dates. Rehire episodes and historical reporting lines remain deferred. Employee generation currently uses distinct people, one employer per generated employee, and at most one employment summary per person/employer in the schema. The schema allows a person to work for different employers.

Parent-party subtype completeness is validated before commit; arbitrary external SQL can temporarily leave incomplete parents. Dates have SQL format checks and Python calendar validation. Manager activity is checked at the configured simulated date. Country/locality fixtures are small authored examples, with custom subdivision codes rather than a comprehensive standards catalogue.

The minimum SQLite feature baseline is 3.37 with JSON functions enabled (JSON1 is a compile-time option on older builds). The adapter checks capabilities explicitly. CLI replay testing can use a separately installed executable:

```sh
python scripts/check_sqlite_cli.py databases/AhataCore.sqlite --sqlite /path/to/sqlite3
```

This script creates the schema and replays actual generated rows in the chosen CLI's in-memory database with foreign keys enabled, then checks integrity, FKs and view counts. It performs no downloads.

## Validation results

Local execution results and generated-file identifiers are recorded in [`validation.md`](validation.md). CI is configured for Python 3.12/3.13 on Linux/macOS but has not run on GitHub. Retail, Health, Media, asset acquisition and integrated distribution generation are not implemented in this phase.
