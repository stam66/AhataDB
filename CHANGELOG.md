# Changelog

## Unreleased

- Media schema 0.2.0: every person and organisation now has a picture. New `avatar` and `portrait` asset kinds, `media_party_avatar` table and `vw_media_party_avatar` view. People get one of 93 AI-generated portraits packaged in `assets/portraits` (52 formal for employees, 41 casual for everyone else); organisations get a drawn emblem. Portraits are paired with given names using the Faker male/female name lists; no sex or gender is stored. Portraits depict no real person and carry `source_kind = ai_generated`, a new provenance value. Media profiles gain `formal_portraits`, `casual_portraits`, `organisation_avatars` and `person_avatars` (drawn figures, used instead of portraits when set). Sources and databases built with Media 0.1.0 must be regenerated. Full databases grow by about 2.4 MB.
- Assets: `ahatadb discover-assets` and `ahatadb review-asset` find Openverse CC0 image candidates and keep a local review ledger. No external content is fetched into, or referenced by, any dataset.

## 1.0.1

- Retail: yen prices were 5–150 yen, the same numeric range as pounds or euros. Prices are now multiplied per currency (`price_multipliers` in `reference/retail.json`, JPY × 100). This changes generated JPY prices and every amount derived from them; all other rows are unchanged. The Retail fixture hash, table digests, dataset ID and release databases therefore differ from 1.0.0. Schemas and formats are unchanged.
- Docs: `docs/environment.md` and `AGENTS.md` rewritten as project documentation.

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
