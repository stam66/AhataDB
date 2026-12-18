# Testing strategy

This is the project-wide test strategy. Phase 1 implements Core unit, integrity, semantic, snapshot, CLI and failure-handling tests, plus wheel/SQLite CLI checks. See `validation.md` for executed results. Phase 2 adds Retail financial/stock reconciliation, source projection, configuration, money-allocation properties and negative consistency checks; see `phase2-validation.md`. Phase 3 adds original Media formats, BLOB/provenance integrity, safe exports, metadata-only and three-projection tests; see `phase3-validation.md`. Phase 4 adds bounded Health clinical rules, negative timeline/dose/lab/report cases, four-projection checks and base-only Health wheel verification; see `phase4-validation.md`. Phase 5 implements six-distribution equality, Lite exclusion, bridge safety, staged-set failure and set-manifest checks; see `phase5-validation.md`.

## Test layers

| Layer | Required evidence |
| --- | --- |
| Unit | Profile parsing, infeasible-count rejection, seed derivation, ID allocation, fixed-date handling, currency rounding and canonical serialization |
| Schema integrity | Each module creates in a fresh file; foreign-key enforcement reads back as enabled; positive and negative tests cover NOT NULL, CHECK, UNIQUE, FK and trigger behaviour |
| Source consistency | Validate typed records and every table relationship before projection; party subtype completeness, acyclic hierarchies, dates, locality rules and reference fixture coverage |
| Module scenarios | Retail ledger reconciliation, Health scenario rules, Media provenance and binary checks |
| Distribution | Dependency closure, table/view/trigger inventory, common-row equality, optional bridges and Lite payload exclusion |
| Reproducibility | Independent processes with the same pinned inputs produce equal canonical table digests; changed seeds change generated content while preserving invariants |
| Packaging and examples | Installed wheel finds SQL resources from outside the repository; documented sample queries execute on appropriate files |
| Failure behaviour | Invalid config, interrupted build, unavailable optional assets and corrupt payloads fail without replacing prior valid outputs |

## SQLite integrity and negative tests

Every generated file must return exactly `ok` from `PRAGMA integrity_check` and zero rows from `PRAGMA foreign_key_check`. Neither is a substitute for the other: [SQLite documents the checks separately](https://www.sqlite.org/pragma.html). All test connections must enable foreign keys explicitly, so tests cannot pass by accidentally leaving enforcement off.

Exercise both INSERT and UPDATE rejection paths for wrong-kind subtypes, duplicate primary contacts/addresses, same-organisation violations, invalid flags, direct self-links and multi-node cycles. Test that NULL optional links remain valid. A schema inventory test ensures expected STRICT tables, keys, indexes, triggers and views exist. Validate query plans for common employee, order and inventory queries on representative data without fragile exact-plan snapshots.

Cross-table invariants that SQLite does not fully enforce must have standalone validator tests that deliberately corrupt a small fixture. Missing party subtypes, invalid calendar dates and inactive managers are examples. Published databases should be accompanied by a validator users can run after editing them.

## Domain consistency

- **Core:** every party has exactly one matching subtype; all hierarchy graphs are acyclic; departments/managers/locations use the right organisation; employee dates follow birth dates and the declared snapshot policy; primary contacts/addresses satisfy the model; addresses use coherent country/subdivision components; configured locales and time zones are supported. At least one primary currency exists for each configured country.
- **Retail:** item amounts and discounts reproduce order and invoice totals using documented rounding; payments and refunds reference valid allocations/currencies; return quantities cannot exceed fulfilled quantities; refunded amounts cannot exceed permitted paid/credited amounts; balances reconcile to stock movements; status/date sequences are valid. Small fixtures include partial payments, partial returns and zero-decimal currencies.
- **Health:** appointments, encounters, diagnoses, procedures, prescriptions, administrations, labs, measurements and reports follow scenario timelines; units match quantities; reference ranges are scenario-specific; age-dependent rules use the simulated date. Tests verify synthetic scenario consistency, not clinical truth. Scenario review and limits must be documented.
- **Media:** every embedded external representation is verified CC0 and approved; hash/length/MIME checks match actual bytes; derivatives trace to originals; unknown licence status fails closed; no real-person photographs are linked to fictional identities; missing BLOBs remain valid metadata-only records.

Use parameterised pytest tests plus Hypothesis for boundaries such as date intervals, minor-unit rounding, counts and graph edits. Keep a tiny deterministic original fixture for each difficult scenario; do not depend only on large random samples for coverage.

## Distributions and reproducibility

Build all six files from one tiny snapshot. Compare sorted common Core rows and stable IDs across every file. Compare Retail, Health and Media metadata rows against the integrated file wherever those modules exist. Differences in metadata describing the distribution itself are expected. Lite must match all integrated domain rows except the payload table, which must have zero rows. Media payloads common to full and Media-only files must have equal content hashes.

Check that SQL objects never reference missing sibling-module tables. Execute every supplied view and representative example query in each applicable distribution; include fresh connections with no attached companion database. Assert that downloaded-asset count zero and absent credentials are supported. Include empty collections, optional contacts and boundary counts where permitted.

Compare canonical data using explicit table/key order and type tags, not incidental SELECT order or SQLite file bytes. Use separate processes and working directories to expose global random-state and path assumptions. Change module-specific generator behaviour in a fixture to demonstrate it does not change Core streams. Do not promise that profiles of different sizes are prefixes of each other.

## Pipeline and CI isolation

Default tests and builds have network disabled. Asset client tests use mocked responses for licence filtering, redirects, rate limits, Retry-After handling, timeouts, invalid MIME, duplicate content, oversized images and changed hashes. A tiny original image fixture tests resizing, orientation, metadata removal and derivative lineage. Source verification and approval are state transitions tested independently of downloads. External live API checks are opt-in and never block offline CI.

Initial CI should test supported Python versions, Linux and macOS, and runtime capability detection; record SQLite versions rather than assuming OS defaults. Test the minimum supported SQLite runtime in a controlled job before claiming that baseline. Run tiny tests on each change, small builds at milestones and larger performance checks when relevant. Establish time/memory/file-size budgets from actual baselines instead of inventing them in advance.

## Native engine conformance

Phase 6 adds checked-in native DDL drift checks and opt-in local-server tests. All six projections are compared with SQLite, including source IDs, typed rows, public view columns/results, Unicode/binary collations, 64-bit IDs, partial uniqueness, FK/CHECK/trigger negatives, BLOB integrity, Lite exclusion, schema body changes and failed new-namespace cleanup. Live tests reject external endpoints and use randomly named disposable namespaces. Default tests do not connect to native servers. See `phase6.md` and `phase6-validation.md`; container CI is configured separately and has not been run remotely.

## v1.0 release gate

Run the offline suite on Python 3.12 and 3.13, native-schema drift/format checks, native live conformance on all three families, installed-wheel SQLite/native smoke checks and the minimum SQLite CLI replay. Review module validators and execute every SQL example on the release set. Generate the small source once; compare a second independent generation logically, then compare all six projections across engines. Release regression tests cover malformed manifest/configuration shapes and package checksum/inventory, path, source identity and destination-preservation failures. `scripts/prepare_release.py` assembles checked artifacts without publishing. Record actual outcomes, dependency audit, source ID and remaining scope in the release verification JSON; see `release.md`.
