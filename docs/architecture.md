# Approved architecture

Status: approved 17 December 2026. All four modules, integration bridges and six distributions are implemented locally; PostgreSQL and MySQL/MariaDB native support is implemented in Phase 6; external acquisition and publication remain on hold. See `phase1.md` for implementation details.

## Repository structure

Retain the supplied project layout with a Python package for reusable code. The following shows the architecture layout; migrations, acquisition directories and subdivided test directories remain future scope. Root-level `generators/` becomes `src/ahatadb/generators/` to avoid ambiguous imports and to support packaging. SQLite DDL retains the requested `schema/core.sql` style; native engines have explicit dialect directories.

```text
AhataDB/
├── LICENSE
├── README.md
├── AGENTS.md
├── pyproject.toml                 # packaging, extras and tool settings
├── requirements/                # exact, hash-locked tested environments
├── .gitignore
├── .env.example
├── schema/
│   ├── core.sql
│   ├── retail.sql
│   ├── health.sql
│   ├── media.sql
│   ├── integration/             # retail_media.sql and health_media.sql
│   ├── migrations/              # immutable versioned changes by module
│   ├── postgresql/              # PostgreSQL, same logical model
│   ├── mysql/                   # MySQL dialect
│   └── mariadb/                 # MariaDB dialect
├── src/ahatadb/
│   ├── cli.py
│   ├── config.py
│   ├── model/                   # typed, backend-independent records
│   ├── generators/
│   │   ├── core.py
│   │   ├── retail.py
│   │   ├── media.py
│   │   └── health.py
│   ├── build/                   # snapshot, distribution projection, validation
│   ├── backends/                # SQLite and native sessions
│   └── assets/                  # separate acquisition and processing commands
├── assets/
│   ├── images/                 # ignored acquisition/derivative outputs
│   ├── video/
│   ├── audio/
│   ├── documents/
│   ├── evidence/               # reviewed, redistributable evidence only
│   └── provenance.json         # tracked, reviewed asset manifest
├── reference/                  # small authored lookup fixtures + provenance
├── config/                     # profiles and distribution definitions
├── scripts/                    # thin maintenance wrappers
├── databases/                  # ignored generated SQLite files
├── exports/                    # ignored snapshots, dumps and checksums
├── docs/
└── tests/
    ├── unit/
    ├── integrity/
    ├── consistency/
    ├── distributions/
    └── fixtures/               # tiny original offline fixtures
```

Runtime schema resources must be included in built packages, not resolved relative to the caller's working directory. Choose the packaging mechanism in Phase 1 and test an installed wheel outside the source checkout. The implemented `ahatadb` command builds, snapshots and validates Core, Retail, Media and Health; see the root README.

## Dependency boundaries

```mermaid
flowchart TD
  Core[Core: identity and organisation]
  Core --> Retail[Retail]
  Core --> Health[Health]
  Core --> Media[Media: metadata and optional payloads]
  Retail --> RM[Optional Retail–Media links]
  Media --> RM
  Health --> HM[Optional Health–Media links]
  Media --> HM
```

Arrows mean that the destination requires the source. Core contains no foreign keys to another module. No sibling module's base tables, views or triggers may reference another sibling. Optional bridge tables are included only when both endpoints are present. Thus a product image link lives in an integration table rather than a mandatory Media foreign key on a Retail product. Health reports contain their synthetic text in Health; an optional PDF representation can be linked in the integrated database. Retail and Health remain useful on their own.

Shared people and organisations use the Core identity model. `retail_customer` and `retail_supplier` can reference `core_party`; `health_patient` and `health_clinician` reference `core_person`. Being a clinician does not require being an Ahata employee. Product, clinical and media-specific attributes stay in their respective modules.

## Generation and assembly

