"""Original non-identifying synthetic assets, with deterministic derivatives."""

import json
from dataclasses import asdict, replace
from datetime import timedelta

from ahatadb.assets import formats
from ahatadb.media_config import MediaConfig
from ahatadb.model import media as m
from ahatadb.model.snapshot import TableData
from ahatadb.names import PRESENTATIONS, name_presentation
from ahatadb.resources import canonical_json, resource_bytes, resource_text, sha256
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

    def add_asset(family, kind, title, produce, source_kind="original", creator=None):
        asset_id = len(records[m.Asset]) + 1
        i = asset_id - 1
        seed = sha256(canonical_json(["ahatadb-media-v1", core.seed, asset_id, family]).encode())
        generated_on = (core.as_of_date - timedelta(days=i % 30)).isoformat()
        add(
            m.Asset(
                asset_id,
                f"MEDIA-{asset_id:05d}",
                title.format(asset_id),
                "Original synthetic non-identifying software fixture.",
                kind,
                organisations[i % len(organisations)]["party_id"],
                generated_on,
                1,
                0,
            )
        )
        original_id, original_hash, original_recipe = None, None, None
        for role, (data, extension, mime, metadata, recipe) in produce(
            asset_id, seed, generated_on
        ):
            digest = sha256(data)
            if digest not in content_by_hash:
                content_by_hash[digest] = add(m.Content(digest, len(data), mime))
                add(m.Blob(digest, data))
            elif content_by_hash[digest] != m.Content(digest, len(data), mime):
                raise ValueError("content-address collision or inconsistent MIME metadata")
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
            if role == "original":
                original_id, original_hash, original_recipe = representation_id, digest, recipe_json
        add(
            m.Provenance(
                asset_id,
                source_kind,
                creator or "AhataDB synthetic asset generator",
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
        return asset_id

    def fixture(family):
        def produce(asset_id, seed, generated_on):
            if family == "raster":
                return zip(("original", "preview", "thumbnail"), formats.raster(seed), strict=True)
            if family == "pdf":
                return (("original", formats.pdf(asset_id, generated_on)),)
            producer = {"svg": formats.svg, "wav": formats.wav, "avi": formats.avi}[family]
            return (("original", producer(seed)),)

        return produce

    def avatar(producer):
        return lambda asset_id, seed, generated_on: zip(
            ("original", "thumbnail"), producer(seed), strict=True
        )

    kinds = {
        "raster": "illustration",
        "svg": "illustration",
        "wav": "audio",
        "avi": "video",
        "pdf": "document",
    }
    for i in range(config.assets):
        family = FAMILIES[i % len(FAMILIES)]
        add_asset(family, kinds[family], f"Ahata original {family} {{}} · 見本", fixture(family))
    pools = {
        "person": [
            add_asset(
                "person_avatar",
                "avatar",
                "Ahata person avatar {}",
                avatar(formats.person_avatar),
            )
            for _ in range(config.person_avatars)
        ],
        "organisation": [
            add_asset(
                "organisation_emblem",
                "avatar",
                "Ahata organisation emblem {}",
                avatar(formats.organisation_emblem),
            )
            for _ in range(config.organisation_avatars)
        ],
    }
    portrait_manifest = json.loads(resource_text("portraits", "manifest.json"))

    def portrait(entry):
        def produce(asset_id, seed, generated_on):
            original = (
                resource_bytes("portraits", entry["file"]),
                "jpg",
                "image/jpeg",
                {"width_px": entry["width_px"], "height_px": entry["height_px"]},
                {
                    "operation": "ai_portrait",
                    "version": 1,
                    "portrait_code": entry["portrait_code"],
                    "portrait_set": entry["portrait_set"],
                    "presentation": entry["presentation"],
                    "source_sha256": entry["source_sha256"],
                    "generator": portrait_manifest["generator"],
                    "preparation": portrait_manifest["preparation"],
                },
            )
            thumbnail = (
                resource_bytes("portraits", entry["thumbnail_file"]),
                "jpg",
                "image/jpeg",
                {
                    "width_px": entry["thumbnail_width_px"],
                    "height_px": entry["thumbnail_height_px"],
                },
                {"operation": "resize", "resampling": "lanczos", "prepared": True},
            )
            for data, key in ((original[0], "sha256"), (thumbnail[0], "thumbnail_sha256")):
                if sha256(data) != entry[key]:
                    raise ValueError("portrait file differs from its manifest")
            return (("original", original), ("thumbnail", thumbnail))

        return produce

    for name, count in (("formal", config.formal_portraits), ("casual", config.casual_portraits)):
        entries = [e for e in portrait_manifest["portraits"] if e["portrait_set"] == name]
        if count > len(entries):
            raise ValueError(f"only {len(entries)} {name} portraits are available")
        chosen = [
            add_asset(
                "ai_portrait",
                "portrait",
                f"Ahata {name} portrait {{}}",
                portrait(entry),
                "ai_generated",
                portrait_manifest["generator"],
            )
            for entry in entries[:count]
        ]
        pools[name] = chosen
        for presentation in PRESENTATIONS:
            pools[name, presentation] = [
                asset_id
                for asset_id, entry in zip(chosen, entries, strict=False)
                if entry["presentation"] == presentation
            ]
    employees = {r["person_party_id"] for r in source.row_maps()["core_employee"]}
    suggested = {
        r["party_id"]: name_presentation(r["given_name"], r["name_locale"])
        for r in source.row_maps()["core_person"]
    }
    if config.organisation_avatars:
        for party in source.row_maps()["core_party"]:
            if party["party_kind"] == "organisation":
                pool = pools["organisation"]
            elif config.formal_portraits:
                name = "formal" if party["party_id"] in employees else "casual"
                # A name that suggests neither or both draws from the whole set.
                pool = pools.get((name, suggested[party["party_id"]])) or pools[name]
            else:
                pool = pools["person"]
            pick = sha256(
                canonical_json(["ahatadb-avatar-v1", core.seed, party["party_id"]]).encode()
            )
            add(
                m.PartyAvatar(
                    party["party_id"],
                    pool[int(pick[:8], 16) % len(pool)],
                    core.as_of_date.isoformat(),
                )
            )
    modules["media"] = {
        "schema_version": "0.2.0",
        "config": asdict(config),
        "schema_sha256": sha256(resource_text("schema", "media.sql").encode()),
        "lock_sha256": sha256(resource_text("requirements", "media.txt").encode()),
        "processor": processor,
        "portraits_sha256": sha256(resource_bytes("portraits", "manifest.json")),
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
