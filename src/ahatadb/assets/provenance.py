"""Machine-readable original-asset provenance and immutable local file exports."""

import json
import shutil
import tempfile
from importlib.metadata import distribution
from pathlib import Path

from ahatadb.resources import canonical_json


def project_license():
    text = distribution("ahatadb").read_text("licenses/LICENSE")
    if not text or not text.startswith("MIT License\n"):
        raise ValueError("installed package is missing its MIT licence")
    return text


def manifest(snapshot):
    rows = snapshot.row_maps()
    if "media_asset" not in rows:
        raise ValueError("source has no Media records")
    content = {r["content_sha256"]: r for r in rows["media_content"]}
    provenance = {r["asset_id"]: r for r in rows["media_provenance"]}
    assets = []
    for asset in rows["media_asset"]:
        representations = []
        for row in rows["media_representation"]:
            if row["asset_id"] != asset["asset_id"]:
                continue
            item = dict(
                row,
                **{
                    k: v for k, v in content[row["content_sha256"]].items() if k != "content_sha256"
                },
            )
            item["recipe"] = json.loads(item.pop("recipe_json"))
            item["relative_path"] = (
                f"assets/{asset['asset_code']}/{row['representation_role']}.{row['file_extension']}"
            )
            representations.append(item)
        origin = dict(provenance[asset["asset_id"]])
        origin["recipe"] = json.loads(origin.pop("recipe_json"))
        assets.append(dict(asset, provenance=origin, representations=representations))
    return {
        "manifest_version": "1.0",
        "source_kind": "original",
        "license_id": "MIT",
        "source_dataset_id": snapshot.dataset_id,
        "media_module": json.loads(snapshot.modules_json)["media"],
        "assets": assets,
    }


def export_media(snapshot, destination: Path):
    from ahatadb.validation import validate_source

    validate_source(snapshot)
    document = manifest(snapshot)
    license_text = project_license()
    blobs = {
        r.content_sha256: r.content
        for t in snapshot.tables
        if t.spec.name == "media_blob"
        for r in t.rows
    }
    expected = {r["content_sha256"] for a in document["assets"] for r in a["representations"]}
    if not expected <= set(blobs):
        raise ValueError("Media export requires all locally available source BLOBs")
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(f"immutable Media export already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".ahatadb-media-", dir=destination.parent))
    try:
        for asset in document["assets"]:
            for representation in asset["representations"]:
                path = temporary / representation["relative_path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(blobs[representation["content_sha256"]])
        (temporary / "provenance.json").write_text(
            canonical_json(document) + "\n", encoding="utf-8"
        )
        (temporary / "LICENSE").write_text(license_text, encoding="utf-8")
        temporary.rename(destination)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return {
        "output": str(destination),
        "assets": len(document["assets"]),
        "dataset_id": snapshot.dataset_id,
    }
