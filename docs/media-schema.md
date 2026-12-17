# Ahata Media: schema and original assets

Phase 3 implements nine Media tables and four views on Core 0.2.0. The [DDL](../schema/media.sql) is independent of Retail and Health. Original synthetic assets are MIT project materials; there is no external discovery/download client in this phase.

## Relational model

| Table | Purpose |
| --- | --- |
| `media_asset` | Unique safe asset code, Unicode title/description, kind, fictional owning organisation and simulated creation date. Assets are synthetic and non-identifying. |
| `media_content` | Content-addressed metadata: SHA-256, byte length and MIME type. Several representations/assets may share one content record. |
| `media_provenance` | Exactly one original-provenance record per asset: creator, confirmed rights holder, MIT licence, original hash, generation seed, simulated date and canonical recipe. |
| `media_representation` | Original, preview and thumbnail records; parent lineage stays within an asset. Dimensions, duration/page count, extension and processing recipe describe the representation. |
| `media_blob` | Optional bytes keyed by content SHA-256, referencing content metadata. One stored payload can serve several representations. |
| `media_collection` | Named organisational collections, including empty collections. |
| `media_collection_item` | Ordered asset membership; positions are unique within a collection. |
| `media_tag` | Unique tag codes and Unicode labels. |
| `media_asset_tag` | Many-to-many asset tagging. |

Every table is STRICT, with explicit foreign keys, scalar checks, indexes and immutable primary-key guards. A composite FK restricts each representation's parent to the same asset. Insert/update triggers reject lineage cycles. The validator requires one original representation and original provenance per asset, at least one collection/tag membership, referenced content, correct MIME/extension and applicable physical metadata. These completeness and cross-row rules supplement SQLite constraints.

`media_blob` is optional: metadata rows do not require a payload row. The validator verifies SHA-256, size and decoded physical metadata for available bytes; it cannot inspect absent bytes. Default digest checking detects accidental payload deletion from an already built file. Intentional `--without-blobs` builds record an empty materialised payload table and retain the original source identity/metadata.

## Original fixture formats

| Family | Original output | Derivatives / physical metadata |
| --- | --- | --- |
| Raster illustration | RGB PNG, 256 × 192 abstract geometry | JPEG preview 128 × 96, PNG thumbnail 64 × 48; explicit Lanczos resizing and compression settings |
| Vector illustration | Passive SVG, 256 × 192 native shapes/title | No scripts, event handlers, external resources or DTDs |
| Audio | 1-second WAV, 8 kHz mono 16-bit PCM | Seeded integer triangle tone; no speech or real recordings |
| Video | 1-second AVI, four 64 × 48 RGB frames at 4 fps | Original moving geometry; uncompressed BGR DIB frames, RIFF headers and index |
| Document | One-page PDF 1.4 | Original synthetic text, standard built-in font, deterministic object offsets/xref; no downloaded document/fonts |

There are no photographs of real people and no personal/clinical identity links. The schema reserves the `photograph` kind for later development; this generator produces illustrations. Titles and tags include Unicode. Recipes and generation dates never use the wall clock. No EXIF/location metadata is introduced into generated images.

Pillow is a pinned optional Media dependency, with the actual Pillow, zlib and JPEG encoder versions recorded. WAV, AVI and PDF creation uses the standard library; ffmpeg/pdfinfo are optional independent verification tools, not generation dependencies. The AVI layout follows the [Microsoft RIFF/AVI reference](https://learn.microsoft.com/en-us/windows/win32/directshow/avi-riff-file-reference). SVG uses [W3C basic shapes](https://www.w3.org/TR/SVG11/shapes.html). Image transforms use [Pillow's image APIs](https://pillow.readthedocs.io/en/stable/reference/Image.html).

Byte reproducibility requires the same code, profile, simulated date, seed and pinned encoder/runtime environment. Re-encoding with another codec build may change hashes. Core and Retail generation require no Pillow imports.

## Binary snapshots and provenance

Core/Retail-only sources retain snapshot format 2. Sources containing Media use format 3: JSONL BLOB cells contain only a SHA-256/length reference, while original bytes live at `blobs/<sha256>`. Loading verifies safe hash references, payload hashes/sizes, source digests and semantic integrity. No base64 payloads, private absolute paths or network cache dependencies are stored in relational rows.

Each Media snapshot includes a machine-readable `provenance.json`, derived from its validated rows and checked again on import. Local asset exports include all original/derived files, the MIT licence and the same manifest, with safe relative filenames. Export directories are immutable and staged before rename; missing source payloads fail without downloading anything. The tracked [`assets/provenance.json`](../assets/provenance.json) records the generated small-profile original assets. Its relative paths are relative to the corresponding asset-export root (`exports/original-media` for the provided small build), rather than to the repository manifest location.

Manifest version 1.0 records the source dataset ID, Media configuration/encoder identities and each asset's metadata, provenance and representations. Representation entries include hash, length, MIME, dimensions/duration/page count, lineage, recipe and relative path. These are original MIT entries, with no invented external CC0 declarations or candidate approvals.

## Views

- `vw_media_asset_catalogue`: one row per asset with original MIME, size, licence, rights holder and original payload availability.
- `vw_media_representation_availability`: representation metadata joined to content metadata, with payload availability derived by a left join.
- `vw_media_collection_contents`: collection membership and explicit display order.
- `vw_media_tag_usage`: tag usage including zero-use tags.

The [Media examples](media-examples.sql) work without downloading assets. Binary storage and provenance tests are described in the [Phase 3 notes](phase3.md).
