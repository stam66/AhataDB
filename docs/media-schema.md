# Ahata Media: schema and original assets

Media schema **0.2.0** has ten tables and five views on Core 0.2.0 (0.1.0 had nine and four; 0.2.0 adds party pictures). The [DDL](../schema/media.sql) is independent of Retail and Health. Original synthetic assets and the packaged AI-generated portraits are MIT project materials; there is no external discovery/download client in this phase.

## Relational model

| Table | Purpose |
| --- | --- |
| `media_asset` | Unique safe asset code, Unicode title/description, kind, fictional owning organisation and simulated creation date. Assets are synthetic and non-identifying. |
| `media_content` | Content-addressed metadata: SHA-256, byte length and MIME type. Several representations/assets may share one content record. |
| `media_provenance` | Exactly one provenance record per asset: `source_kind` (`original`, or `ai_generated` for portraits), creator, confirmed rights holder, MIT licence, original hash, generation seed, simulated date and canonical recipe. |
| `media_representation` | Original, preview and thumbnail records; parent lineage stays within an asset. Dimensions, duration/page count, extension and processing recipe describe the representation. |
| `media_blob` | Optional bytes keyed by content SHA-256, referencing content metadata. One stored payload can serve several representations. |
| `media_collection` | Named organisational collections, including empty collections. |
| `media_collection_item` | Ordered asset membership; positions are unique within a collection. |
| `media_tag` | Unique tag codes and Unicode labels. |
| `media_asset_tag` | Many-to-many asset tagging. |
| `media_party_avatar` | One picture per Core party: a portrait for a person (formal for employees, casual otherwise), a block emblem for an organisation. Employees, customers, suppliers, clinicians and patients reach theirs through their party. |

Every table is STRICT, with explicit foreign keys, scalar checks, indexes and immutable primary-key guards. A composite FK restricts each representation's parent to the same asset. Insert/update triggers reject lineage cycles. The validator requires one original representation and original provenance per asset, at least one collection/tag membership, referenced content, correct MIME/extension and applicable physical metadata. These completeness and cross-row rules supplement SQLite constraints.

`media_blob` is optional: metadata rows do not require a payload row. The validator verifies SHA-256, size and decoded physical metadata for available bytes; it cannot inspect absent bytes. Default digest checking detects accidental payload deletion from an already built file. Intentional `--without-blobs` builds record an empty materialised payload table and retain the original source identity/metadata.

## Original fixture formats

| Family | Original output | Derivatives / physical metadata |
| --- | --- | --- |
| Raster illustration | RGB PNG, 256 × 192 abstract geometry | JPEG preview 128 × 96, PNG thumbnail 64 × 48; explicit Lanczos resizing and compression settings |
| Portrait (`asset_kind = portrait`) | RGB JPEG, 320 × 480, AI-generated head-and-shoulders portrait; depicts no real person | JPEG thumbnail 96 × 144 |
| Person avatar (`asset_kind = avatar`) | RGB PNG, 128 × 128 abstract head-and-shoulders figure; depicts nobody. Not used by the shipped profiles | PNG thumbnail 48 × 48 |
| Organisation emblem (`asset_kind = avatar`) | RGB PNG, 128 × 128 symmetric block emblem | PNG thumbnail 48 × 48 |
| Vector illustration | Passive SVG, 256 × 192 native shapes/title | No scripts, event handlers, external resources or DTDs |
| Audio | 1-second WAV, 8 kHz mono 16-bit PCM | Seeded integer triangle tone; no speech or real recordings |
| Video | 1-second AVI, four 64 × 48 RGB frames at 4 fps | Original moving geometry; uncompressed BGR DIB frames, RIFF headers and index |
| Document | One-page PDF 1.4 | Original synthetic text, standard built-in font, deterministic object offsets/xref; no downloaded document/fonts |

There are no photographs of real people. Portraits are AI-generated, so `contains_identifiable_people` stays 0. The schema reserves the `photograph` kind for later development. Titles and tags include Unicode. Recipes and generation dates never use the wall clock. Generated images carry no EXIF or location metadata; portraits carry one EXIF field, an image description stating that they are AI-generated.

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

## Party avatars

Profiles set `formal_portraits`, `casual_portraits` and `organisation_avatars` (6/6/4 for tiny, 52/41/12 for small, 52/41/24 for medium); all zero disables party pictures. Every Core party is assigned one picture by a seeded hash of its party ID, so parties share pictures: an employee gets a formal portrait, any other person a casual one, an organisation an emblem. `vw_media_party_avatar` gives one row per party with its name, asset code, content hash, size and whether the bytes are embedded.

The portraits are 93 images generated with Grok in December 2026, resized to 320 × 480 and stored in [`assets/portraits`](../assets/portraits) with a manifest of hashes. They depict no real person. Each is recorded with `source_kind = ai_generated`, the generator as creator and an `ai_portrait` recipe naming its manifest entry; the validator rejects a portrait whose bytes are not in the manifest. Each portrait is tagged in the manifest as presenting feminine or masculine. A person's given name is looked up in the Faker name list for their `name_locale`; a name found only in the female or only in the male list draws from the matching portraits, and any other name draws from the whole set. Within that pool the choice is a seeded hash of the party ID. This pairing only decides which picture sits beside a name: no sex or gender is stored for anyone, and nothing clinical depends on it. Apparent age and ethnicity are not matched, so a portrait will often not fit the person's birth date or the origin of the name.

Setting `person_avatars` instead of the two portrait counts gives every person a drawn abstract figure and uses no AI-generated material. The validator requires that a picture suits its party kind, that employees and only employees take formal portraits, that a portrait suits the given name where the name suggests one, and that either every party or no party has a picture.
