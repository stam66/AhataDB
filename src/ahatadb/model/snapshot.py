"""Canonical, immutable domain tables with typed JSONL export/import."""

import json
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ahatadb.config import CoreConfig
from ahatadb.distributions import DEPENDENCIES
from ahatadb.model.core import TABLES, TableSpec
from ahatadb.resources import canonical_json, sha256


@dataclass(frozen=True, slots=True)
class TableData:
    spec: TableSpec
    rows: tuple

    def values(self):
        for row in self.rows:
            yield tuple(getattr(row, column) for column in self.spec.columns)

    def jsonl(self) -> bytes:
        return "".join(
            canonical_json(
                [
                    {"$blob": sha256(value), "byte_length": len(value)}
                    if type(value) is bytes
                    else value
                    for value in row
                ]
            )
            + "\n"
            for row in self.values()
        ).encode("utf-8")

    def digest(self) -> str:
        # The header gives each JSON value an explicit logical type and key position.
        return sha256(canonical_json(self.spec.schema()).encode() + b"\n" + self.jsonl())


@dataclass(frozen=True, slots=True)
class Snapshot:
    config_json: str
    identities: tuple[tuple[str, str], ...]
    tables: tuple[TableData, ...]
    modules_json: str = "{}"

    def manifest(self) -> dict:
        return {
            "snapshot_version": 3 if "media" in json.loads(self.modules_json) else 2,
            "core_schema_version": "0.2.0",
            "modules": json.loads(self.modules_json),
            "config_json": self.config_json,
            "identities": dict(self.identities),
            "tables": [
                dict(table.spec.schema(), row_count=len(table.rows), logical_sha256=table.digest())
                for table in self.tables
            ],
        }

    @property
    def dataset_id(self) -> str:
        return sha256(canonical_json(self.manifest()).encode("utf-8"))

    def row_maps(self) -> dict[str, list[dict]]:
        return {
            table.spec.name: [
                dict(zip(table.spec.columns, row, strict=True)) for row in table.values()
            ]
            for table in self.tables
        }


def make_snapshot(config: CoreConfig, identities: tuple, records: dict[type, list]) -> Snapshot:
    tables = []
    for spec in TABLES:
        rows = tuple(
            sorted(
                records[spec.record_type],
                key=lambda row: tuple(getattr(row, k) for k in spec.primary_key),
            )
        )
        tables.append(TableData(spec, rows))
    return Snapshot(config.canonical_json(), identities, tuple(tables))


