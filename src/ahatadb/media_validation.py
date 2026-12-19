"""Media metadata, original provenance, derivative and binary consistency checks."""

import json
import re
import struct
from collections import Counter, defaultdict
from datetime import date

from ahatadb.assets.formats import probe
from ahatadb.media_config import MediaConfig
from ahatadb.model import media as m
from ahatadb.names import name_presentation
from ahatadb.resources import canonical_json, resource_text, sha256
from ahatadb.validation import ValidationError, _cycles, config_from_json

MIME_EXTENSIONS = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/svg+xml": "svg",
    "audio/wav": "wav",
    "video/x-msvideo": "avi",
    "application/pdf": "pdf",
}


def validate_media_rows(tables, as_of_date):
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    for spec in m.TABLES:
        for row in tables[spec.name]:
            require(set(row) == set(spec.columns), f"{spec.name}: column mismatch")
            if errors:
                raise ValidationError(errors)
            for column in spec.schema()["columns"]:
                key, value = column["name"], row[column["name"]]
                if value is None:
                    require(column["nullable"], f"{spec.name}.{key}: required field is NULL")
                    continue
                expected = {"integer": int, "text": str, "blob": bytes}[column["type"]]
                require(type(value) is expected, f"{spec.name}.{key}: wrong logical type")
                if type(value) is not expected:
                    continue
                if expected is str:
                    require(bool(value.strip()), f"{spec.name}.{key}: blank text")
                if key == "asset_code":
                    require(
                        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value) is not None,
                        "media_asset: asset code must be a safe portable path segment",
                    )
                if expected is int:
                    require(-(2**63) <= value < 2**63, f"{spec.name}.{key}: integer range")
                if expected is int and (key.endswith("_id") or key == "position_index"):
                    require(value > 0, f"{spec.name}.{key}: nonpositive identifier/position")
                if key.endswith("sha256") or key == "generation_seed":
                    require(
                        re.fullmatch(r"[0-9a-f]{64}", value) is not None,
                        f"{spec.name}: invalid content hash/seed",
                    )
                if key == "byte_length" or expected is bytes:
                    length = value if expected is int else len(value)
                    require(1 <= length <= 10485760, f"{spec.name}: byte length outside bounds")
                if key in ("width_px", "height_px", "duration_ms", "page_count"):
                    limit = {
                        "width_px": 4096,
                        "height_px": 4096,
                        "duration_ms": 60000,
                        "page_count": 100,
                    }[key]
                    require(1 <= value <= limit, f"{spec.name}: physical metadata outside bounds")
                if key.endswith("_on"):
                    try:
                        parsed = date.fromisoformat(value)
                        require(
                            parsed.isoformat() == value and parsed <= as_of_date,
                            f"{spec.name}: invalid/future date",
                        )
                    except ValueError:
                        errors.append(f"{spec.name}: invalid calendar date")
                if key.endswith("_json"):
                    try:
                        parsed = json.loads(value)
                        require(
                            isinstance(parsed, dict) and canonical_json(parsed) == value,
                            f"{spec.name}: recipe must be a canonical JSON object",
                        )
                    except ValueError:
                        errors.append(f"{spec.name}: invalid recipe JSON")
            if errors:
                raise ValidationError(errors)
        for key in (spec.primary_key, *m.UNIQUE_KEYS.get(spec.name, ())):
            values = [tuple(row[col] for col in key) for row in tables[spec.name]]
            require(len(values) == len(set(values)), f"{spec.name}: duplicate key {key}")
    indexes = {}
    for child, cols, parent, pcols in m.FOREIGN_KEYS:
        index = parent, pcols
        if index not in indexes:
            indexes[index] = {tuple(row[c] for c in pcols) for row in tables[parent]}
        for row in tables[child]:
            value = tuple(row[col] for col in cols)
            require(
                None in value or value in indexes[index], f"{child}: missing {parent} reference"
            )
    if errors:
        raise ValidationError(errors)

    assets = {r["asset_id"]: r for r in tables["media_asset"]}
    provenance = {r["asset_id"]: r for r in tables["media_provenance"]}
    contents = {r["content_sha256"]: r for r in tables["media_content"]}
    representations = {r["representation_id"]: r for r in tables["media_representation"]}
    per_asset = defaultdict(list)
    content_uses = Counter()
    blob_map = {r["content_sha256"]: r["content"] for r in tables["media_blob"]}
    _cycles(
        tables["media_representation"],
        "representation_id",
        "parent_representation_id",
        errors,
        "media_representation",
    )
    for row in tables["media_content"]:
        require(row["mime_type"] in MIME_EXTENSIONS, "media_content: unsupported MIME type")
    for row in tables["media_representation"]:
        per_asset[row["asset_id"]].append(row)
        content_uses[row["content_sha256"]] += 1
        mime = contents[row["content_sha256"]]["mime_type"]
        require(
            row["file_extension"] == MIME_EXTENSIONS.get(mime),
            "media_representation: MIME/extension mismatch",
        )
        role, parent_id = row["representation_role"], row["parent_representation_id"]
        require(role in {"original", "preview", "thumbnail"}, "media_representation: invalid role")
        require(
            (role == "original") == (parent_id is None),
            "media_representation: role/parent mismatch",
        )
        if mime.startswith("image/") or mime == "video/x-msvideo":
            require(
                row["width_px"] is not None and row["height_px"] is not None,
                "media_representation: dimensions missing",
            )
        else:
            require(
                row["width_px"] is None and row["height_px"] is None,
                "media_representation: unexpected dimensions",
            )
        require(
            (row["duration_ms"] is not None) == (mime in {"audio/wav", "video/x-msvideo"}),
            "media_representation: duration missing/unexpected",
        )
        require(
            (row["page_count"] is not None) == (mime == "application/pdf"),
            "media_representation: page count missing/unexpected",
        )
        if parent_id is not None:
            parent = representations[parent_id]
            require(
                mime in {"image/png", "image/jpeg"} and parent["width_px"] is not None,
                "media_representation: only raster derivatives are supported",
            )
            if all(
                value is not None
                for value in (
                    row["width_px"],
                    row["height_px"],
                    parent["width_px"],
                    parent["height_px"],
                )
            ):
                require(
                    row["width_px"] <= parent["width_px"]
                    and row["height_px"] <= parent["height_px"]
                    and (row["width_px"], row["height_px"])
                    != (parent["width_px"], parent["height_px"]),
                    "media_representation: derivative must reduce dimensions",
                )
    for asset_id, asset in assets.items():
        require(
            asset["is_synthetic"] == 1 and asset["contains_identifiable_people"] == 0,
            "media_asset: must be synthetic and non-identifying",
        )
        require(
            asset["asset_kind"]
            in {"photograph", "illustration", "avatar", "portrait", "audio", "video", "document"},
            "media_asset: invalid kind",
        )
        originals = [r for r in per_asset[asset_id] if r["representation_role"] == "original"]
        require(len(originals) == 1, "media_asset: exactly one original representation is required")
        require(asset_id in provenance, "media_asset: missing original provenance")
        if asset_id not in provenance or len(originals) != 1:
            continue
        origin = provenance[asset_id]
        operation = json.loads(originals[0]["recipe_json"]).get("operation")
        require(
            origin["license_id"] == "MIT"
            and origin["source_kind"]
            == ("ai_generated" if operation == "ai_portrait" else "original"),
            "media_provenance: only original or declared AI-generated MIT assets are accepted",
        )
        require(
            origin["original_content_sha256"] == originals[0]["content_sha256"],
            "media_provenance: original content hash mismatch",
        )
        require(
            origin["generated_on"] == asset["created_on"]
            and origin["recipe_json"] == originals[0]["recipe_json"],
            "media_provenance: generation date/recipe mismatch",
        )
        mime = contents[originals[0]["content_sha256"]]["mime_type"]
        expected_kind = (
            "illustration"
            if mime.startswith("image/")
            else "video"
            if mime.startswith("video/")
            else "audio"
            if mime.startswith("audio/")
            else "document"
        )
        if asset["asset_kind"] == "avatar" or operation in m.DRAWN_AVATAR_OPERATIONS:
            require(
                asset["asset_kind"] == "avatar"
                and operation in m.DRAWN_AVATAR_OPERATIONS
                and mime == "image/png",
                "media_asset: avatar kind/recipe/MIME mismatch",
            )
        elif asset["asset_kind"] == "portrait" or operation == "ai_portrait":
            require(
                asset["asset_kind"] == "portrait"
                and operation == "ai_portrait"
                and mime == "image/jpeg",
                "media_asset: portrait kind/recipe/MIME mismatch",
            )
        else:
            require(
                asset["asset_kind"] == expected_kind, "media_asset: original kind/MIME mismatch"
            )
    for digest in contents:
        require(content_uses[digest] > 0, "media_content: unreferenced content metadata")
    for digest, data in blob_map.items():
        require(
            sha256(data) == digest and len(data) == contents[digest]["byte_length"],
            "media_blob: content hash/length mismatch",
        )
        if sha256(data) != digest:
            continue
        try:
            physical = probe(data, contents[digest]["mime_type"])
        except (ValueError, OSError, KeyError, TypeError, EOFError, struct.error) as exc:
            errors.append(f"media_blob: invalid encoded content: {exc}")
            continue
        for representation in tables["media_representation"]:
            if representation["content_sha256"] == digest:
                expected = {
                    key: representation[key]
                    for key in ("width_px", "height_px", "duration_ms", "page_count")
                    if representation[key] is not None
                }
                require(
                    physical == expected,
                    "media_representation: encoded dimensions/duration/pages mismatch",
                )
    party_kinds = {r["party_id"]: r["party_kind"] for r in tables["core_party"]}
    recipes = {
        asset_id: json.loads(provenance[asset_id]["recipe_json"])
        for asset_id in assets
        if asset_id in provenance
    }
    employees = {r["person_party_id"] for r in tables["core_employee"]}
    suggested = {
        r["party_id"]: name_presentation(r["given_name"], r["name_locale"])
        for r in tables["core_person"]
    }
    available = {
        (recipe.get("portrait_set"), recipe.get("presentation"))
        for recipe in recipes.values()
        if recipe.get("operation") == "ai_portrait"
    }
    for row in tables["media_party_avatar"]:
        recipe = recipes.get(row["asset_id"], {})
        require(
            recipe.get("operation")
            in m.AVATAR_OPERATIONS.get(party_kinds.get(row["party_id"]), ()),
            "media_party_avatar: avatar does not suit the party kind",
        )
        if recipe.get("operation") == "ai_portrait":
            require(
                (recipe.get("portrait_set") == "formal") == (row["party_id"] in employees),
                "media_party_avatar: employees take formal portraits and other people casual",
            )
            wanted = suggested.get(row["party_id"])
            require(
                (recipe.get("portrait_set"), wanted) not in available
                or recipe.get("presentation") == wanted,
                "media_party_avatar: portrait does not suit the given name",
            )
    require(
        not tables["media_party_avatar"] or len(tables["media_party_avatar"]) == len(party_kinds),
        "media_party_avatar: every party requires an avatar when any is linked",
    )
    membership = {row["asset_id"] for row in tables["media_collection_item"]}
    tagged = {row["asset_id"] for row in tables["media_asset_tag"]}
    for asset_id in assets:
        require(
            asset_id in membership and asset_id in tagged,
            "media_asset: collection/tag membership missing",
        )
    if errors:
        raise ValidationError(errors)


