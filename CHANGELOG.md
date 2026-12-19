# Changelog

## 1.0.0

First stable AhataDB package and example dataset baseline.

- Core: international synthetic identities, organisations, employees, addresses, contacts, locations and validated hierarchies.
- Retail: orders, fulfilment, invoices, payments, discounts, inventory movements, returns, credits and refunds with reconciliation.
- Media: original synthetic image/audio/video/PDF assets, provenance, collections, tags, derivatives and optional BLOBs.
- Health: coherent bounded adult scenarios, appointments/encounters, observations/labs, medication and factual reports.
- Integration: optional product illustrations, non-identifying patient placeholders and clearly marked educational report attachments.
- Six SQLite distributions and PostgreSQL/MySQL/MariaDB projections from one immutable source, including zero-payload Lite.
- Reproducible pinned generation, validators, constraints, indexes, views, triggers and offline/live conformance suites.
- Hardened malformed source/configuration manifest handling so invalid input returns actionable errors.
- Updated optional Pillow from 12.2.0 to 13.0.0 following the release dependency audit; Media processor/lock identities and the release dataset ID reflect the new environment. Earlier development snapshots and SQLite artifacts are preserved.
- Added compatibility/support policy, third-party notices, machine-readable dependency inventory and verified release packaging.
- Corrected CI YAML parsing of the wheelhouse download command before GitHub publication.

See `docs/release.md` for commands, artifact definitions, executed verification and remaining scope. No external media or proprietary example database is incorporated. The standard MIT licence names Stamatis Kapetanakis.

## Development history

Phases 1–6 established the modules, integrated distributions and native backends. Their historical decisions and local verification records remain in `docs/phase*.md` and `docs/validation.md`. These were development baselines, not stable public releases.
