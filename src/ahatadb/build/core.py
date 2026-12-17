"""Assemble AhataCore.sqlite from a validated source without network access."""

import os
import tempfile
from contextlib import closing
from pathlib import Path

from ahatadb.backends.sqlite import connect, schema_sql, validate_connection, validate_database
from ahatadb.model.snapshot import Snapshot
from ahatadb.resources import canonical_json, runtime_identity, sha256
from ahatadb.validation import ValidationError, config_from_json, validate_source


def build_core(snapshot: Snapshot, destination: Path, *, overwrite: bool = False) -> dict:
    validate_source(snapshot)
    identities = dict(snapshot.identities)
    if identities["schema_sha256"] != sha256(schema_sql().encode()):
        raise ValidationError(["snapshot requires a different schema; migration is not supported"])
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
                connection.executescript("BEGIN IMMEDIATE;\n" + schema_sql())
                manager_updates = []
                for table in snapshot.tables:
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
                    "INSERT INTO meta_build VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        1,
                        snapshot.dataset_id,
                        "AhataCore",
                        config.as_of_date.isoformat(),
                        snapshot.config_json,
                        sha256(snapshot.config_json.encode()),
                        identities["generator_sha256"],
                        identities["fixture_sha256"],
                        identities["schema_sha256"],
                        identities["lock_sha256"],
                        identities["runtime_json"],
                        canonical_json(runtime_identity()),
                        "All personal and organisational records are synthetic. Educational use.",
                    ),
                )
                connection.execute("INSERT INTO meta_module VALUES ('core', '0.1.0')")
                connection.executemany(
                    "INSERT INTO meta_table_digest VALUES (?, ?, ?)",
                    [(t.spec.name, len(t.rows), t.digest()) for t in snapshot.tables],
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