def validate_media_source(snapshot):
    module = json.loads(snapshot.modules_json)["media"]
    if (
        not isinstance(module, dict)
        or set(module)
        != {
            "schema_version",
            "schema_sha256",
            "lock_sha256",
            "processor",
            "config",
            "portraits_sha256",
        }
        or module["schema_version"] != "0.2.0"
        or any(
            not isinstance(module[key], str) or re.fullmatch(r"[0-9a-f]{64}", module[key]) is None
            for key in ("schema_sha256", "lock_sha256", "portraits_sha256")
        )
        or not isinstance(module["processor"], dict)
        or set(module["processor"]) != {"pillow", "zlib", "jpeg", "jpeg_turbo"}
        or any(not isinstance(v, str) or not v for v in module["processor"].values())
    ):
        raise ValidationError(["invalid Media module metadata"])
    for table in snapshot.tables:
        if table.spec.name in {"media_representation", "media_provenance"}:
            for row in table.rows:
                if json.loads(row.recipe_json).get("processor") != module["processor"]:
                    raise ValidationError(["Media recipe processor differs from module provenance"])
    config = MediaConfig(**module["config"])
    rows = snapshot.row_maps()
    validate_media_rows(rows, config_from_json(snapshot.config_json).as_of_date)
    expected = {
        "asset": config.assets
        + config.person_avatars
        + config.organisation_avatars
        + config.formal_portraits
        + config.casual_portraits,
        "collection": config.collections,
        "tag": config.tags,
        "party_avatar": len(rows["core_party"]) if config.organisation_avatars else 0,
    }
    for name, count in expected.items():
        if len(rows[f"media_{name}"]) != count:
            raise ValidationError([f"media_{name}: count differs from configuration"])
    recipes = [json.loads(row["recipe_json"]) for row in rows["media_provenance"]]
    operations = Counter(recipe.get("operation") for recipe in recipes)
    sets = Counter(r.get("portrait_set") for r in recipes if r.get("operation") == "ai_portrait")
    if (
        operations["person_avatar"] != config.person_avatars
        or operations["organisation_emblem"] != config.organisation_avatars
        or sets["formal"] != config.formal_portraits
        or sets["casual"] != config.casual_portraits
    ):
        raise ValidationError(["media_asset: avatar/portrait count differs from configuration"])
    known = {
        entry["sha256"]: entry
        for entry in json.loads(resource_text("portraits", "manifest.json"))["portraits"]
    }
    for row in rows["media_provenance"]:
        recipe = json.loads(row["recipe_json"])
        if recipe.get("operation") == "ai_portrait":
            entry = known.get(row["original_content_sha256"])
            if entry is None or any(
                recipe.get(key) != entry[key]
                for key in ("portrait_code", "portrait_set", "presentation", "source_sha256")
            ):
                raise ValidationError(["media_provenance: portrait is not in the manifest"])
