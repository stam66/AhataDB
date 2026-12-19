# AhataDB 1.0.0 — release review and verification

Prepared locally on **18 December 2026** in `~/Developer/AhataDB`. All four modules, integration bridges, the six SQLite distributions and all three native backends have been reviewed. Version 1.0.0 packages are generated locally; publication, Git pushes/tags and external asset acquisition have not been performed. The confirmed MIT copyright holder remains **Stamatis Kapetanakis**.

## Review and fixes

- **Core:** hierarchy/subtype completeness, organisation-scoped relationships, employment chronology, Unicode, international fixtures and repeatable generation remain consistent.
- **Retail:** order/invoice arithmetic, discounts/tax rounding, allocation/refund limits, fulfilment/return chronology and inventory reconciliation pass, including negative integrity cases.
- **Media:** original raster/vector, audio, video and PDF fixtures pass physical metadata, content-hash and provenance validation. Raster probes now restrict decoding to the declared PNG/JPEG format. The tracked asset manifest has been updated to the release source.
- **Health:** bounded adult scenarios, scheduling, diagnosis/procedure coverage, medication timing/doses, measurements/lab flags and factual reports pass their consistency checks. No clinical-validation claim is added.
- **Integration and distributions:** safe product illustrations, patient placeholders and general educational attachments preserve sibling independence; all shared rows/IDs match; Lite has zero payloads.
- **Public input handling:** malformed snapshot/configuration manifest shapes now produce clear validation/CLI errors instead of attribute tracebacks. Legacy format-1 input still receives an explicit regeneration message.
- **Release engineering:** stable package metadata, compatibility/rebuild policy, changelog, third-party licence texts/inventory, current instructions and a staging/checksum packager are included. Packaging rejects stale wheel resources, mixed source identities, existing destinations and unsafe archive paths.