def write_snapshot(snapshot: Snapshot, destination: Path) -> None:
    """Export once; never overwrite an existing source snapshot."""
    from ahatadb.validation import validate_source

    validate_source(snapshot)
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(f"immutable snapshot already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".ahatadb-snapshot-", dir=destination.parent))
    try:
        for table in snapshot.tables:
            (temporary / f"{table.spec.name}.jsonl").write_bytes(table.jsonl())
            for row in table.values():
                for value in row:
                    if type(value) is bytes:
                        blob = temporary / "blobs" / sha256(value)
                        blob.parent.mkdir(exist_ok=True)
                        if not blob.exists():
                            blob.write_bytes(value)
        manifest = dict(snapshot.manifest(), dataset_id=snapshot.dataset_id)
        (temporary / "manifest.json").write_text(canonical_json(manifest) + "\n", encoding="utf-8")
        if "media" in json.loads(snapshot.modules_json):
            from ahatadb.assets.provenance import manifest as provenance_manifest
            from ahatadb.assets.provenance import project_license

            (temporary / "provenance.json").write_text(
                canonical_json(provenance_manifest(snapshot)) + "\n", encoding="utf-8"
            )
            (temporary / "LICENSE").write_text(project_license(), encoding="utf-8")
        temporary.rename(destination)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def read_snapshot(directory: Path) -> Snapshot:
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text("utf-8"))
    if isinstance(manifest, dict) and manifest.get("snapshot_version") == 1:
        raise ValueError("unsupported legacy snapshot/schema version; regenerate with AhataDB 1.0")
    if (
        not isinstance(manifest, dict)
        or set(manifest)
        != {
            "snapshot_version",
            "core_schema_version",
            "modules",
            "config_json",
            "identities",
            "tables",
            "dataset_id",
        }
        or type(manifest["snapshot_version"]) is not int
        or not isinstance(manifest["modules"], dict)
        or any(not isinstance(info, dict) for info in manifest["modules"].values())
        or not isinstance(manifest["identities"], dict)
        or not isinstance(manifest["config_json"], str)
        or not isinstance(manifest["tables"], list)
        or not isinstance(manifest["dataset_id"], str)
    ):
        raise ValueError("invalid snapshot manifest structure")
    if (
        manifest.get("snapshot_version") not in (2, 3)
        or manifest.get("core_schema_version") != "0.2.0"
    ):
        raise ValueError("unsupported legacy snapshot/schema version; regenerate with AhataDB 0.2")
    modules_json = canonical_json(manifest["modules"])
    tables = []
    for spec in table_specs(modules_json):
        values = [
            json.loads(line)
            for line in (directory / f"{spec.name}.jsonl").read_text("utf-8").splitlines()
        ]
        decoded = []
        for row in values:
            if not isinstance(row, list) or len(row) != len(spec.columns):
                raise ValueError("snapshot row/column shape mismatch")
            for i, column in enumerate(spec.schema()["columns"]):
                if column["type"] == "blob":
                    reference = row[i]
                    if (
                        not isinstance(reference, dict)
                        or set(reference) != {"$blob", "byte_length"}
                        or not isinstance(reference["$blob"], str)
                        or re.fullmatch(r"[0-9a-f]{64}", reference["$blob"]) is None
                        or type(reference["byte_length"]) is not int
                        or not 1 <= reference["byte_length"] <= 10485760
                    ):
                        raise ValueError("invalid snapshot BLOB reference")
                    with (directory / "blobs" / reference["$blob"]).open("rb") as stream:
                        value = stream.read(10485761)
                    if (
                        len(value) != reference["byte_length"]
                        or sha256(value) != reference["$blob"]
                    ):
                        raise ValueError("snapshot BLOB hash/length mismatch")
                    row[i] = value
            decoded.append(spec.record_type(*row))
        tables.append(TableData(spec, tuple(decoded)))
    snapshot = Snapshot(
        manifest["config_json"],
        tuple(sorted(manifest["identities"].items())),
        tuple(tables),
        modules_json,
    )
    if dict(snapshot.manifest(), dataset_id=snapshot.dataset_id) != manifest:
        raise ValueError("snapshot manifest, row counts, types or content hashes do not match")
    from ahatadb.validation import validate_source

    validate_source(snapshot)
    if "media" in json.loads(snapshot.modules_json):
        from ahatadb.assets.provenance import manifest as provenance_manifest

        actual = json.loads((directory / "provenance.json").read_text("utf-8"))
        if actual != provenance_manifest(snapshot):
            raise ValueError("snapshot provenance manifest does not match source records")
    return snapshot


def table_specs(modules_json: str = "{}") -> tuple[TableSpec, ...]:
    modules = json.loads(modules_json)
    if not isinstance(modules, dict) or set(modules) - set(DEPENDENCIES):
        raise ValueError("unsupported source modules")
    for name in modules:
        if not set(DEPENDENCIES[name]) <= set(modules):
            raise ValueError(f"{name}: missing module dependency")
    specs = TABLES
    if "retail" in modules:
        from ahatadb.model.retail import TABLES as RETAIL_TABLES

        specs += RETAIL_TABLES
    if "media" in modules:
        from ahatadb.model.media import TABLES as MEDIA_TABLES

        specs += MEDIA_TABLES
    if "health" in modules:
        from ahatadb.model.health import TABLES as HEALTH_TABLES

        specs += HEALTH_TABLES
    from ahatadb.model.integration import MODULE_TABLES

    for name, tables in MODULE_TABLES.items():
        if name in modules:
            specs += tables
    return specs
