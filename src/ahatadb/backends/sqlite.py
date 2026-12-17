"""SQLite schema application, read-only validation and explicit connections."""

import json
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from ahatadb.model.core import TABLES
from ahatadb.model.snapshot import Snapshot, TableData
from ahatadb.resources import resource_text, sha256
from ahatadb.validation import ValidationError, config_from_json, validate_rows, validate_source


def connect(path: Path | str = ":memory:", *, read_only: bool = False) -> sqlite3.Connection:
    if sqlite3.sqlite_version_info < (3, 37, 0):
        raise RuntimeError("SQLite 3.37 or later is required for STRICT tables")
    target = Path(path).resolve().as_uri() + "?mode=ro" if read_only else str(path)
    connection = sqlite3.connect(target, uri=read_only, isolation_level=None)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise RuntimeError("SQLite foreign-key enforcement is unavailable")
        if connection.execute("SELECT json_valid('{}')").fetchone()[0] != 1:
            raise RuntimeError("SQLite JSON functions are required")
        return connection
    except BaseException:
        connection.close()
        raise


def schema_sql() -> str:
    return resource_text("schema", "core.sql")


def schema_inventory(connection: sqlite3.Connection) -> dict:
    return {
        (row["type"], row["name"]): " ".join(row["sql"].split())
        for row in connection.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        )
    }


@lru_cache(maxsize=1)
def expected_inventory() -> dict:
    with closing(connect()) as connection:
        connection.executescript(schema_sql())
        return schema_inventory(connection)


def tables_from_connection(connection: sqlite3.Connection) -> tuple[TableData, ...]:
    tables = []
    for spec in TABLES:
        columns = ", ".join(spec.columns)
        order = ", ".join(spec.primary_key)
        rows = connection.execute(f"SELECT {columns} FROM {spec.name} ORDER BY {order}")
        tables.append(TableData(spec, tuple(spec.record_type(*row) for row in rows)))
    return tuple(tables)


def validate_connection(connection: sqlite3.Connection, *, check_digests: bool = True) -> dict:
    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise ValidationError(["foreign-key enforcement is disabled"])
    if schema_inventory(connection) != expected_inventory():
        raise ValidationError(["schema inventory/definitions differ from Core 0.1.0"])
    if connection.execute("PRAGMA user_version").fetchone()[0] != 1:
        raise ValidationError(["unexpected SQLite format revision"])
    integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
    if integrity != ["ok"]:
        raise ValidationError([f"integrity_check: {integrity}"])
    violations = list(connection.execute("PRAGMA foreign_key_check"))
    if violations:
        raise ValidationError([f"foreign_key_check: {len(violations)} violation(s)"])
    builds = list(connection.execute("SELECT * FROM meta_build"))
    modules = [tuple(row) for row in connection.execute("SELECT * FROM meta_module")]
    if len(builds) != 1 or builds[0]["build_id"] != 1 or modules != [("core", "0.1.0")]:
        raise ValidationError(["missing or incompatible build/module metadata"])
    build = dict(builds[0])
    config = config_from_json(build["config_json"])
    if build["config_sha256"] != sha256(build["config_json"].encode()):
        raise ValidationError(["configuration digest mismatch"])
    if build["as_of_date"] != config.as_of_date.isoformat():
        raise ValidationError(["simulated date differs from source configuration"])
    if build["schema_sha256"] != sha256(schema_sql().encode()):
        raise ValidationError(["source schema identity mismatch"])
    for key in ("source_runtime_json", "build_runtime_json"):
        if set(json.loads(build[key])) != {"python", "sqlite", "faker"}:
            raise ValidationError([f"invalid {key}"])
    tables = tables_from_connection(connection)
    identities = tuple(
        sorted(
            {
                "generator_sha256": build["generator_identity"],
                "fixture_sha256": build["fixture_sha256"],
                "schema_sha256": build["schema_sha256"],
                "lock_sha256": build["lock_sha256"],
                "runtime_json": build["source_runtime_json"],
            }.items()
        )
    )
    snapshot = Snapshot(build["config_json"], identities, tables)
    validate_rows(snapshot.row_maps(), config.as_of_date)
    if check_digests:
        validate_source(snapshot)
        digests = {
            row["table_name"]: (row["row_count"], row["logical_sha256"])
            for row in connection.execute("SELECT * FROM meta_table_digest")
        }
        expected = {table.spec.name: (len(table.rows), table.digest()) for table in tables}
        if digests != expected:
            raise ValidationError(["domain table digest/count mismatch"])
        if snapshot.dataset_id != build["dataset_id"]:
            raise ValidationError(["source dataset identity mismatch"])
    # Exercise all supported views only after graph validation, avoiding recursive
    # views on untrusted cyclic data. Directory cardinality must remain one per employee.
    for view in ("vw_core_organisation_tree", "vw_core_department_tree", "vw_core_primary_address"):
        connection.execute(f"SELECT * FROM {view}").fetchall()
    directory_count = connection.execute(
        "SELECT count(*) FROM vw_core_employee_directory"
    ).fetchone()[0]
    if directory_count != len(snapshot.row_maps()["core_employee"]):
        raise ValidationError(["employee directory is not one row per employee"])
    return {
        "valid": True,
        "distribution": "AhataCore",
        "dataset_id": build["dataset_id"],
        "digest_check": check_digests,
        "row_counts": {table.spec.name: len(table.rows) for table in tables},
    }


def validate_database(path: Path, *, check_digests: bool = True) -> dict:
    with closing(connect(path, read_only=True)) as connection:
        return validate_connection(connection, check_digests=check_digests)
