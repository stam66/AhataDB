"""Assemble AhataCore.sqlite from a validated source without network access."""

import json
import os
import tempfile
from contextlib import closing
from pathlib import Path

from ahatadb.backends.sqlite import connect, schema_sql, validate_connection, validate_database
from ahatadb.distributions import DISTRIBUTIONS
from ahatadb.model.snapshot import Snapshot, TableData, table_specs
from ahatadb.resources import canonical_json, runtime_identity, sha256
from ahatadb.validation import ValidationError, config_from_json, validate_source


def build_core(snapshot: Snapshot, destination: Path, *, overwrite: bool = False) -> dict:
    return build_distribution(snapshot, destination, "core", overwrite=overwrite)


def build_retail(snapshot: Snapshot, destination: Path, *, overwrite: bool = False) -> dict:
    return build_distribution(snapshot, destination, "retail", overwrite=overwrite)


def build_health(snapshot: Snapshot, destination: Path, *, overwrite: bool = False) -> dict:
    return build_distribution(snapshot, destination, "health", overwrite=overwrite)


def build_media(
    snapshot: Snapshot, destination: Path, *, overwrite: bool = False, without_blobs: bool = False
) -> dict:
    return build_distribution(
        snapshot, destination, "media", overwrite=overwrite, without_blobs=without_blobs
    )


def build_integrated(snapshot: Snapshot, destination: Path, *, overwrite: bool = False) -> dict:
    return build_distribution(snapshot, destination, "all", overwrite=overwrite)


def build_lite(snapshot: Snapshot, destination: Path, *, overwrite: bool = False) -> dict:
    return build_distribution(snapshot, destination, "lite", overwrite=overwrite)


def build_distribution(snapshot, destination, selection, *, overwrite=False, without_blobs=False):
    distribution = DISTRIBUTIONS[selection]
    if without_blobs and selection != "media":
        raise ValueError(
            "--without-blobs requires a Media distribution; use Lite for the integrated file"
        )
    missing = set(distribution.modules) - set(json.loads(snapshot.modules_json))
    if missing:
        if len(distribution.modules) == 1:
            raise ValueError(
                f"{distribution.name} requires a {distribution.modules[0].title()} source snapshot"
            )
        raise ValueError(
            f"{distribution.name} requires source modules: {', '.join(sorted(missing))}"
        )
    return _build_distribution(
        snapshot,
        destination,
        overwrite=overwrite,
        distribution=distribution,
        without_blobs=without_blobs or distribution.without_blobs,
    )


def _build_distribution(
    snapshot: Snapshot,
    destination: Path,
    *,
    overwrite: bool,
    distribution,
    without_blobs: bool = False,
) -> dict:
    validate_source(snapshot)
    identities = dict(snapshot.identities)
    if identities["schema_sha256"] != sha256(schema_sql().encode()):
        raise ValidationError(["snapshot requires a different schema; migration is not supported"])
    modules = json.loads(snapshot.modules_json)
    for source_module, info in modules.items():
        if info["schema_sha256"] != sha256(schema_sql(source_module).encode()):
            raise ValidationError(
                [f"snapshot requires a different {source_module} schema; regenerate it"]
            )
    selected_modules = {name: modules[name] for name in distribution.modules}
    selected_specs = table_specs(canonical_json(selected_modules))
    selected_tables = tuple(t for t in snapshot.tables if t.spec in selected_specs)
    if without_blobs:
        selected_tables = tuple(
            TableData(t.spec, ()) if t.spec.name == "media_blob" else t for t in selected_tables
        )
    destination = Path(destination)
    if destination.suffix != ".sqlite":
        raise ValueError("database output must use the .sqlite extension")
    if destination.exists() and not overwrite:
        raise FileExistsError(f"database exists (use --force to replace): {destination}")
    if any(Path(str(destination) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise ValueError("destination has SQLite sidecars; close/checkpoint it before replacing")
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary_name = tempfile.mkstemp(
        prefix=".ahatadb-", suffix=".sqlite", dir=destination.parent
    )
    os.close(handle)
    temporary = Path(temporary_name)
    try:
        with closing(connect(temporary)) as connection:
            try:
                connection.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + schema_sql()
                    + "".join(schema_sql(name) for name in distribution.modules)
                )
                manager_updates = []
                for table in selected_tables:
                    columns = ", ".join(table.spec.columns)
                    placeholders = ", ".join("?" for _ in table.spec.columns)
                    values = list(table.values())
                    if table.spec.name == "core_employee":
                        manager_index = table.spec.columns.index("manager_employee_id")
                        manager_updates = [
                            (row[manager_index], row[0])
                            for row in values
                            if row[manager_index] is not None
                        ]
                        values = [
                            row[:manager_index] + (None,) + row[manager_index + 1 :]
                            for row in values
                        ]
                    connection.executemany(
                        f"INSERT INTO {table.spec.name} ({columns}) VALUES ({placeholders})", values
                    )
                connection.executemany(
                    "UPDATE core_employee SET manager_employee_id = ? WHERE employee_id = ?",
                    manager_updates,
                )
                config = config_from_json(snapshot.config_json)
                connection.execute(
                    "INSERT INTO meta_build VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        1,
                        snapshot.dataset_id,
                        distribution.name,
                        config.as_of_date.isoformat(),
                        snapshot.config_json,
                        sha256(snapshot.config_json.encode()),
                        identities["generator_sha256"],
                        identities["fixture_sha256"],
                        identities["schema_sha256"],
                        identities["lock_sha256"],
                        identities["runtime_json"],
                        canonical_json(runtime_identity()),
                        "All personal, organisational and clinical records are synthetic. "
                        "Educational use; not clinical guidance.",
                        canonical_json(snapshot.manifest()),
                    ),
                )
                connection.execute("INSERT INTO meta_module VALUES ('core', '0.2.0')")
                connection.executemany(
                    "INSERT INTO meta_module VALUES (?, ?)",
                    [(name, modules[name]["schema_version"]) for name in distribution.modules],
                )
                connection.executemany(
                    "INSERT INTO meta_table_digest VALUES (?, ?, ?)",
                    [(t.spec.name, len(t.rows), t.digest()) for t in selected_tables],
                )
                validate_connection(connection)  # Including subtype completeness before commit.
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        report = validate_database(
            temporary
        )  # Verify committed contents through a fresh connection.
        if overwrite:
            os.replace(temporary, destination)
        else:
            # Same-filesystem link is an atomic no-clobber publication of the local file.
            os.link(temporary, destination)
            temporary.unlink()
        return dict(report, output=str(destination), file_sha256=sha256(destination.read_bytes()))
    finally:
        temporary.unlink(missing_ok=True)