```mermaid
flowchart LR
  Config[Validated profile + seed + simulated date]
  Fixtures[Versioned authored reference fixtures]
  Config --> Generate[Deterministic domain generators]
  Fixtures --> Generate
  Generate --> Snapshot[Canonical immutable source snapshot]
  Approved[Approved local asset manifest/cache] --> Snapshot
  Snapshot --> Project[Module selection + binary policy]
  Project --> SQLite[SQLite backend: schema + insert]
  SQLite --> Validate[Integrity + domain + distribution checks]
  Validate --> Files[Six database files + build report]
```

The optional asset input is a read-only local manifest and content-addressed cache. It is not a network client. Missing downloaded files must never trigger downloads implicitly. A metadata-only build remains available with zero assets; if a user explicitly requests payload integration and a required approved local file is missing or has changed hash, fail that build clearly.

1. Parse a TOML profile; validate counts, locale support, date ranges, relationships and output policies before generating rows. Config errors produce actionable messages.
2. Generate Core, then selected domain records in stable entity order. For a six-file release generate all modules once. A Core-only development run can omit all sibling generators.
3. Write an immutable intermediate snapshot: one UTF-8 canonical JSONL stream per table, sorted by stable primary key, with explicit schema and type information in its manifest. Use integers for monetary minor units and scaled decimal quantities where feasible. Binary content is represented by a SHA-256 reference into a local cache, not embedded in JSONL.
4. Validate the complete source snapshot before assembling databases. Compute its dataset identifier from the versioned configuration, generator and fixture identities, dependency lock identity and canonical table digests. Never include secrets or local absolute paths in public metadata.
5. Materialise each distribution from the same snapshot. Include dependency closure, applicable bridge tables, views and triggers. Keep every Core row in every distribution for the first release; do not attempt distribution-specific pruning.
6. Enable and verify foreign keys on each SQLite connection before transactions. Create the schema, insert deterministically and run checks. Assemble in temporary files. Do not disable integrity enforcement for speed.
7. Validate every completed file, close connections and atomically replace its destination. Publish a local build-set manifest only once all six files have passed; the manifest lists hashes so consumers can reject a partial/mixed set. Release-file publication is a later authorised action.

Build metadata tables, available in every distribution:

| Table | Proposed content |
| --- | --- |
| `meta_build` | Full source manifest and singleton `build_id = 1`, source `dataset_id`, distribution name, simulated date, config digest, generator identity and runtime/lock identities |
| `meta_module` | Included module name and schema version, including optional integration modules |
| `meta_table_digest` | Domain table name, row count and canonical logical SHA-256 for the materialised contents |

Exclude metadata tables from their own logical digest calculation to avoid recursive hashes. Operational timestamps and host paths belong in a separate local run log. Keep source snapshot identifiers identical across distributions while distribution names and table inventories differ. `PRAGMA user_version` can carry the SQLite format revision; per-module versions live in `meta_module`.

## Determinism and sizes

Use a fixed root seed and derive independent streams using a versioned SHA-256 encoding of `(root_seed, module, entity, purpose)`. Use explicitly seeded `random.Random` and Faker instances; never seed with Python's process-dependent `hash()`. Stable ordering and separate streams prevent a Media change from consuming Core randomness. Allocate party identifiers from predetermined Core blocks for people and organisations, recording the allocation scheme version. IDs need only be stable for the same configuration and generator version, not across size/profile changes.

