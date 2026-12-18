"""Stage, validate and atomically expose a complete immutable six-file build set."""

import json
import shutil
import tempfile
from contextlib import closing
from pathlib import Path

from ahatadb.assets.provenance import manifest as provenance_manifest
from ahatadb.assets.provenance import project_license
from ahatadb.backends.sqlite import connect, tables_from_connection, validate_database
from ahatadb.build.core import build_distribution
from ahatadb.distributions import DISTRIBUTIONS, MODULE_ORDER
from ahatadb.model.snapshot import Snapshot, TableData, table_specs
from ahatadb.resources import canonical_json, sha256
from ahatadb.validation import ValidationError, validate_source


def validate_build_set(directory: Path):
    directory = Path(directory)
    manifest = json.loads((directory / "build-set.json").read_text("utf-8"))
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"build_set_version", "dataset_id", "source_manifest", "files"}
        or type(manifest["build_set_version"]) is not int
        or manifest["build_set_version"] != 1
        or sha256(canonical_json(manifest["source_manifest"]).encode()) != manifest["dataset_id"]
    ):
        raise ValidationError(["invalid build-set identity/manifest"])
    source = manifest["source_manifest"]
    if (
        not isinstance(source, dict)
        or not isinstance(source.get("modules"), dict)
        or not isinstance(source.get("tables"), list)
        or any(not isinstance(entry, dict) for entry in source["tables"])
    ):
        raise ValidationError(["invalid build-set source manifest"])
    if set(source["modules"]) != set(MODULE_ORDER):
        raise ValidationError(["six-file set requires all source modules and bridges"])
    specs = table_specs(canonical_json(source["modules"]))
    if [e["name"] for e in source["tables"]] != [s.name for s in specs]:
        raise ValidationError(["build-set source table inventory mismatch"])
    source_digests = {e["name"]: (e["row_count"], e["logical_sha256"]) for e in source["tables"]}
    files = manifest["files"]
    expected_names = {d.filename for d in DISTRIBUTIONS.values()}
    if (
        not isinstance(files, list)
        or len(files) != 6
        or any(
            not isinstance(e, dict)
            or set(e) != {"filename", "distribution", "byte_length", "file_sha256"}
            for e in files
        )
        or {e["filename"] for e in files} != expected_names
    ):
        raise ValidationError(["build-set must declare exactly the six supported filenames"])
    by_filename = {d.filename: d for d in DISTRIBUTIONS.values()}
    reports = []
    for entry in files:
        selected = by_filename[entry["filename"]]
        path = directory / selected.filename  # Fixed whitelist; never trust a supplied path.
        if (
            entry["distribution"] != selected.name
            or type(entry["byte_length"]) is not int
            or entry["byte_length"] <= 0
            or path.is_symlink()
            or not path.is_file()
            or path.stat().st_size != entry["byte_length"]
            or sha256(path.read_bytes()) != entry["file_sha256"]
        ):
            raise ValidationError(
                [f"build-set file hash/size/identity mismatch: {selected.filename}"]
            )
        report = validate_database(path)
        if (
            report["dataset_id"] != manifest["dataset_id"]
            or report["distribution"] != selected.name
        ):
            raise ValidationError([f"mixed source or wrong distribution: {selected.filename}"])
        with closing(connect(path, read_only=True)) as connection:
            tables = tables_from_connection(connection, modules=selected.modules)
            for table in tables:
                expected = source_digests[table.spec.name]
                if selected.without_blobs and table.spec.name == "media_blob":
                    expected = (0, TableData(table.spec, ()).digest())
                if (len(table.rows), table.digest()) != expected:
                    raise ValidationError(
                        [
                            f"shared source rows/payloads differ: "
                            f"{selected.filename}/{table.spec.name}"
                        ]
                    )
        if selected.name == "Ahata":
            full_source = Snapshot(
                source["config_json"],
                tuple(sorted(source["identities"].items())),
                tables,
                canonical_json(source["modules"]),
            )
            if json.loads(
                (directory / "provenance.json").read_text("utf-8")
            ) != provenance_manifest(full_source):
                raise ValidationError(["build-set provenance differs from source"])
        reports.append(report)
    if (directory / "LICENSE").read_text("utf-8") != project_license():
        raise ValidationError(["build-set MIT licence differs from project licence"])
    return {"valid": True, "dataset_id": manifest["dataset_id"], "distributions": reports}


def build_set(snapshot, destination: Path):
    """Never replace an existing directory; failures leave no partial visible set."""
    validate_source(snapshot)
    if set(json.loads(snapshot.modules_json)) != set(MODULE_ORDER):
        raise ValueError("six-file build requires all modules and integration bridges")
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(f"immutable build-set directory already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".ahatadb-set-", dir=destination.parent))
    try:
        files = []
        for selection, distribution in DISTRIBUTIONS.items():
            output = temporary / distribution.filename
            report = build_distribution(snapshot, output, selection)
            files.append(
                {
                    "filename": distribution.filename,
                    "distribution": distribution.name,
                    "byte_length": output.stat().st_size,
                    "file_sha256": report["file_sha256"],
                }
            )
        document = {
            "build_set_version": 1,
            "dataset_id": snapshot.dataset_id,
            "source_manifest": snapshot.manifest(),
            "files": files,
        }
        (temporary / "LICENSE").write_text(project_license(), encoding="utf-8")
        (temporary / "provenance.json").write_text(
            canonical_json(provenance_manifest(snapshot)) + "\n", encoding="utf-8"
        )
        # The completion manifest appears only after all six files pass individual validation.
        (temporary / "build-set.json").write_text(canonical_json(document) + "\n", encoding="utf-8")
        report = validate_build_set(temporary)
        temporary.rename(destination)
        return dict(report, output=str(destination))
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
