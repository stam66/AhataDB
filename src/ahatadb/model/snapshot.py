"""Canonical, immutable domain tables with typed JSONL export/import."""

import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ahatadb.config import CoreConfig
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
        return "".join(canonical_json(row) + "\n" for row in self.values()).encode("utf-8")

    def digest(self) -> str:
        # The header gives each JSON value an explicit logical type and key position.
        return sha256(canonical_json(self.spec.schema()).encode() + b"\n" + self.jsonl())


@dataclass(frozen=True, slots=True)
class Snapshot:
    config_json: str
    identities: tuple[tuple[str, str], ...]
    tables: tuple[TableData, ...]

    def manifest(self) -> dict:
        return {
            "snapshot_version": 1,
            "core_schema_version": "0.1.0",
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
        manifest = dict(snapshot.manifest(), dataset_id=snapshot.dataset_id)
        (temporary / "manifest.json").write_text(canonical_json(manifest) + "\n", encoding="utf-8")
        temporary.rename(destination)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def read_snapshot(directory: Path) -> Snapshot:
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text("utf-8"))
    if manifest.get("snapshot_version") != 1 or manifest.get("core_schema_version") != "0.1.0":
        raise ValueError("unsupported snapshot/schema version")
    tables = []
    for spec in TABLES:
        values = [
            json.loads(line)
            for line in (directory / f"{spec.name}.jsonl").read_text("utf-8").splitlines()
        ]
        tables.append(TableData(spec, tuple(spec.record_type(*row) for row in values)))
    snapshot = Snapshot(
        manifest["config_json"], tuple(sorted(manifest["identities"].items())), tuple(tables)
    )
    if dict(snapshot.manifest(), dataset_id=snapshot.dataset_id) != manifest:
        raise ValueError("snapshot manifest, row counts, types or content hashes do not match")
    from ahatadb.validation import validate_source

    validate_source(snapshot)
    return snapshot
