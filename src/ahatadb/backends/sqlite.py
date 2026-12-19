"""SQLite schema application, read-only validation and explicit connections."""

import json
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from ahatadb.distributions import SCHEMA_PATHS, SCHEMA_VERSIONS, distribution_by_name
from ahatadb.model.core import TABLES
from ahatadb.model.snapshot import Snapshot, TableData, table_specs
from ahatadb.resources import canonical_json, resource_text, sha256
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


def schema_sql(module: str = "core") -> str:
    if module not in SCHEMA_PATHS:
        raise ValueError("unsupported schema module")
    return resource_text("schema", SCHEMA_PATHS[module])


def schema_inventory(connection: sqlite3.Connection) -> dict:
    return {
        (row["type"], row["name"]): " ".join(row["sql"].split())
        for row in connection.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        )
    }


@lru_cache(maxsize=6)
def expected_inventory(distribution="AhataCore") -> dict:
    with closing(connect()) as connection:
        selected = distribution_by_name(distribution)
        connection.executescript(
            schema_sql() + "".join(schema_sql(name) for name in selected.modules)
        )
        return schema_inventory(connection)


def tables_from_connection(
    connection: sqlite3.Connection,
    *,
    include_retail=False,
    include_media=False,
    include_health=False,
    include_integration=False,
    modules=None,
) -> tuple[TableData, ...]:
    tables = []
    selected = {
        name: {}
        for name, enabled in (
            ("retail", include_retail),
            ("media", include_media),
            ("health", include_health),
        )
        if enabled
    }
    if include_integration:
        if include_retail and include_media:
            selected["integration_retail_media"] = {}
        if include_health and include_media:
            selected["integration_health_media"] = {}
    if modules is not None:
        selected = {name: {} for name in modules}
    for spec in table_specs(canonical_json(selected)):
        columns = ", ".join(spec.columns)
        order = ", ".join(spec.primary_key)
        rows = connection.execute(f"SELECT {columns} FROM {spec.name} ORDER BY {order}")
        tables.append(TableData(spec, tuple(spec.record_type(*row) for row in rows)))
    return tuple(tables)


