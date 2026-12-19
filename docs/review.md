# Architecture review

Prepared 17 December 2026. **Decision: approved by the owner on 17 December 2026.** The confirmed copyright holder is Stamatis Kapetanakis; that decision is complete and the MIT licence has been finalised.

## Approved decisions

| Decision | Recommendation | Consequence |
| --- | --- | --- |
| Repository | Use the supplied top-level structure, moving reusable generators into `src/ahatadb/generators/` | Reliable imports and packaging without duplicate generator entry points |
| Identity | A shared `core_party` parent with person and organisation subtypes | Customers and suppliers can be people or organisations; persons can also be employees or patients |
| Core scope | Thirteen domain tables plus three build metadata tables | A compact organisational snapshot; employment and organisation history can follow later |
| SQL conventions | Singular snake_case tables with module prefixes; explicit integer IDs | Easy cross-module queries and stable IDs across distributions |
| SQLite baseline | SQLite 3.37+ using STRICT tables; Python 3.12+ proposed | Types are enforced; older SQLite consumers cannot open the schema normally |
| Module dependencies | Core is the only mandatory shared dependency | Retail, Health and Media distributions remain independently usable |
| Distribution source | One immutable generated snapshot, then projection into each file | Common records are identical across all six distributions |
| Lite | Exclude every BLOB payload row, retain asset metadata and payload table | Simple, predictable size reduction without a second relational model |
| Reproducibility | Logical data equality in a pinned environment; fixed simulation date | No unsupported promise of byte-identical SQLite files across engines or versions |
| Asset pipeline | Separate opt-in acquisition and human approval; zero-network builds | Downloaded assets cannot become an implicit build dependency |

The [Core proposal](core-schema.md) describes the tables and enforcement boundaries in detail. In particular, subtype completeness is checked before commit by the builder and by validation, rather than being falsely described as an ordinary foreign-key guarantee.

## Original review baseline

The original review package contained project documentation, `AGENTS.md`, standard `LICENSE`, `.gitignore`, an empty-credential `.env.example` and an empty machine-readable provenance manifest. At that review baseline, no executable database schema, Python generator, packaging configuration, CLI, CI workflow or release had been created. Phase 1 implementation now follows the recorded approval; see `phase1.md`. The local interpreter was checked with a disposable in-memory SQLite capability probe only.

## Recorded review outcome

The owner approved the proposed architecture and authorised Phase 1: infrastructure, Core schema, generator and tests. The repository location is `~/Developer/AhataDB`; the intended future GitHub repository is `stam66/AhataDB` (not yet created). Asset acquisition, GitHub repository creation and publication remain on hold.

## Phase 2 authorisation

The owner reported that the remote was configured and pushed to `stam66/AhataDB`, and authorised Phase 2: Retail schema, generator, tests and `AhataRetail.sqlite`. Asset acquisition remains on hold. No additional push is requested.

## Phase 3 authorisation

The owner authorised the Media schema, generator, tests and `AhataMedia.sqlite`, using original synthetic assets. Existing uncommitted Phase 2 work is retained. External asset acquisition and new publication remain on hold.

## Phase 4 authorisation

The owner authorised the Health schema, generator, tests and `AhataHealth.sqlite`, using clinically coherent synthetic records. Existing local Phase 2–3 changes are retained. Health remains dependent only on Core. The initial scenarios are bounded adult preventive care, established hypertension, established type 2 diabetes and uncomplicated ankle sprain with review. Original local clinical codes avoid redistributing restricted terminologies. Internal consistency tests do not constitute independent clinical validation. External asset acquisition and publication remain on hold.

## Phase 5 authorisation

The owner authorised `Ahata.sqlite`, `AhataLite.sqlite`, integration bridges, tests and generation of all six distributions from one source. Local Phase 2–4 work is preserved. Optional bridges link product illustrations, non-identifying synthetic patient placeholders and general educational documents attached to reports. Educational attachments retain their original general-purpose content; clinical report text remains in Health. Lite retains every integrated relational row and bridge and excludes all BLOB payload rows. Six-file builds are staged and validated before exposing a completed directory; its manifest binds filenames, sizes, hashes and shared source identity. External acquisition and publication remain on hold; this is local development, not a v1.0 release.

## Phase 6 authorisation

The owner authorised PostgreSQL and MySQL/MariaDB support, including native schemas, generation from the same canonical source and conformance tests. Existing local work and SQLite distributions remain intact. Native builds target fresh namespaces only, with no replacement of existing databases/schemas. PostgreSQL uses transactional DDL; MySQL/MariaDB use new isolated databases, transactional InnoDB data loading and cleanup of only namespaces created by that build. Native metadata records adapter/schema identities separately from the unchanged source identity. Private local test instances do not modify existing database services. Asset acquisition and publication remain on hold; no commit, push or public release is authorised.

## v1.0 release preparation authorisation

The owner authorised review of all modules, fixes, updated documentation and local release packages. This includes updating a vulnerable optional dependency and recording the resulting source/encoder identities. Publication, pushes/tags and external asset acquisition remain on hold. Stable compatibility and support decisions are documented in `compatibility.md`; no in-place migration or clinical validation is claimed.

## v1.0 GitHub publication authorisation

The owner explicitly requested creation of the release with downloadable assets. The v1.0.0 GitHub tag/release, asset uploads and necessary CI/documentation fixes and pushes are authorised. Keep repository visibility unchanged. Package-index publication, further releases and external acquisition remain outside this request. The original pre-publication verification reports remain historical records; GitHub metadata records the publication.
