# Phase 4 — Ahata Health

Authorised by the owner on 17 December 2026. Health extends Core only, with wholly synthetic adult outpatient scenarios and original local codes. See `health-schema.md` for the full table dictionary, scenario/range rules, factual references, enforcement boundaries and limits. No external assets, real clinical records or restricted terminologies are used.

## Commands

```sh
ahatadb build --module health --profile small
ahatadb validate databases/AhataHealth.sqlite
sqlite3 databases/AhataHealth.sqlite < docs/health-examples.sql
```

Health uses base dependencies only; Pillow is unnecessary. Profiles `health-{tiny,small,medium}.toml` specify respectively 12/500/5,000 patients, 4/20/100 clinicians, 2/5/20 facilities, 24/1,000/10,000 encounters and 30/1,200/12,000 appointments. All use a 730-day history. `--health-config` accepts custom TOML; `--patients`, `--clinicians`, `--facilities`, `--encounters`, `--appointments` and `--history-days` override individual fields. The Core seed and explicit simulated date apply; Health has independent deterministic random streams.

Patients/clinicians must fit disjoint eligible Core adult pools; facilities must fit Core locations. Encounters cannot exceed twice the patient count, appointments cannot be fewer than encounters, and bookings require all three roles. History windows are 400–3,650 days. Infeasible roles/ages are rejected before Health records are assembled; bounded scheduling fails clearly if its available slots are exhausted. Generation and source validation remain in memory.

## One source, four modular distributions

```sh
ahatadb snapshot --module health --with-retail --with-media --profile small --output exports/health-small
ahatadb build --from-snapshot exports/health-small --module core --output databases/AhataCore.sqlite --force
ahatadb build --from-snapshot exports/health-small --module retail --output databases/AhataRetail.sqlite --force
ahatadb build --from-snapshot exports/health-small --module media --output databases/AhataMedia.sqlite --force
ahatadb build --from-snapshot exports/health-small --module health --output databases/AhataHealth.sqlite --force
```

The optional siblings are generated before Health. A source that includes Media requires the Media extra when it is read/validated, even for a Core or Health projection; use a Core+Health source for a base-only workflow. Without either switch a Health source contains just Core and Health. `--with-retail` is also supported for a Media source as before. A combined source preserves all original keys and sibling rows; the four files each project Core plus only their requested module. All carry the full source manifest and common dataset ID. This does not implement `Ahata.sqlite`, optional cross-module bridges or `AhataLite.sqlite`; those remain Phase 5.

Snapshot format 2 covers Core/Retail/Health sources without Media; format 3 is used whenever Media is present. Core schema and SQLite format are unchanged, and the previous supported Phase 2–3 snapshots/databases remain readable. When projecting a snapshot with several modules, pass `--module` explicitly; the default is Health if present, otherwise Media, Retail or Core. Use `--module media --without-blobs` for its existing metadata-only projection. Snapshot/export directories remain immutable.

Package version is `0.4.0.dev0`, with Health schema `0.1.0`. No dependencies or runtime locks changed for Health. New source IDs reflect the package's source-code hash; shared Core/Retail/Media logical rows and original Media bytes remain unchanged for matching configurations.

## Verification and remaining scope

Health tests include negative clinical and SQL cases, independent Decimal arithmetic, reference-boundary checks, multiple seeds/calendar dates, factual report checks, offline subprocess reproducibility, source round trips, sibling independence, shared-source projection and failed-build preservation. Installed-wheel checks exercise Core and Health without Pillow, then all four modules with optional Media dependencies. Executed results and the concrete database identity belong in `phase4-validation.md`.

The generated scenarios are internally checked software fixtures. Independent clinician review, broader clinical scenarios, standard terminology mappings, integration bridges, additional engines and release work remain future scope. Asset acquisition and publication remain on hold; no new commit or push is authorised.
