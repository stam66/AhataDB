# Phase 3 verification — original synthetic Media

Completed locally on 17 December 2026 in `~/Developer/AhataDB`. Phase 2 work is preserved. Changes remain uncommitted/unpushed, and no external media acquisition or publication was performed.

## Delivered

Nine Media tables, four Media views, typed records, original format generators, binary snapshots, content-addressed storage, metadata-only builds, file export, tracked provenance and tests. The complete Media database contains 25 tables (13 Core + 9 Media + 3 metadata), 8 views, 23 named indexes and 31 triggers, plus SQLite-created unique indexes.

`databases/AhataMedia.sqlite` contains 20 original synthetic assets, 28 representations and 28 stored BLOBs, five collections and eight tags. Families are PNG/SVG illustrations, WAV tones, AVI animations and PDF documents. Raster images include JPEG previews and PNG thumbnails. There are no real-person photographs or recordings, no personal/clinical asset associations, and no externally sourced content.

Original assets are MIT materials with provenance, hashes, recipes, confirmed rights holder and simulated dates. The populated `assets/provenance.json` has 20 entries and exactly matches the source-derived manifest. `exports/original-media` contains 28 original/derived files plus the manifest and full MIT licence. Snapshot and export paths are immutable. Relative filenames in the manifest refer to the asset-export root.

## Executed checks

| Check | Result |
| --- | --- |
| Python 3.13.7 / SQLite 3.50.4 | 229 tests passed in 15.38 seconds |
| Python 3.12.4 / SQLite 3.45.3 | 229 tests passed in 16.04 seconds |
| Core and Retail regressions | Preserved; all 13 Core and 23 Retail domain tables match Phase 2 small data |
| Binary and provenance integrity | Hash/length, physical dimensions/duration/pages, licences, lineage, membership, deduplication and source/manifest correspondence passed |
| Negative cases | Invalid SQL writes, tampered BLOBs/manifests, missing files, unsafe export codes, active SVG, derivative cycles and partial export failures rejected/detected |
| Metadata-only build | Passed with zero BLOBs, unchanged metadata and shared source ID |
| Isolated installed wheel | Base-only Core before Pillow installation, then three projections, metadata-only build and original-file export passed offline outside the checkout |
| SQLite 3.37.0 CLI + JSON1 | Media schema/data replay, FK enforcement, integrity/FK checks and view counts passed |
| SQLite 3.45.1 CLI | Media schema/data replay passed |
| Independent format readers | ffprobe/ffmpeg decoded original AVI; pdfinfo read original one-page PDF; both are optional test tools, not runtime dependencies |
| Ruff / formatting / dependency consistency / Git whitespace | Passed |

The default test session blocks network calls. Wheel/reproducibility checks install separate socket guards. Installing Pillow was software setup, not asset acquisition. No Openverse discovery or downloads occurred. Tiny and small profiles were verified; the medium profile is configured but not benchmarked. Generation remains in memory.

## Source and distribution identities

- Package: `0.3.0.dev0`; Core schema/SQLite format: `0.2.0`/2; Retail and Media schemas: `0.1.0`.
- Core/Retail-only snapshots remain format 2. Sources containing Media use format 3 for hash/length references plus payload files under `blobs/`.
- Existing Phase 2 sources/databases remain supported. No Core schema or Retail schema migration was needed.
- Shared source: `exports/media-small`; seed `20260101`, simulated date `2026-01-01`.
- Source dataset ID: `df0c4f8dc0e219483270ad1f181f9c17050d88a6a9a586dd89d815990a799eb6`.
- Runtime: Python 3.13.7, SQLite 3.50.4, Faker 40.69.0.
- Actual encoders: `{"jpeg": "6.2", "jpeg_turbo": "3.1.4.1", "pillow": "12.2.0", "zlib": "1.3.1.zlib-ng"}`.
- Media database bytes: 1,466,368; embedded content bytes: 247,733.
- Media database SHA-256: `ca838c3de4dc14fea6d9752931df2bd835629a1f694d8fb65fdf491fe81659d3`.

Core, Retail and Media were materialised from the same full source, each with only its selected SQL objects. Common Core rows are identical. Media contains no Retail SQL dependency; Retail contains no Media SQL dependency. The metadata-only file retains the same source identity and all Media metadata. Physical SQLite file hashes are separate from logical source identities.

Machine-readable details, including all three distribution hashes/counts, are in `exports/phase3-build-report.json`. The preceding Core/Retail files are preserved locally under `work/*-before-phase3.sqlite`.

| Media table | Rows |
| --- | ---: |
| `media_asset` | 20 |
| `media_content` | 28 |
| `media_provenance` | 20 |
| `media_representation` | 28 |
| `media_blob` | 28 |
| `media_collection` | 5 |
| `media_collection_item` | 20 |
| `media_tag` | 8 |
| `media_asset_tag` | 40 |

## Remaining scope

Health, cross-module asset bridges, integrated/Lite distributions, additional engines and external acquisition remain future work. The CI configuration now covers Media and three projections but has not been run on GitHub for these local changes. No commit, push or release was made.
