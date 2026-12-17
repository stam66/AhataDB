# Phase 5 — integrated database and six-file builds

Authorised by the owner on 17 December 2026. This phase implements the integrated database, Lite, three optional bridge tables, staged build sets, cross-distribution validation and examples. It is local development under version **0.5.0.dev0**. External acquisition, commits/pushes and public releases remain on hold.

## Build from one source

```sh
ahatadb snapshot --module all --profile small --output exports/integrated-small
ahatadb build-set --from-snapshot exports/integrated-small --output databases/phase5-small
ahatadb validate-set databases/phase5-small
```

`build-set` creates a **new immutable directory** with all six files, `build-set.json`, a full MIT `LICENSE` and source-derived `provenance.json`. It refuses existing directories. It stages every file in a sibling temporary directory, checks them and the complete set, then renames the completed directory into place. A failure removes staging and leaves any earlier set untouched. On a local filesystem supporting atomic same-filesystem directory rename, readers see the completed directory as one operation. The set manifest records the full source manifest, source dataset ID, six fixed filenames, byte lengths and SHA-256 values. It contains no machine-specific absolute paths.

`validate-set` verifies all six file hashes and lengths, individual schema/integrity/domain checks, a common source ID and exact projected table digests against the source, including payloads. It also checks source-derived provenance and the MIT licence. An individually valid database from another source is rejected even if its file hash in the set manifest is updated. Consumers of separately copied files should check the manifest before using the set; a directory assembled through six ordinary copies is not an atomic multi-file transaction.

Generation order is Core → Retail → Media → Health → integration. Each generator runs once per source. No distribution regenerates or renumbers rows. `build-set --profile small --output new-directory` can generate a source in memory and build the set directly; save a snapshot first when the reusable source is needed. Count/seed/date flags and separate module configuration files continue to work. Bridge counts derive from the existing endpoints and eligible asset families.

## Distribution policy

| CLI selection | Filename | Materialised modules | Payloads |
| --- | --- | --- | --- |
| `all` | `Ahata.sqlite` | Core, Retail, Media, Health, both integration modules | Every BLOB row present in the source |
| `core` | `AhataCore.sqlite` | Core | None |
| `retail` | `AhataRetail.sqlite` | Core + Retail | None |
| `health` | `AhataHealth.sqlite` | Core + Health | None |
| `media` | `AhataMedia.sqlite` | Core + Media | Every BLOB row present in the source |
| `lite` | `AhataLite.sqlite` | Exactly the integrated relational rows and schema | Zero `media_blob` rows, including thumbnails |

All files carry the complete source manifest and same dataset ID. Lite differs from the integrated domain data only in its empty payload table; distribution-specific build metadata and materialised table digests describe the actual file. Availability views derive `is_embedded` from an optional BLOB join. Captions, provenance, expected hashes, sizes, tags and original/derived representation metadata are identical in Full and Lite. The small original fixtures are deliberately compact, so Lite's size reduction is limited to their payload pages.

```sh
ahatadb build --from-snapshot exports/integrated-small --module all --output databases/Ahata.sqlite
ahatadb build --from-snapshot exports/integrated-small --module lite --output databases/AhataLite.sqlite
sqlite3 databases/Ahata.sqlite < docs/integration-examples.sql
```

Use `--force` for deliberate replacement of an individual database only. Individual builds retain their validated atomic-file replacement behaviour. `--without-blobs` remains the Media metadata-only option; select `lite` for the integrated policy. With no explicit projection, a source with both integration modules defaults to `all`; older sources retain their prior Core/Retail/Media/Health default. `all` and `lite` generation include every module automatically, so do not add the optional sibling switches.

## Integration bridges

| Table | Endpoints and role | Source-generation policy |
| --- | --- | --- |
| `integration_product_asset` | Retail product → Media illustration; `catalogue_illustration` | One primary per product, plus a secondary at product positions 1, 8, 15, … when at least two illustrations exist |
| `integration_patient_asset` | Health patient → Media illustration; `non_identifying_placeholder` | One primary placeholder per patient when illustrations exist |
| `integration_report_asset` | Health report → Media document; `educational_attachment` | One general educational document per report when documents exist |

The bridge schemas live in `schema/integration/retail_media.sql` and `health_media.sql`. Corresponding source/metadata module names are `integration_retail_media` and `integration_health_media`, both schema **0.1.0**, policy **1**. They require both endpoint modules. Four standalone distributions contain no bridge SQL or missing-sibling references. A partial source can carry only an applicable bridge module for future use; the current integrated files require the complete source.

Composite bridge keys bind endpoint and asset IDs. Foreign keys restrict referenced deletion; reverse asset indexes support lookups. Partial unique indexes permit at most one primary image per entity. CHECKs constrain roles, flags and nonblank captions; insert/update safety triggers require the appropriate synthetic, non-identifying asset kind, and asset-update triggers protect existing links. Primary keys are immutable. Standalone validation additionally checks original provenance, captions, real calendar dates and association chronology. Source validation checks policy coverage and module identities. No SQL-only guarantee is claimed for all temporal or semantic rules.

Associations use the explicit simulated date, on or after the calendar dates of asset creation, patient registration and report signature, as applicable. Original geometric illustrations serve as catalogue illustrations or non-identifying placeholders. They make no claim about a person's likeness or a product's photographic appearance. Report attachments are explicitly **general educational documents**; the report's own clinical content remains its structured rows and Health text. Report-specific PDF rendering is future scope. No asset is newly downloaded, and base Media records/bytes and Health records remain unchanged.

Views `vw_integration_product_asset`, `vw_integration_patient_asset` and `vw_integration_report_asset` resolve original representation metadata and actual embedded availability. These views work in Lite and in the integrated file. `integration-examples.sql` supplies read-only examples.

## Identity, packaging and compatibility

Core schema **0.2.0**, sibling schemas **0.1.0**, SQLite format **2** and source formats **2/3** remain unchanged. Integration extends the format-3 module/table inventory; no Core or sibling schema migration is required. Earlier supported snapshots and four modular distributions remain readable. Building integrated/Lite from a Phase 4 source requires adding integration through the Python `generate_integration` API or generating a new `all` source. Bridges preserve earlier rows and original source identities while recording their own generator-code hash, schema hash and policy version.

The installed package includes nested integration SQL resources. No dependency lock changed for this phase. Original Media still requires the optional pinned Pillow dependency. Reading a full source validates its Media and needs that dependency; Core or Health generation without Media remains base-only. Every relational database opens independently with SQLite; no companion database, downloaded files, credentials or external cache is required.

## Verification and remaining work

Tests cover exact six-way projection, bridge roles/safety/chronology, no-asset sources, SQL constraints, incomplete/mixed/tampered sets, Lite BLOB rejection, source payload preservation, late-stage cleanup, installed-wheel resources and minimum SQLite replay. Actual results and concrete hashes are in `phase5-validation.md`.

Additional engines, streaming/performance work, report-specific PDF assets, broader clinical scenarios and a reviewed public v1.0 release remain future work. Internal clinical scenario checks retain the Phase 4 scope and limits. No acquisition or publication is authorised by completing this phase.
