# Phase 1 verification

Historical Phase 1 report. The owner subsequently configured/pushed the remote and authorised Retail. Current Phase 2 results and format compatibility are in `phase2-validation.md`.

Verified locally on 17 December 2026. Repository: `~/Developer/AhataDB`. Architecture approval and Phase 1 authorisation are recorded in `review.md`.

## Executed checks

| Check | Result |
| --- | --- |
| Python 3.13.7 / SQLite 3.50.4 | 79 tests passed in 3.22 seconds |
| Python 3.12.4 / SQLite 3.45.3 | 79 tests passed in 3.29 seconds |
| Ruff lint | Passed |
| Ruff formatting | 38 Python files already formatted |
| Dependency consistency (`pip check`) | Passed |
| Source archive and wheel (`python -m build --no-isolation`) | Passed; wheel built from source archive |
| Fresh isolated wheel installation, outside checkout | Passed with hash-verified offline runtime installation, blocked sockets and matching source/wheel dataset IDs |
| Fresh-process generation | Matching logical dataset identities in separate processes/directories |
| SQLite 3.37.0 CLI with JSON1 | Core schema creation and tiny-data replay passed, with FK enforcement, integrity checks and view counts |
| Installed SQLite 3.45.1 CLI | Core schema creation and small-data replay passed |
| Small Core database | Integrity, FKs, schema, dates, subtype completeness, graph/manager rules, metadata and digests passed |

SQLite 3.37.0 was compiled only for local compatibility verification from official source. Its `sqlite3.c` SHA3-256 matched the release-page value `a202a950ab401cda052e81259e96d6e64ad91faaaaf5690d769f64c2ab962f27`. The source/binary remain ignored under `work/`; they are not project assets or release contents. This was a CLI schema/data test, not a claim that the Python adapter was exercised with a 3.37 runtime.

The default test suite blocks network calls for the session. Subprocess reproducibility and wheel checks apply separate socket guards. Dependency installation and fetching SQLite test-tool source were setup operations, separate from offline database generation. No media candidates were discovered or acquired.

## Generated database

`databases/AhataCore.sqlite` was assembled from the immutable `exports/core-small` source snapshot. `databases/AhataCoreTiny.sqlite` is also available locally for fast experiments. Generated files are excluded from Git.

- Simulated date: `2026-01-01`.
- Seed: `20260101`.
- Dataset identity: `9e83c1097b1e5ab36637f4244cd4ee8e17533588d4b794c289507afb25771b9f`.
- Main database SHA-256: `8ebe3ca694e89c7127010d073bc2516908dd87c8d244dfaed8450d8a6ea6969e`.
- Main database size: 1,028,096 bytes.
- Schema objects: 16 tables (13 domain + 3 metadata), 4 views, 16 explicitly named indexes and 20 triggers, plus SQLite-created indexes for primary/unique keys.
- Runtime: Python 3.13.7, SQLite 3.50.4, Faker 40.69.0.

| Domain table | Rows |
| --- | ---: |
| `core_country` | 5 |
| `core_currency` | 4 |
| `core_country_currency` | 5 |
| `core_subdivision` | 5 |
| `core_party` | 2,040 |
| `core_person` | 2,000 |
| `core_organisation` | 40 |
| `core_address` | 1,880 |
| `core_party_address` | 2,040 |
| `core_contact_point` | 1,795 |
| `core_location` | 80 |
| `core_department` | 120 |
| `core_employee` | 300 |

A machine-readable local build report is saved at `exports/phase1-core-build.json`. SQLite physical hashes and logical dataset identities have different purposes; only logical equality is promised within the pinned generation environment.

## Remaining scope

Retail, Media, Health, integration bridges and the other five distributions are future phases. The initial generator is in-memory and models an organisational snapshot rather than full employment history. The validator checks subtype completeness and cross-row rules that SQLite constraints alone do not guarantee.

CI configuration targets Python 3.12/3.13 on Linux and macOS. GitHub CI has not run; the remote repository has not been created. No Git remote was configured, no commit or push was made, no assets were acquired and nothing was published. The intended future GitHub destination is `stam66/AhataDB`.
