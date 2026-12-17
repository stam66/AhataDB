# Phase 3: original synthetic Media

The owner authorised the Media schema, generator, tests and `AhataMedia.sqlite` using original synthetic assets. Existing Phase 2 work is retained. External asset acquisition and publication remain on hold.

## Generate and export

The development lock now includes the Media extra, Pillow 12.2.0. For source development, use the existing README setup with `requirements/dev.txt`. `requirements/runtime.txt` remains Core/Retail-only; `requirements/media.txt` provides hash-locked runtime Media dependencies. The installed wheel smoke check proves Core runs before the Media extra is installed.

```sh
source .venv/bin/activate
ahatadb snapshot --module media --with-retail --profile small --output exports/media-small
ahatadb build --from-snapshot exports/media-small --module core --output databases/AhataCore.sqlite --force
ahatadb build --from-snapshot exports/media-small --module retail --output databases/AhataRetail.sqlite --force
ahatadb build --from-snapshot exports/media-small --module media --output databases/AhataMedia.sqlite
ahatadb validate databases/AhataMedia.sqlite
ahatadb export-media --from-snapshot exports/media-small --output exports/original-media
```

`--with-retail` is optional and creates one combined source for three projections. A Media-only source is Core plus Media, without generating Retail. The Media distribution always contains only Core and Media SQL objects. Cross-module asset links and integrated/Lite distributions remain later work.

Snapshots and asset exports refuse to overwrite existing directories; choose a new path for another source/export. Database replacement requires `--force` and occurs only after validation. Assets can be regenerated entirely offline from source. The schema's [provenance and format rules](media-schema.md) distinguish original assets from later external acquisition.

For a metadata-only file:

```sh
ahatadb build --from-snapshot exports/media-small --module media --without-blobs --output work/MediaMetadata.sqlite
ahatadb validate work/MediaMetadata.sqlite
```

This retains all Media metadata, collections, tags and provenance, with an empty BLOB table and the same source dataset ID. It is a Media build option; it does not implement the future integrated `AhataLite.sqlite` distribution.

## Profiles and limits

Tiny/small/medium contain 8/20/50 original assets respectively, cycling raster, SVG, WAV, AVI and PDF families. Each raster asset gets a JPEG preview and PNG thumbnail. Counts are configurable with `--assets`, `--collections`, `--tags` or a custom `--media-config` TOML file. Counts are bounded at 10,000 and assets require at least one collection/tag. Zero-asset sources are supported.

Metadata accepts bounded 10 MiB payloads, 4,096-pixel dimensions, 60-second durations and 100-page documents; default fixtures are much smaller. Payloads are content-addressed and deduplicated. Physical metadata, binary hashes and derivatives are verified before database replacement or file export. There is no database assembly dependency on exported files or a download cache.

## Compatibility and validation

Package version is `0.3.0.dev0`; Media schema is `0.1.0`. Core schema/SQLite format remains `0.2.0`/2, and Retail schema remains `0.1.0`. Existing Phase 2 format-2 sources/databases remain supported. A source containing Media uses snapshot format 3 for binary references; use the 0.3 code for those sources and their projections. Core/Retail records remain unchanged for the same inputs.

Checks cover original format decoding, deterministic generation, lineage and same-asset FKs, deduplication, licence/provenance consistency, manifest and payload tampering, missing files, safe export filenames, failed-write cleanup, metadata-only builds, three-distribution identity/common-row equality and the existing Core/Retail regressions. ffprobe/ffmpeg and pdfinfo are optional independent local checks. Current execution results are in [`phase3-validation.md`](phase3-validation.md).