The dependency audit found advisories affecting the former Pillow 12.2.0 pin. Optional Pillow was updated to **13.0.0**, and Media/development locks were regenerated deliberately using Python 3.12. Required Faker and optional native-driver pins remain unchanged. Upstream fixes are documented in the [Pillow 13.0.0 release](https://github.com/python-pillow/Pillow/releases/tag/13.0.0). A repeat runtime/optional dependency scan reports **zero known vulnerabilities across nine pinned packages**. This is point-in-time advisory matching, not a security guarantee; it excludes development tools and separately installed server binaries.

## Exact source and data

Dataset ID:

`bddb09973300df297557b90cbb4367bcf0de6c4db15b0f2e0137cb10139464b9`

The small release source is `exports/v1.0.0-source`, projected into `databases/v1.0.0`. Seed **20260101** and simulated date **2026-01-01** are unchanged. Source runtime is Python **3.13.7**, SQLite **3.50.4**, Faker **40.69.0** and Pillow **13.0.0**; complete encoder and dependency-lock identities are in the source/verification manifests. Two independent small generations have equal complete snapshots and dataset IDs.

| Source entity | Count |
| --- | ---: |
| People / organisations / employees | 2,000 / 40 / 300 |
| Customers / products / orders | 1,000 / 500 / 5,000 |
| Patients / clinicians | 500 / 20 |
| Appointments / encounters | 1,200 / 1,000 |
| Original assets / representations / payload rows | 20 / 28 / 28 |
| Embedded payload bytes | 247,733 |
| Product / patient / report asset links | 572 / 500 / 1,000 |

Compared with the Phase 5 source, Core, Retail, Health, integration rows and **all payload bytes are unchanged**. Only `media_provenance` and `media_representation` domain tables differ, recording the updated processor/lock environment. Code/version and provenance identities produce a new release source ID. The previous Phase 5 source and all six original SQLite files remain unchanged.

Core schema remains **0.2.0**; sibling/integration schemas **0.1.0**; SQLite format **2**; source formats **2/3**; native dialect **0.1.0**. See [compatibility policy](compatibility.md).

## Executed verification

| Check | Result |
| --- | --- |
| Python 3.13.7 / SQLite 3.50.4 offline suite | **399 passed**, 81 native cases skipped by default |
| Python 3.12.4 / SQLite 3.45.3 offline suite | **399 passed**, 81 native cases skipped by default |
| Live native suite on each Python version | **79 passed**, two capability-specific skips per run |
| Installed wheel on both Python versions | Base-only Core/Health and all six SQLite projections, staged set, metadata-only Media and export pass outside checkout without network |
| Installed native wheel on both Python versions | All six projections build/validate on PostgreSQL, MySQL and MariaDB outside checkout, with local-only connection guards |
| Actual small native set | **18 projections**, **702 typed table comparisons** and **198 view comparisons** match the same source and SQLite reference |
| Minimum SQLite 3.37.0 CLI with JSON1 | All **six actual small files** replay schema/data, FK/integrity checks and view counts successfully |
| Seed/date/history review | All **18 combinations** pass: six seeds, dates including 1900 and leap day, and 400/730/3,650-day Health windows |
| SQL examples and views | Every applicable supplied SQL example and every public view executes on all six small files; **90 example statements** in total |
| Negative/failure cases | Existing module regressions retained; 16 malformed-input and eight release-packaging cases added |
| Package checks | Wheel/current-code resources and source-package freshness checked; wheel and sdist pass `twine check`; ZIP CRC, inventory and SHA-256 checks pass |
| Other checks | Ruff/formatting, native DDL drift, Git whitespace, documentation links and both environments' `pip check` pass |

The two live skips are PostgreSQL/MariaDB instances of the MySQL-only per-CHECK `NOT ENFORCED` case. Every database family runs the shared conformance checks.

| Native engine | Exercised version | Projections |
| --- | --- | ---: |
| PostgreSQL | 17.12 (Postgres.app) | 6 |
| MySQL | 8.4.8 | 6 |
| MariaDB | 11.8.10-MariaDB | 6 |

Native Full/Lite each have 70 tables, 19 public views, 413 CHECKs and 89 triggers; PostgreSQL also has 89 trigger functions. The extra native metadata table records adapter/catalogue/driver identity. Native tests cover constraints/triggers, Unicode/64-bit precision, primary uniqueness, cycles, schema tampering, blob hashes, Lite exclusion, no-asset sources and safe failed-build cleanup.

All three private Unix-socket test servers have been stopped after verifying their data directories. Existing user server instances were not changed. Their private development data directories remain under ignored `work/p6/`; no server binaries/data directories or credentials enter a release package.

## Packages and remaining scope

[Release instructions](release.md) describe the SQLite, source-data and native ZIPs, wheel, source distribution, `release-manifest.json` and `SHA256SUMS`. ZIPs include licences, dependency notices, original-asset provenance, examples and machine-readable verification/comparison reports. The release directory's manifest records the exact artifact hashes. Checksums detect changes but are not signatures.

Local checks ran on macOS. The updated Linux/macOS CI configuration has not run remotely. Minimum SQLite verification used its CLI; the Python adapter was tested on the two recorded SQLite runtimes. Medium performance is not qualified and loading remains in memory. Additional native versions, streaming, migrations, concurrent business workflows, report-specific PDF rendering, external acquisition and publication remain outside this release. All personal/clinical records and assets are synthetic; software consistency tests do not constitute independent clinical validation.

## 1.0.1 addendum

The sections above are the record for 1.0.0. Version 1.0.1, prepared on **19 December 2026**, changes one thing in generated data: yen prices are multiplied by 100 (see the [changelog](../CHANGELOG.md)). Dataset ID: `931beb9412f24a0ffac229b3e36ea3f717b80ccf9f429b9f4d32bef622ce6985`.

Compared with the 1.0.0 integrated database, 11 of 66 table digests differ, all Retail: `retail_product_price`, `retail_order`, `retail_order_item`, `retail_order_item_discount`, `retail_invoice`, `retail_invoice_item`, `retail_payment`, `retail_payment_allocation`, `retail_credit_note`, `retail_credit_note_item` and `retail_refund`. Every non-yen price is identical, and every yen price is exactly 100 times its 1.0.0 value. Core, Health, Media and integration tables, row counts, schemas and formats are unchanged. Dependency locks are unchanged; the dependency audit was not repeated.

Re-run for 1.0.1 on macOS with the same seed, simulated date and runtimes: lint, format and native-schema drift checks; the offline suite (400 passed, 81 native skips) and the live suite (79 passed, 2 capability skips) on Python 3.13.7 and 3.12.4; an independent second generation, byte-identical to the release source; `validate-set` on the six SQLite files; replay of all six through the SQLite 3.37.0 CLI; conformance of all 18 native projections on PostgreSQL 17, MySQL 8.4.8 and MariaDB 11.8.10 against the SQLite set; and the installed-wheel smoke checks on Python 3.13. The scenario-combination sweep, module review and Python 3.12 installed-wheel checks recorded for 1.0.0 were not repeated. Exact results are in the release's `verification.json`.
