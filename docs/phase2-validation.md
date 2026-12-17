# Phase 2 verification — Ahata Retail

Completed locally in `~/Developer/AhataDB` on 17 December 2026. The owner configured/pushed `stam66/AhataDB` after Phase 1 and authorised this Retail implementation. Phase 2 changes are uncommitted and have not been pushed. Asset acquisition remains on hold; zero assets were acquired.

## Delivered

- Retail schema, typed records, deterministic generator, size/custom configuration, validators and teaching queries.
- 23 Retail tables and five Retail views, added to Core's 13 domain tables and four views. The Retail distribution contains 39 total tables including three metadata tables, 9 views, 52 explicitly named indexes and 45 triggers, plus SQLite's primary/unique indexes.
- `databases/AhataRetail.sqlite`: 8,069,120 bytes, with 1,000 customers, 12 suppliers, 500 products, four warehouses, 5,000 orders and 4,000 invoices.
- Refreshed `databases/AhataCore.sqlite`: 1,048,576 bytes. All 13 Core domain tables are identical between the two files and to the preceding Phase 1 small-profile database.
- Shared immutable source: `exports/retail-small`. Common Core keys/values and the full source manifest are preserved without regenerating separately for each distribution.

## Executed verification

| Check | Result |
| --- | --- |
| Python 3.13.7 / SQLite 3.50.4 | 158 tests passed in 10.55 seconds |
| Python 3.12.4 / SQLite 3.45.3 | 158 tests passed in 11.20 seconds |
| Ruff lint and formatting | Passed; 48 Python files formatted |
| Git whitespace/error check | Passed |
| Dependency consistency (`pip check`) | Passed; runtime dependency pins unchanged |
| Wheel and source packaging | Built successfully; resources checked for Core/Retail SQL, profiles and original reference fixtures |
| Fresh isolated wheel, outside checkout | Offline source export and both distribution builds/validators passed with matching source/wheel dataset IDs |
| SQLite 3.37.0 CLI with JSON1 | Retail schema/data replay passed with FK enforcement, integrity/FK checks and view counts |
| SQLite 3.45.1 CLI | Retail schema/data replay passed during verification |
| Source and distribution integrity | Canonical manifest, hashes, counts, types, configuration and shared Core rows verified |
| Financial and inventory scenarios | Money rounding/allocation conservation, header totals, fulfilment, invoice/payment allocations, return/credit/refund limits, chronology, stock movements and running balances verified |
| Failure and mutation tests | Invalid SQL/source inputs rejected or detected; failed builds preserve existing output; manifest corruption produces a validation error |

Network calls are blocked in the default test session, with separate socket guards in reproducibility and installed-wheel checks. No package dependencies were added and no media were discovered/downloaded. The minimum-version check exercised the SQLite CLI, not the Python adapter linked against a 3.37 runtime.

The final generator exercises unpaid, partially paid and fully paid invoices in every currency. Discounted taxable lines are included. Cash reporting distinguishes actual received cash, unallocated cash, allocated cash and refunds; invoice balances use allocated payments. These rules have dedicated regression tests.

## Dataset identity and files

- Package: `0.2.0.dev0`.
- Core schema: `0.2.0`; Retail schema: `0.1.0`; source/database format: `2`.
- Seed: `20260101`; simulated date: `2026-01-01`.
- Shared source dataset ID: `f498532eb2360af4c53609faf0d5b50178f72dc71d08f0c6d4238e7a1cfa1384`.
- Retail SHA-256: `55c1bf32f7cc41f36bda6cf17ba31d5e8ee7604b3ab3a0cde1b05a3afbbb0b90`.
- Core SHA-256: `c7817b772fc28a8343d0b9f99235e4d4bda2a4591ad24f98dd7b07cb18b5cc6f`.
- Machine-readable report: `exports/phase2-build-report.json`.

Physical SQLite hashes are distinct from logical source identity. Both distributions share the same source identity but contain different selected modules. Their common domain table digests and values match exactly.

| Retail table | Rows |
| --- | ---: |
| `retail_customer` | 1,000 |
| `retail_supplier` | 12 |
| `retail_category` | 10 |
| `retail_product` | 500 |
| `retail_product_supplier` | 572 |
| `retail_product_price` | 2,000 |
| `retail_warehouse` | 4 |
| `retail_discount` | 3 |
| `retail_order` | 5,000 |
| `retail_order_item` | 10,030 |
| `retail_order_item_discount` | 3,319 |
| `retail_shipment` | 4,000 |
| `retail_shipment_item` | 7,998 |
| `retail_invoice` | 4,000 |
| `retail_invoice_item` | 7,998 |
| `retail_payment` | 3,996 |
| `retail_payment_allocation` | 3,996 |
| `retail_return` | 1,114 |
| `retail_return_item` | 1,114 |
| `retail_credit_note` | 1,047 |
| `retail_credit_note_item` | 1,047 |
| `retail_refund` | 629 |
| `retail_inventory_movement` | 10,522 |

## Compatibility and remaining scope

Format-1 sources/databases from Phase 1 require regeneration for the new metadata format. No in-place migration or public upgrade guarantee is introduced. The previous Core file is preserved locally as `work/AhataCore-before-phase2.sqlite`; original immutable sources are retained. Core domain rows did not change.

Tiny and small profiles were verified. The medium profile is configured but was not benchmarked; generation remains in memory. Media, Health, integrated six-file builds and additional engines remain future phases. The updated CI configuration targets Python 3.12/3.13 on Linux/macOS; this Phase 2 workflow has not run on GitHub. No commit, push, release or asset acquisition was performed.
