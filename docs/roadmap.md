# Development roadmap

The architecture was approved on 17 December 2026. All four modules, integration bridges and six database distributions are implemented locally; executed checks are recorded in `validation.md`, `phase2-validation.md`, `phase3-validation.md`, `phase4-validation.md`, `phase5-validation.md` and `phase6-validation.md`. External acquisition remains on hold. Phase numbers describe dependency order; releases and asset downloads retain separate authorisation requirements. No dates or performance commitments are implied.

| Phase | Deliverables | Acceptance criteria |
| --- | --- | --- |
| 0 — Design review | Documentation, Core relational proposal, contributor policy, environment report, MIT licence | Owner reviews the architecture decisions; copyright holder confirmed (complete: Stamatis Kapetanakis) |
| 1 — Infrastructure and Core | Python package and CLI scaffold, locked environment, validated size profiles, authored reference fixtures, Core DDL/generator, metadata, `AhataCore.sqlite`, local CI configuration | Tiny and small profiles build offline; negative constraint tests and hierarchy/subtype validators pass; two isolated tiny builds have equal logical digests; installed package can find SQL resources |
| 2 — Retail | Customers/suppliers, products/categories, orders/items, invoices/payments, warehouses/stock movements, discounts, returns/refunds; `AhataRetail.sqlite`; tutorial queries | Monetary rounding is documented; invoice, payment and refund allocations reconcile; inventory reconciles to movements; return quantities do not exceed fulfilled quantities; realistic multi-currency examples and edge cases pass |
| 3 — Media and optional acquisition | Metadata/BLOB separation, collections/tags, provenance, original offline image/audio/video/PDF fixtures, `AhataMedia.sqlite`, separate Openverse discovery/approval/cache pipeline | Metadata-only build works without network; approved local payload bytes match hashes; all external assets have verified CC0 evidence and manual approval; rejected/unverified candidates cannot be embedded; no bulk run without explicit authorisation |
| 4 — Health | Synthetic patients/clinicians, appointments/encounters, diagnoses/procedures, prescriptions/medication administration, labs, measurements, text reports; `AhataHealth.sqlite` | Versioned scenario rules enforce timeline, age, unit and reference-range consistency; prescription and administration distinguished; no imported personal records or restricted terminology; generated scenarios receive documented review without claiming clinical validation |
| 5 — Integrated database and v1.0 preparation | Integration bridges, all six distributions, Lite policy, example query catalogue, build manifests/checksums, documentation and licence/provenance bundles | Common rows match across distributions; every file passes integrity/domain checks; no absent-module references; Lite has zero BLOB rows; full build is reproducible logically; release checklist complete |
| 6 — Additional engines and public releases | PostgreSQL and MySQL/MariaDB dialects, conformance suite, export/import tooling, authorised public release | Same source snapshot preserves logical values and relationships; constraints tested per engine/version; publication proceeds only after explicit authorisation |

## Priority decisions within modules

Retail should become the first complete teaching example after Core. Start with order-to-invoice-to-payment flows and an inventory movement ledger; derive balance views rather than independently generating inconsistent stock totals. Add discounts and partial returns/refunds with defined allocation rules. Keep accounting precision explicit, and avoid suggesting that synthetic tax examples establish legal correctness.

Media starts with original non-identifying assets and metadata. Discovery automation is useful infrastructure, but it does not authorise acquisition runs. Openverse provides image/audio discovery; generated or manually supplied original video and PDF fixtures cover other asset types initially. Do not assume Openverse supplies every media category.

Health follows documented synthetic scenario templates. Names, addresses and nationality must not determine clinical conditions. Use an original, explicitly illustrative terminology catalogue initially; established clinical coding systems require individual redistribution checks before inclusion. Include useful normal and abnormal examples, but no assertion that the dataset is suitable for diagnosis or clinical decisions.

## Release readiness

Before any public release, assemble the exact reviewed build, tests, SQL examples, source snapshot identity, dependency lock, licence files, asset manifest, redistributable provenance evidence and distribution checksums. Clearly mark all personal/clinical content as synthetic in documentation and build metadata. Decide migration compatibility and support policy before naming a release v1.0. Preparing these materials is distinct from publishing them.

Phase 6 native PostgreSQL/MySQL/MariaDB implementation and local conformance are complete. Additional version/engine coverage, performance/streaming work and a public release remain separate future work. Publication and acquisition stay on hold.

## v1.0 preparation

The owner authorised local v1.0 review and packaging. The implementation baseline includes all modules and native engines. `release.md` records the exact artifacts and executed checks; `compatibility.md` defines the first stable interface and rebuild policy. External discovery/acquisition, medium performance qualification, additional engine/version coverage, report-specific PDF rendering and publication remain outside this release preparation.
