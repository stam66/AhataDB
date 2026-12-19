# AhataDB contributor and agent instructions

## Current stage and authority

The owner authorised v1.0 release preparation and subsequently explicitly requested a GitHub release with downloadable assets. Creating the v1.0.0 tag/release, uploading the reviewed assets, and the necessary CI/documentation fixes and pushes are authorised. Keep the repository visibility unchanged. Further releases, package-index publication and external asset acquisition require separate authorisation. Follow `docs/release.md` and preserve existing development artifacts. The package version is 1.0.0; logical schema/source revisions remain independent.

The owner approved the architecture on 17 December 2026 and authorised Phases 1–6, including PostgreSQL and MySQL/MariaDB schemas, builds from the same source and conformance tests. The owner has configured and pushed `stam66/AhataDB`; work remains local unless another push is explicitly requested. Asset acquisition remains on hold. Read `README.md`, `docs/review.md`, `docs/architecture.md`, `docs/core-schema.md` and `docs/testing.md` before changing the design or implementing features.

- Architecture approval is recorded in `docs/review.md`. Proceed with Phase 6 implementation within that approved design; do not ask for that approval again.
- Do not begin bulk asset acquisition or publish to GitHub or another external service without explicit owner authorisation. Architecture approval alone does not authorise these activities.
- Routine local documentation edits and checks need no additional approval. Do not invent approval steps for work already authorised.
- Copyright holder: **Stamatis Kapetanakis**, confirmed 17 December 2026. Preserve the standard MIT licence; document scope separately rather than changing its text.

## Project requirements

- Keep Core independent. Retail, Health and Media depend on Core; cross-module links belong to optional integration schemas.
- Generate each distribution from one canonical source snapshot. Preserve shared keys and data. Do not regenerate separately per distribution or silently renumber keys.
- Use Python, SQLite and Faker initially. Pillow belongs to optional media processing. Keep generator records independent of SQL backends.
- Use explicit seeds, deterministic identifiers and an explicit simulated date. Pin the reproducible environment. No use of wall-clock time or Python's process-randomised `hash()` for generated content.
- Enable and verify SQLite foreign keys on every application connection, before transactions. Prefer explicit constraints and transactions. Use parameterised queries.
- All personal and clinical records must be synthetic. Never import production personal records, scraped identities or proprietary example databases.
- Never connect photographs of real identifiable people to fictional persons, employees, customers, clinicians, patients or clinical records. Use original non-identifying placeholders for such links.
- External assets must be verified as CC0 against original sources and approved manually. Keep machine-readable provenance, evidence hashes, original hashes and derivative lineage. Search metadata alone is insufficient.
- Relational builds, examples and default tests must work offline without external assets or API credentials.
- Never hardcode, commit, log or embed credentials. Use environment variables; `.env.example` contains names and empty values only.
- Preserve international names and Unicode. Do not require given and family names universally, assume fixed postal-code formats or infer clinical attributes from names or nationality.
- Do not claim clinical validation or use restricted clinical terminologies without checking redistribution rights. Health generation needs documented scenario rules and consistency tests.

## Implementation conventions after approval

- Follow `docs/naming.md`; keep backend-specific DDL under the planned schema layout.
- Put reusable Python code under `src/ahatadb/`; scripts should be thin wrappers. Add schema resources to package data when packaging is implemented.
- Start with the standard-library SQLite adapter. Add an ORM only when a concrete requirement justifies it.
- Reject invalid configuration before generation; cap uniqueness retries and report infeasible sizes clearly.
- Write output to temporary files, validate, close/checkpoint connections and replace completed outputs atomically. Preserve prior usable output on failure.
- Keep generated databases, downloads, caches, build snapshots and secrets out of version control. Track only small original fixtures and reviewed manifests/evidence that may be redistributed.
- Implement relevant checks in `docs/testing.md`. Test changes that affect integrity with negative cases as well as successful generation. Avoid tests that only restate documentation or implementation details.
- Run checks appropriate to each change; report actual commands and outcomes. Distinguish planned checks from executed checks.
- Update the design and review record when a significant architectural decision changes. Keep dependency lock updates explicit because they can change generated data.

Phase 1 commands (activate `.venv` first): `ruff check .`, `ruff format --check .`, `pytest -q`, `python -m build --no-isolation`, `ahatadb build --profile tiny`, `ahatadb validate databases/AhataCore.sqlite`. Use `--force` only when intentionally replacing a generated file. The README documents snapshot reuse and offline wheel smoke checks. Core and Retail are implemented. Use `ahatadb build --module retail` for Retail, and the README snapshot commands to project Core and Retail from one source. Media with original synthetic assets is implemented; Health is implemented with bounded adult scenarios, documented in `docs/health-schema.md` and `docs/phase4.md`; integrated/Lite distributions and staged six-file builds are implemented; see `docs/phase5.md`. External acquisition stays on hold. Use `ahatadb build --module health` for Health, `--module all` for the integrated file and `--module lite` for Lite. Build all six into a new directory using `ahatadb build-set`; verify using `ahatadb validate-set`. Media rules are in `docs/media-schema.md` and `docs/phase3.md`. Retail rules and format-2 development compatibility are documented in `docs/retail-schema.md` and `docs/phase2.md`.

Phase 6 rules: native engine support is documented in `docs/phase6.md`. Use optional hash-locked `requirements/servers.txt`; credentials remain in process environment variables. Native builds create new namespaces only and must never overwrite an existing schema/database. Run `python scripts/render_server_schemas.py --check`, default offline tests and opt-in local-server conformance when changing native code. Do not connect live tests to external or production endpoints. Source IDs and typed domain values must match the canonical snapshot; preserve the original SQLite set. The v1.0.0 GitHub release is authorised; additional publication and external asset acquisition remain on hold.