def validate_connection(connection: sqlite3.Connection, *, check_digests: bool = True) -> dict:
    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise ValidationError(["foreign-key enforcement is disabled"])
    if connection.execute("PRAGMA user_version").fetchone()[0] == 1:
        raise ValidationError(
            ["legacy database format 1; regenerate with AhataDB 0.2 or use its 0.1 validator"]
        )
    inventory = schema_inventory(connection)
    include_retail = ("table", "retail_order") in inventory
    include_media = ("table", "media_asset") in inventory
    include_health = ("table", "health_patient") in inventory
    integrated = all((include_retail, include_media, include_health))
    if sum((include_retail, include_media, include_health)) == 2:
        raise ValidationError(["unsupported partial integrated distribution"])
    distribution = (
        "Ahata"
        if integrated
        else "AhataHealth"
        if include_health
        else "AhataMedia"
        if include_media
        else "AhataRetail"
        if include_retail
        else "AhataCore"
    )
    if inventory != expected_inventory(distribution):
        raise ValidationError(
            ["schema inventory/definitions differ from the supported distribution"]
        )
    if connection.execute("PRAGMA user_version").fetchone()[0] != 2:
        raise ValidationError(["unexpected SQLite format revision"])
    integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
    if integrity != ["ok"]:
        raise ValidationError([f"integrity_check: {integrity}"])
    violations = list(connection.execute("PRAGMA foreign_key_check"))
    if violations:
        raise ValidationError([f"foreign_key_check: {len(violations)} violation(s)"])
    builds = list(connection.execute("SELECT * FROM meta_build"))
    modules = [
        tuple(row) for row in connection.execute("SELECT * FROM meta_module ORDER BY module_name")
    ]
    if len(builds) != 1 or builds[0]["build_id"] != 1:
        raise ValidationError(["missing or incompatible build metadata"])
    build = dict(builds[0])
    if integrated:
        if build["distribution_name"] not in {"Ahata", "AhataLite"}:
            raise ValidationError(["distribution name does not match included modules"])
        distribution = build["distribution_name"]
    elif build["distribution_name"] != distribution:
        raise ValidationError(["distribution name does not match included modules"])
    selected = distribution_by_name(distribution)
    expected_modules = sorted((name, SCHEMA_VERSIONS[name]) for name in ("core", *selected.modules))
    if modules != expected_modules:
        raise ValidationError(["missing or incompatible build/module metadata"])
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
    tables = tables_from_connection(connection, modules=selected.modules)
    if selected.without_blobs and any(t.rows for t in tables if t.spec.name == "media_blob"):
        raise ValidationError(["AhataLite must contain zero BLOB payload rows"])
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
    manifest_json = build["source_manifest_json"]
    manifest = json.loads(manifest_json)
    if not isinstance(manifest, dict):
        raise ValidationError(["invalid source manifest object"])
    if (
        canonical_json(manifest) != manifest_json
        or sha256(manifest_json.encode()) != build["dataset_id"]
        or manifest.get("snapshot_version") not in (2, 3)
        or manifest.get("core_schema_version") != "0.2.0"
        or manifest.get("config_json") != build["config_json"]
        or manifest.get("identities") != dict(identities)
    ):
        raise ValidationError(["source dataset identity/manifest mismatch"])
    source_modules_json = canonical_json(manifest["modules"])
    source_specs = table_specs(source_modules_json)
    if len(manifest["tables"]) != len(source_specs):
        raise ValidationError(["source manifest table inventory mismatch"])
    for entry, spec in zip(manifest["tables"], source_specs, strict=True):
        if (
            set(entry) != {"name", "columns", "primary_key", "row_count", "logical_sha256"}
            or {key: entry[key] for key in spec.schema()} != spec.schema()
            or type(entry["row_count"]) is not int
            or entry["row_count"] < 0
            or not isinstance(entry["logical_sha256"], str)
            or len(entry["logical_sha256"]) != 64
        ):
            raise ValidationError(["invalid source manifest table declaration"])
    if include_retail and "retail" not in manifest["modules"]:
        raise ValidationError(["Retail distribution requires Retail source records"])
    if include_media and "media" not in manifest["modules"]:
        raise ValidationError(["Media distribution requires Media source records"])
    if include_health and "health" not in manifest["modules"]:
        raise ValidationError(["Health distribution requires Health source records"])
    if ("media" in manifest["modules"]) != (manifest["snapshot_version"] == 3):
        raise ValidationError(["Media source requires snapshot format 3"])
    for name, info in manifest["modules"].items():
        if info["schema_sha256"] != sha256(schema_sql(name).encode()):
            raise ValidationError([f"{name} source schema identity mismatch"])
    if not set(selected.modules) <= set(manifest["modules"]):
        raise ValidationError(["distribution requires missing source modules"])
    selected_modules = {name: manifest["modules"][name] for name in selected.modules}
    snapshot = Snapshot(build["config_json"], identities, tables, canonical_json(selected_modules))
    rows = snapshot.row_maps()
    validate_rows({spec.name: rows[spec.name] for spec in TABLES}, config.as_of_date)
    if include_retail:
        from ahatadb.retail_validation import validate_retail_rows

        validate_retail_rows(rows, config.as_of_date)
    if include_media:
        from ahatadb.media_validation import validate_media_rows

        validate_media_rows(rows, config.as_of_date)
    if include_health:
        from ahatadb.health_validation import validate_health_rows

        validate_health_rows(rows, config.as_of_date)
    if integrated:
        from ahatadb.integration_validation import validate_integration_rows

        validate_integration_rows(rows, config.as_of_date)
    if check_digests:
        validate_source(snapshot)
        digests = {
            row["table_name"]: (row["row_count"], row["logical_sha256"])
            for row in connection.execute("SELECT * FROM meta_table_digest")
        }
        expected = {table.spec.name: (len(table.rows), table.digest()) for table in tables}
        declared = {
            entry["name"]: (entry["row_count"], entry["logical_sha256"])
            for entry in manifest["tables"]
            if entry["name"] in expected
        }
        # BLOB omission is a distribution policy. Metadata/source hashes still bind
        # every available byte, while the materialised digest records actual presence.
        expected_metadata = {k: v for k, v in expected.items() if k != "media_blob"}
        declared_metadata = {k: v for k, v in declared.items() if k != "media_blob"}
        if distribution == "Ahata" and declared.get("media_blob") != expected.get("media_blob"):
            raise ValidationError(["integrated BLOB payloads differ from source"])
        if digests != expected or declared_metadata != expected_metadata:
            raise ValidationError(["domain table digest/count mismatch"])
    # Exercise all supported views only after graph validation, avoiding recursive
    # views on untrusted cyclic data. Directory cardinality must remain one per employee.
    for view in ("vw_core_organisation_tree", "vw_core_department_tree", "vw_core_primary_address"):
        connection.execute(f"SELECT * FROM {view}").fetchall()
    directory_count = connection.execute(
        "SELECT count(*) FROM vw_core_employee_directory"
    ).fetchone()[0]
    if directory_count != len(snapshot.row_maps()["core_employee"]):
        raise ValidationError(["employee directory is not one row per employee"])
    if include_retail:
        for view in (
            "vw_retail_inventory_balance",
            "vw_retail_invoice_balance",
            "vw_retail_customer_balance",
            "vw_retail_sales_by_currency",
            "vw_retail_order_summary",
        ):
            connection.execute(f"SELECT * FROM {view}").fetchall()
    if include_media:
        for view in (
            "vw_media_asset_catalogue",
            "vw_media_representation_availability",
            "vw_media_collection_contents",
            "vw_media_tag_usage",
            "vw_media_party_avatar",
        ):
            connection.execute(f"SELECT * FROM {view}").fetchall()
    if include_health:
        for view in (
            "vw_health_encounter_summary",
            "vw_health_lab_result",
            "vw_health_active_prescription",
        ):
            connection.execute(f"SELECT * FROM {view}").fetchall()
        summary_count = connection.execute(
            "SELECT count(*) FROM vw_health_encounter_summary"
        ).fetchone()[0]
        if summary_count != len(rows["health_encounter"]):
            raise ValidationError(["Health summary is not one row per encounter"])
    if integrated:
        for view in (
            "vw_integration_product_asset",
            "vw_integration_patient_asset",
            "vw_integration_report_asset",
        ):
            connection.execute(f"SELECT * FROM {view}").fetchall()
    return {
        "valid": True,
        "distribution": distribution,
        "dataset_id": build["dataset_id"],
        "digest_check": check_digests,
        "row_counts": {table.spec.name: len(table.rows) for table in tables},
    }


def validate_database(path: Path, *, check_digests: bool = True) -> dict:
    with closing(connect(path, read_only=True)) as connection:
        return validate_connection(connection, check_digests=check_digests)