The reproducibility contract is identical logical rows for the same configuration, simulated date, generator version, reference fixtures, approved asset manifest and pinned runtime/dependencies. [Faker warns that even patch updates may change generated output](https://faker.readthedocs.io/en/master/#seeding-the-generator), so seed alone is insufficient. SQLite file bytes and image compression output are not promised identical across runtime/library versions. Record logical digests and physical file hashes separately.

Bundled size profiles below configure generation; medium is not performance-qualified. Counts such as orders mean exact top-level counts; dependent item counts use documented bounded rules.

| Entity | tiny/CI | small/demo | medium |
| --- | ---: | ---: | ---: |
| People | 40 | 2,000 | 20,000 |
| Organisations | 8 | 40 | 200 |
| Employees | 20 | 300 | 2,000 |
| Retail customers | 20 | 1,000 | 10,000 |
| Products | 30 | 500 | 5,000 |
| Orders | 50 | 5,000 | 100,000 |
| Patients | 12 | 500 | 5,000 |
| Encounters | 24 | 1,000 | 10,000 |
| Original placeholder assets | 8 | 20 | 50 |
| Downloaded assets | 0 | 0 | 0 |

Profiles also explicitly set departments, locations, country/locale weights, clinician counts, invoice rules and all other generator inputs. Start with an explicit `as_of_date`, such as `2026-01-01`, rather than today's date. Numeric overrides are allowed only when dependency minima and identifier capacity remain feasible. Reject, for example, more unique patient identities than available people. Do not silently increase counts or exhaust Faker's uniqueness pool.

## International data and portability

Generate a person's name using a selected supported locale, and select address components using a coherent country/locality fixture. Names need not match residence or nationality. Preserve Unicode display forms, including mononyms, non-Latin text and diacritics. Store separate optional name components without requiring Western ordering. Use versioned, authored address templates; never geocode synthetic home addresses or contact generated people. Faker output is fictional generation and may coincidentally resemble real names or addresses.

Use a standard-library SQLite adapter initially, typed domain records, explicit SQL and transactions. Keep backend operations small: create/apply schema, insert records, project modules, validate and export. SQL remains dialect-specific; do not promise that one SQLite DDL file runs unchanged in PostgreSQL or MySQL. Later backends must preserve logical values, IDs, constraints, views and trigger behaviour, with backend conformance tests. Document MySQL and MariaDB compatibility separately.

Version schemas by module and keep migration files immutable once released. Initial development may rebuild disposable databases; public upgrade guarantees are decided before v1.0. Avoid an ORM or a large migration framework until a demonstrated requirement justifies one.

## Binary and Lite policy

Media separates `media_asset` metadata from optional `media_blob` payload records. Metadata includes size, expected hash, MIME type, origin, dimensions/duration and provenance identity. Original and derived representations have distinct identities with derivation links. BLOB rows contain actual bytes and a foreign key to the corresponding content hash; no requirement forces every metadata row to have a BLOB.

`Ahata.sqlite` and `AhataMedia.sqlite` embed every available source BLOB, consisting currently of original generated assets. With no downloads, both still work. `AhataLite.sqlite` retains exactly the integrated metadata and domain rows but has an empty `media_blob` table, including no thumbnails or other small BLOB payloads. This is a stricter, simpler interpretation of “without large binary assets”; record it as a review decision. A view reports availability by joining the payload table rather than storing a mutable availability flag in shared metadata. The files have no external cache-path dependency.

## Phase 4 implementation

Health uses 18 typed domain tables and an original versioned clinical catalogue, with Core-only relational dependencies. See `health-schema.md` and `phase4.md` for bounded scenario rules, source format compatibility and four-distribution commands. All clinical records are synthetic; consistency checks do not constitute clinical validation.

## Phase 5 implementation

See `phase5.md` for the three explicit bridge tables, six-file projection registry, immutable staged build sets and set-manifest validation. The integrated and Lite files share all domain rows except payloads. Existing module schemas and source formats are preserved. General educational report attachments reuse original documents; report-specific PDF rendering is future scope.

## Phase 6 implementation

Native DDL lives under `schema/{postgresql,mysql,mariadb}/`, with optional drivers and new-namespace builders consuming the existing canonical source. Native loading does not open SQLite. The schema-authoring tool and cross-engine conformance use SQLite as the independent reference. `meta_backend` records dialect/adapter/runtime/catalogue identities separately from the unchanged source. See `phase6.md` for representation limits, DDL transaction differences and conformance commands.

## Stable release baseline

Version 1.0.0 retains the implemented logical formats. See `compatibility.md` for support/rebuild policy and `release.md` for reviewed packages and verification. Release preparation is local; publication remains separately authorised.
