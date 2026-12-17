# Phase 2: Ahata Retail

The owner authorised Retail after configuring and pushing `stam66/AhataDB`. Phase 2 implements the schema, generator, tests and `AhataRetail.sqlite` locally. No new push or release is part of this instruction. Asset acquisition remains on hold; all catalogue data and descriptions are original synthetic material.

## Generate the paired distributions

```sh
source .venv/bin/activate
ahatadb snapshot --module retail --profile small --output exports/retail-small
ahatadb build --from-snapshot exports/retail-small --module core --output databases/AhataCore.sqlite --force
ahatadb build --from-snapshot exports/retail-small --module retail --output databases/AhataRetail.sqlite --force
ahatadb validate databases/AhataCore.sqlite
ahatadb validate databases/AhataRetail.sqlite
```

Source snapshots cannot be overwritten; choose a new directory for another source. `--force` only replaces a completed database after source, transaction and persisted-file validation. Both distributions include the same source dataset ID and full source manifest, while each stores only its selected module tables and corresponding table digests. The Core file has no Retail SQL objects or database dependency. A Core-only source can still be generated with the original Core commands.

## Scope and scenarios

The [Retail schema](retail-schema.md) documents the 23 tables, five views, composite constraints and accounting rules. Core remains the sole shared dependency. No binary assets are used.

The generator uses separate SHA-256-seeded Retail streams without mutating Core records or consuming Core random state. It covers person and organisation customers, multiple suppliers, product categories, independent multi-currency prices, related group organisations selling from their own warehouses, percentage discounts and illustrative tax rates. Prices are fictional examples rather than market quotes or exchange rates. Currency, payment and tax/discount cycles are decoupled so every currency has varied payment states and discounts include taxable examples.

Order scenarios include cancelled, pending, partial and full fulfilment. Shipped units are invoiced, payments may be absent, partial or split, and some cash remains unallocated. Returns can be pending, received/restockable or damaged. Repeated partial returns exercise rounding residue. Credits reduce receivables; refunds draw only on allocated original invoice payments and paid credit. Negative invoice balances identify paid credits whose remaining refunds are pending.

Opening stock is generated from simulated gross outbound demand plus a seeded buffer, then shipment and restock movements determine all subsequent balances. There is no separately generated stock balance to drift out of agreement. Procurement, weighted goods, foreign-exchange settlement, fixed-amount coupons and tax-jurisdiction logic are outside this phase. Header/line accounting and aggregate/temporal business rules are enforced by the validators; this is an example dataset, not a transactional posting service.

## Development format change

Package version is `0.2.0.dev0`; Core schema and SQLite format are version 2 (`0.2.0`), and Retail schema is `0.1.0`. The Core domain model/generator is unchanged. Core metadata now supports distribution/module names and a full canonical source manifest so projections share one source identity. Snapshot format 2 records extension module configuration, schema/fixture hashes and all table digests.

Format-1 snapshots/databases from Phase 1 are retained but require regeneration for this version. There is no in-place migration. The old validator/source remains in Git history. This development version does not introduce a public upgrade guarantee.

## Checks

Run `pytest -q`, `ruff check .`, `ruff format --check .` and `python -m build --no-isolation`. The offline wheel smoke script now generates Retail and builds/validates both projections outside the checkout. The SQLite CLI replay script supports both modules. Local execution results are recorded in [`phase2-validation.md`](phase2-validation.md); the updated remote CI workflow has not yet run.
