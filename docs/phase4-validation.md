# Phase 4 verification — Ahata Health

Completed locally on 17 December 2026 in `~/Developer/AhataDB`. Existing Phase 2–3 work is preserved. Changes remain local and uncommitted; no external asset acquisition, GitHub push or publication was performed. The standard MIT licence retains the confirmed copyright holder, Stamatis Kapetanakis.

## Delivered

Health schema **0.1.0**, 18 typed domain tables, deterministic generator, original clinical catalogue, configurable profiles, semantic validator, three views, SQL examples, CLI/source projection and tests. `AhataHealth.sqlite` contains 34 tables (13 Core + 18 Health + 3 metadata), seven views, 33 named indexes and 41 triggers, excluding SQLite-created indexes.

Four bounded adult scenarios cover preventive care, established hypertension, established type 2 diabetes and minor lateral ankle sprain with recovery review. The small database has 500 synthetic patients, 20 clinicians, five facilities and 1,000 encounters, with 250 encounters per scenario. Its 1,200 appointments comprise 1,000 completed, 67 cancelled, 66 no-shows and 67 future scheduled bookings. No real clinical records, identifiable-person photographs or restricted terminology catalogues are used.

Scenario rules, assumptions, factual clinical references, units, precision and enforcement boundaries are documented in `health-schema.md`; reproducible commands are in `phase4.md`. Internal consistency checks are not independent clinical validation. The scenarios are not representative of disease prevalence or suitable for clinical decision-making.

## Executed checks

| Check | Result |
| --- | --- |
| Python 3.13.7 / SQLite 3.50.4 | **306 tests passed**, 19.61 seconds |
| Python 3.12.4 / SQLite 3.45.3 | **306 tests passed**, 20.80 seconds |
| Existing Core/Retail/Media tests | All 229 retained tests pass; 77 Health tests added |
| Clinical consistency | Ages, registration, local clinic hours/DST, non-overlap, visit status, onset/recovery/laterality, exact BMI, units/scales, lab ordering/results/flags, drug/dose/interval/course, administration distinction and factual reports checked |
| Negative cases | Wrong patient/clinician links, invalid dates, future clinical events, overlapping bookings, premature results/reports, unsupported units, incorrect renal/A1c values, contradictory doses/reports and unexpected preventive-visit medication rejected |
| Reproducibility | Isolated offline process matches source ID; multiple seeds, leap-day and other simulated dates pass; identity display-name edits do not change Health records |
| Shared source and regressions | Four projections share the full source ID; all 13 Core, 23 Retail and nine Media domain tables exactly match the preceding Phase 3 small files, including Media payload bytes |
| Source/export integrity | Typed snapshot round trip, configured counts, binary hashes and tracked/exported provenance correspondence pass; metadata-only Media projection has zero BLOB rows |
| Installed wheel outside checkout | Base-only Core **and Health** work without Pillow; then all four projections, standalone validation, metadata-only Media and original-file export pass with socket guards |
| SQLite 3.37.0 CLI + JSON1 | Small Health schema/data replay, foreign-key enablement, integrity/FK checks and view counts pass |
| SQLite 3.45.1 CLI | Small Health schema/data replay passes |
| Cross-runtime distribution read | Python 3.12 validates the small Health file generated on Python 3.13, including source identity and table digests |
| Output safety | Failed Health rebuild preserves the previous usable file; builders validate before atomic replacement |
| Packaging / Ruff / formatting / dependency consistency / Git whitespace | Passed locally |

The tests block network access in process; wheel and reproducibility checks install independent socket guards. Tiny and small builds were exercised. Medium profiles are configured but have not been benchmarked. Generation remains in memory. CI was updated for four modules but has not been run on GitHub for these local changes.

## Canonical source and distributions

- Package: **0.4.0.dev0**; Core schema **0.2.0**; Retail, Media and Health schemas **0.1.0**; SQLite format **2**.
- Canonical Phase 4 small source: `exports/health-small-final`.
- Source dataset ID: `5557d5cf84d8493242b88be08557e4cd05b2a07c358c97bf8ab8ba784bca34f3`.
- Seed: `20260101`; simulated date: `2026-01-01`; history: 730 days.
- Source runtime: Python 3.13.7, SQLite 3.50.4, Faker 40.69.0. Media uses the existing pinned Pillow 12.2.0 environment. No new dependencies or locks were required for Health.
- Sources without Media remain format 2; this combined source uses format 3 and content-addressed binary payloads. Previous supported Phase 2–3 source/database formats remain readable.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `databases/AhataCore.sqlite` | 1,060,864 | `68310a7966851ced5e259eebe7ac15e913b3e2967a3452d1fd9f8edc32561640` |
| `databases/AhataRetail.sqlite` | 8,081,408 | `b603c08316d40247c5bea6ee7b9a5de0f39039c94c2a6468f23f55477181b152` |
| `databases/AhataMedia.sqlite` | 1,474,560 | `316f584fce28c7dd77735ef5222bc5537183cf9c4b8c6e9737bd953b6c67df89` |
| `databases/AhataHealth.sqlite` | 3,993,600 | `56f21f76acfaaf428ea5e6208291beb538c02f42c35cea1197210d73fad3260a` |

Each file contains Core plus only its selected module, with the full source manifest and common dataset ID. No sibling-module SQL dependency is introduced. Physical file hashes are distinct from logical source identities. The preceding Core/Retail/Media files are backed up under `work/*-before-phase4.sqlite`. Machine-readable counts/hashes are in `exports/phase4-build-report.json`.

`assets/provenance.json` is refreshed for this shared source; it still describes the same 20 original assets and 28 representations, with unchanged content. The matching immutable asset export is `exports/health-original-media-final`. Media's zero-BLOB projection is `work/AhataMediaMetadata-phase4-final.sqlite`. Older immutable snapshot/export directories remain intact.

| Health table | Rows |
| --- | ---: |
| `health_patient` | 500 |
| `health_clinician` | 20 |
| `health_facility` | 5 |
| `health_condition_type` | 4 |
| `health_procedure_type` | 5 |
| `health_medication` | 3 |
| `health_observation_type` | 10 |
| `health_lab_test` | 2 |
| `health_appointment` | 1,200 |
| `health_encounter` | 1,000 |
| `health_diagnosis` | 1,000 |
| `health_procedure` | 1,250 |
| `health_prescription` | 375 |
| `health_administration` | 125 |
| `health_lab_order` | 250 |
| `health_lab_result` | 500 |
| `health_measurement` | 10,000 |
| `health_report` | 1,000 |

## Remaining scope

Phase 5 integration bridges, `Ahata.sqlite`, `AhataLite.sqlite`, broader clinical scenarios, independent clinical review, additional engines and public releases remain future work. External asset acquisition and publication stay on hold. No new commit, push or release was made.
