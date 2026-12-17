"""Original non-identifying synthetic assets, with deterministic derivatives."""

import json
from dataclasses import asdict, replace
from datetime import timedelta

from ahatadb.assets import formats
from ahatadb.media_config import MediaConfig
from ahatadb.model import media as m
from ahatadb.model.snapshot import TableData
from ahatadb.resources import canonical_json, resource_text, sha256
from ahatadb.validation import config_from_json, validate_source

FAMILIES = ("raster", "svg", "wav", "avi", "pdf")


def generate_media(source, config: MediaConfig):
    validate_source(source)
    modules = json.loads(source.modules_json)
    if "media" in modules:
        raise ValueError("source already contains Media")
    core = config_from_json(source.config_json)
    processor = formats.processor_identity()
    records = {spec.record_type: [] for spec in m.TABLES}
    content_by_hash = {}

    def add(row):
        records[type(row)].append(row)
        return row

    organisations = source.row_maps()["core_organisation"]
    for i in range(config.collections):
        add(
            m.Collection(
                i + 1,
                f"COL-{i + 1:04d}",
                f"Ahata collection {i + 1} · Συλλογή",
                "Original synthetic demonstrations.",
                organisations[i % len(organisations)]["party_id"],
            )
        )
    labels = (
        "original",
        "synthetic",
        "geometric",
        "音声 Audio",
        "Video",
        "PDF",
        "Παράδειγμα",
        "Unicode",
    )
    for i in range(config.tags):
        add(m.Tag(i + 1, f"TAG-{i + 1:04d}", labels[i % len(labels)] + f" {i + 1}"))
    positions = {}
    for i in range(config.assets):
        asset_id = i + 1
        family = FAMILIES[i % len(FAMILIES)]
        seed = sha256(canonical_json(["ahatadb-media-v1", core.seed, asset_id, family]).encode())
        generated_on = (core.as_of_date - timedelta(days=i % 30)).isoformat()
        kind = {
            "raster": "illustration",
            "svg": "illustration",
            "wav": "audio",
            "avi": "video",
            "pdf": "document",
        }[family]
        add(
            m.Asset(
                asset_id,
                f"MEDIA-{asset_id:05d}",
                f"Ahata original {family} {asset_id} · 見本",
                "Original synthetic non-identifying software fixture.",
                kind,
                organisations[i % len(organisations)]["party_id"],
                generated_on,
                1,
                0,
            )
        )
        if family == "raster":
            representations = formats.raster(seed)
        else:
            producer = {"svg": formats.svg, "wav": formats.wav, "avi": formats.avi}.get(family)
            representations = (
                formats.pdf(asset_id, generated_on) if family == "pdf" else producer(seed),
            )
        original_id, original_hash, original_recipe = None, None, None
        for j, (data, extension, mime, metadata, recipe) in enumerate(representations):
            digest = sha256(data)
            if digest not in content_by_hash:
                content_by_hash[digest] = add(m.Content(digest, len(data), mime))
                add(m.Blob(digest, data))
            elif content_by_hash[digest] != m.Content(digest, len(data), mime):
                raise ValueError("content-address collision or inconsistent MIME metadata")
            role = ("original", "preview", "thumbnail")[j]
            recipe_json = canonical_json(dict(recipe, processor=processor))
            representation_id = len(records[m.Representation]) + 1
            add(
                m.Representation(
                    representation_id,
                    asset_id,
                    role,
                    original_id,
                    digest,
                    extension,
                    metadata.get("width_px"),
                    metadata.get("height_px"),
                    metadata.get("duration_ms"),
                    metadata.get("page_count"),
                    recipe_json,
                )
            )
            if j == 0:
                original_id, original_hash, original_recipe = representation_id, digest, recipe_json
        add(
            m.Provenance(
                asset_id,
                "original",
                "AhataDB synthetic asset generator",
                "Stamatis Kapetanakis",
                "MIT",
                original_hash,
                seed,
                generated_on,
                original_recipe,
            )
        )
        collection = i % config.collections + 1
        positions[collection] = positions.get(collection, 0) + 1
        add(m.CollectionItem(collection, asset_id, positions[collection]))
        add(m.AssetTag(asset_id, i % config.tags + 1))
        if config.tags > 1:
            add(m.AssetTag(asset_id, (i + 1) % config.tags + 1))
    modules["media"] = {
        "schema_version": "0.1.0",
        "config": asdict(config),
        "schema_sha256": sha256(resource_text("schema", "media.sql").encode()),
        "lock_sha256": sha256(resource_text("requirements", "media.txt").encode()),
        "processor": processor,
    }
    tables = tuple(
        TableData(
            spec,
            tuple(
                sorted(
                    records[spec.record_type],
                    key=lambda row: tuple(getattr(row, key) for key in spec.primary_key),
                )
            ),
        )
        for spec in m.TABLES
    )
    result = replace(source, tables=source.tables + tables, modules_json=canonical_json(modules))
    validate_source(result)
    return result
