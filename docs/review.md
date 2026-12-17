# Architecture review

Prepared 17 December 2026. **Decision: approved by the owner on 17 December 2026.** The confirmed copyright holder is Stamatis Kapetanakis; that decision is complete and the MIT licence has been finalised.

## Approved decisions

| Decision | Recommendation | Consequence |
| --- | --- | --- |
| Repository | Use the supplied top-level structure, moving reusable generators into `src/ahatadb/generators/` | Reliable imports and packaging without duplicate generator entry points |
| Identity | A shared `core_party` parent with person and organisation subtypes | Customers and suppliers can be people or organisations; persons can also be employees or patients |
| Core scope | Thirteen domain tables plus three build metadata tables | A compact organisational snapshot; employment and organisation history can follow later |
| SQL conventions | Singular snake_case tables with module prefixes; explicit integer IDs | Easy cross-module queries and stable IDs across distributions |
| SQLite baseline | SQLite 3.37+ using STRICT tables; Python 3.12+ proposed | Types are enforced; older SQLite consumers cannot open the schema normally |
| Module dependencies | Core is the only mandatory shared dependency | Retail, Health and Media distributions remain independently usable |
| Distribution source | One immutable generated snapshot, then projection into each file | Common records are identical across all six distributions |
| Lite | Exclude every BLOB payload row, retain asset metadata and payload table | Simple, predictable size reduction without a second relational model |
| Reproducibility | Logical data equality in a pinned environment; fixed simulation date | No unsupported promise of byte-identical SQLite files across engines or versions |
| Asset pipeline | Separate opt-in acquisition and human approval; zero-network builds | Downloaded assets cannot become an implicit build dependency |

The [Core proposal](core-schema.md) describes the tables and enforcement boundaries in detail. In particular, subtype completeness is checked before commit by the builder and by validation, rather than being falsely described as an ordinary foreign-key guarantee.

## Original review baseline

The original review package contained project documentation, `AGENTS.md`, standard `LICENSE`, `.gitignore`, an empty-credential `.env.example` and an empty machine-readable provenance manifest. At that review baseline, no executable database schema, Python generator, packaging configuration, CLI, CI workflow or release had been created. Phase 1 implementation now follows the recorded approval; see `phase1.md`. The local interpreter was checked with a disposable in-memory SQLite capability probe only.

## Recorded review outcome

The owner approved the proposed architecture and authorised Phase 1: infrastructure, Core schema, generator and tests. The repository location is `~/Developer/AhataDB`; the intended future GitHub repository is `stam66/AhataDB` (not yet created). Asset acquisition, GitHub repository creation and publication remain on hold.
