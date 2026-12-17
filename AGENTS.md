# AhataDB contributor and agent instructions

## Current stage and authority

The owner approved the architecture on 17 December 2026 and authorised Phase 1: project infrastructure and Ahata Core. Asset acquisition and publication remain on hold. Read `README.md`, `docs/review.md`, `docs/architecture.md`, `docs/core-schema.md` and `docs/testing.md` before changing the design or implementing features.

- Architecture approval is recorded in `docs/review.md`. Proceed with Phase 1 implementation within that approved design; do not ask for that approval again.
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

Phase 1 commands (activate `.venv` first): `ruff check .`, `ruff format --check .`, `pytest -q`, `python -m build --no-isolation`, `ahatadb build --profile tiny`, `ahatadb validate databases/AhataCore.sqlite`. Use `--force` only when intentionally replacing a generated file. The README documents snapshot reuse and offline wheel smoke checks. Retail, Media, Health and integrated distributions remain unimplemented.
