"""Create fresh native namespaces from the canonical source; never replace existing data."""

import json
import re
from contextlib import closing
from decimal import Decimal

from ahatadb.backends.render import statements
from ahatadb.backends.server import (
    Session,
    dialect_identity,
    expected_objects,
    namespace_name,
    native_sql,
)
from ahatadb.backends.sqlite import schema_sql
from ahatadb.distributions import (
    DISTRIBUTIONS,
    MODULE_ORDER,
    SCHEMA_VERSIONS,
    distribution_by_name,
)
from ahatadb.model.core import TABLES as CORE_TABLES
from ahatadb.model.snapshot import Snapshot, TableData, table_specs
from ahatadb.resources import (
    canonical_json,
    resource_text,
    runtime_identity,
    sha256,
    source_identities,
)
from ahatadb.validation import ValidationError, config_from_json, validate_rows, validate_source


def project(snapshot, selection):
    validate_source(snapshot)
    selected = DISTRIBUTIONS[selection]
    modules = json.loads(snapshot.modules_json)
    if dict(snapshot.identities)["schema_sha256"] != sha256(schema_sql().encode()):
        raise ValidationError(["source requires a different Core schema"])
    for name, info in modules.items():
        if info["schema_sha256"] != sha256(schema_sql(name).encode()):
            raise ValidationError([f"source requires a different {name} schema"])
    if not set(selected.modules) <= set(modules):
        raise ValueError("source is missing required distribution modules/bridges")
    specs = table_specs(canonical_json({m: modules[m] for m in selected.modules}))
    return tuple(
        TableData(t.spec, ()) if selected.without_blobs and t.spec.name == "media_blob" else t
        for t in snapshot.tables
        if t.spec in specs
    )


def portable_values(tables, engine):
    keys = set()
    if engine != "postgresql":
        for module in ("core", *MODULE_ORDER):
            for statement in statements(native_sql(engine, module)):
                table = re.match(r"CREATE TABLE (\w+)", statement)
                if table:
                    keys.update(
                        (table[1], key)
                        for key in re.findall(r"^\s+(\w+) VARCHAR\(191\)", statement, re.M)
                    )
    for table in tables:
        for row in table.values():
            for key, value in zip(table.spec.columns, row, strict=True):
                if isinstance(value, str):
                    if "\x00" in value:
                        raise ValueError("native builds require text without NUL characters")
                    value.encode("utf-8")
                    if (table.spec.name, key) in keys and len(value) > 191:
                        raise ValueError(
                            f"{table.spec.name}.{key}: "
                            "MySQL/MariaDB indexed text exceeds 191 characters"
                        )


def table_data(session, modules):
    result = []
    for spec in table_specs(canonical_json({m: {} for m in modules})):
        query = f"SELECT {', '.join(spec.columns)} FROM {spec.name} "
        query += f"ORDER BY {', '.join(spec.primary_key)}"
        rows = []
        for row in session.rows(query):
            values = [
                bytes(row[c]) if isinstance(row[c], (memoryview, bytearray)) else row[c]
                for c in spec.columns
            ]
            rows.append(spec.record_type(*values))
        result.append(TableData(spec, tuple(rows)))
    return tuple(result)


def _source_identity(build):
    return tuple(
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


def validate_session(session, *, check_digests=True):
    builds = session.rows("SELECT * FROM meta_build")
    backend = session.rows("SELECT * FROM meta_backend")
    if (
        len(builds) != 1
        or len(backend) != 1
        or builds[0]["build_id"] != 1
        or backend[0]["build_id"] != 1
    ):
        raise ValidationError(["missing native completion/build metadata"])
    build, backend = builds[0], backend[0]
    for key in ("dialect_sha256", "catalogue_sha256", "adapter_identity", "driver_lock_sha256"):
        if not isinstance(backend[key], str) or re.fullmatch(r"[0-9a-f]{64}", backend[key]) is None:
            raise ValidationError(["invalid native adapter metadata"])
    selected = distribution_by_name(build["distribution_name"])
    if (
        backend["backend_name"] != session.engine
        or backend["backend_schema_version"] != "0.1.0"
        or backend["dialect_sha256"] != dialect_identity(session.engine, selected.modules)
    ):
        raise ValidationError(["native backend/dialect identity mismatch"])
    if session.objects() != expected_objects(session.engine, selected.modules):
        raise ValidationError(["native table/view/trigger/function inventory mismatch"])
    if session.engine == "mysql" and session.rows(
        "SELECT constraint_name FROM information_schema.table_constraints "
        "WHERE constraint_schema=%s AND constraint_type='CHECK' AND enforced<>'YES'",
        (session.namespace,),
    ):
        raise ValidationError(["native CHECK enforcement is disabled"])
    if session.catalogue_digest() != backend["catalogue_sha256"]:
        raise ValidationError(["native schema catalogue differs from the completed build"])
    expected_modules = sorted((m, SCHEMA_VERSIONS[m]) for m in ("core", *selected.modules))
    actual_modules = [
        tuple(r.values())
        for r in session.rows(
            "SELECT module_name,schema_version FROM meta_module ORDER BY module_name"
        )
    ]
    if actual_modules != expected_modules:
        raise ValidationError(["native module inventory mismatch"])
    manifest = json.loads(build["source_manifest_json"])
    if (
        canonical_json(manifest) != build["source_manifest_json"]
        or sha256(build["source_manifest_json"].encode()) != build["dataset_id"]
        or manifest.get("snapshot_version") not in (2, 3)
        or manifest.get("core_schema_version") != "0.2.0"
        or manifest.get("identities") != dict(_source_identity(build))
        or manifest.get("config_json") != build["config_json"]
    ):
        raise ValidationError(["native source manifest identity mismatch"])
    source_specs = table_specs(canonical_json(manifest["modules"]))
    if build["schema_sha256"] != sha256(schema_sql().encode()):
        raise ValidationError(["native source Core schema identity mismatch"])
    for name, info in manifest["modules"].items():
        if info["schema_sha256"] != sha256(schema_sql(name).encode()):
            raise ValidationError(["native source module schema identity mismatch"])
    if ("media" in manifest["modules"]) != (manifest["snapshot_version"] == 3):
        raise ValidationError(["native source snapshot format/module mismatch"])
    if len(manifest["tables"]) != len(source_specs):
        raise ValidationError(["source manifest table inventory mismatch"])
    for entry, spec in zip(manifest["tables"], source_specs, strict=True):
        if any(entry.get(k) != v for k, v in spec.schema().items()):
            raise ValidationError(["source table specification mismatch"])
    if not set(selected.modules) <= set(manifest["modules"]):
        raise ValidationError(["native projection is missing source modules"])
    config = config_from_json(build["config_json"])
    if (
        build["config_sha256"] != sha256(build["config_json"].encode())
        or build["as_of_date"] != config.as_of_date.isoformat()
    ):
        raise ValidationError(["native configuration/date identity mismatch"])
    tables = table_data(session, selected.modules)
    if selected.without_blobs and any(t.rows for t in tables if t.spec.name == "media_blob"):
        raise ValidationError(["AhataLite must contain zero BLOB payload rows"])
    snapshot = Snapshot(
        build["config_json"],
        _source_identity(build),
        tables,
        canonical_json({m: manifest["modules"][m] for m in selected.modules}),
    )
    if check_digests:
        validate_source(snapshot)
        materialised = {
            r["table_name"]: (r["row_count"], r["logical_sha256"])
            for r in session.rows("SELECT * FROM meta_table_digest")
        }
        expected = {t.spec.name: (len(t.rows), t.digest()) for t in tables}
        source = {e["name"]: (e["row_count"], e["logical_sha256"]) for e in manifest["tables"]}
        if materialised != expected:
            raise ValidationError(["native materialised row digest mismatch"])
        for name, value in expected.items():
            if name == "media_blob" and selected.without_blobs:
                continue
            if source.get(name) != value:
                raise ValidationError([f"native source projection mismatch: {name}"])
    else:
        rows = snapshot.row_maps()
        validate_rows({s.name: rows[s.name] for s in CORE_TABLES}, config.as_of_date)
        if "retail" in selected.modules:
            from ahatadb.retail_validation import validate_retail_rows

            validate_retail_rows(rows, config.as_of_date)
        if "media" in selected.modules:
            from ahatadb.media_validation import validate_media_rows

            validate_media_rows(rows, config.as_of_date)
        if "health" in selected.modules:
            from ahatadb.health_validation import validate_health_rows

            validate_health_rows(rows, config.as_of_date)
        if any(m.startswith("integration_") for m in selected.modules):
            from ahatadb.integration_validation import validate_integration_rows

            validate_integration_rows(rows, config.as_of_date)
    for view in expected_objects(session.engine, selected.modules)["views"]:
        session.rows(f"SELECT * FROM {view}")
    return {
        "valid": True,
        "engine": session.engine,
        "server_version": session.server_version,
        "namespace": session.namespace,
        "distribution": selected.name,
        "dataset_id": build["dataset_id"],
        "digest_check": check_digests,
        "row_counts": {t.spec.name: len(t.rows) for t in tables},
    }


def validate_server(engine, namespace, *, connection_env=None, check_digests=True):
    namespace_name(namespace)
    with closing(Session(engine, connection_env=connection_env)) as session:
        session.connection.rollback()
        if engine == "postgresql":
            session.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        else:
            session.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
        session.use(namespace)
        return validate_session(session, check_digests=check_digests)


def build_server(snapshot, engine, namespace, selection="all", *, connection_env=None):
    namespace_name(namespace)
    tables = project(snapshot, selection)
    portable_values(tables, engine)
    selected = DISTRIBUTIONS[selection]
    with closing(Session(engine, connection_env=connection_env)) as session:
        owned = False
        try:
            session.create(namespace)
            owned = True
            session.use(namespace)
            session.apply(selected.modules)
            if session.objects() != expected_objects(engine, selected.modules):
                raise ValidationError(["new native schema inventory mismatch"])
            signature = session.catalogue_digest()
            if engine != "postgresql":
                session.connection.begin()
            managers = []
            for table in tables:
                columns = ", ".join(table.spec.columns)
                placeholders = ", ".join("%s" for _ in table.spec.columns)
                values = list(table.values())
                if table.spec.name == "core_employee":
                    index = table.spec.columns.index("manager_employee_id")
                    managers = [(r[index], r[0]) for r in values if r[index] is not None]
                    values = [r[:index] + (None,) + r[index + 1 :] for r in values]
                if values:
                    session.many(
                        f"INSERT INTO {table.spec.name} ({columns}) VALUES ({placeholders})", values
                    )
            if managers:
                session.many(
                    "UPDATE core_employee SET manager_employee_id=%s WHERE employee_id=%s", managers
                )
            identities = dict(snapshot.identities)
            config = config_from_json(snapshot.config_json)
            session.execute(
                "INSERT INTO meta_build VALUES (" + ", ".join(["%s"] * 14) + ")",
                (
                    1,
                    snapshot.dataset_id,
                    selected.name,
                    config.as_of_date.isoformat(),
                    snapshot.config_json,
                    sha256(snapshot.config_json.encode()),
                    identities["generator_sha256"],
                    identities["fixture_sha256"],
                    identities["schema_sha256"],
                    identities["lock_sha256"],
                    identities["runtime_json"],
                    canonical_json(runtime_identity()),
                    (
                        "All personal, organisational and clinical records are synthetic. "
                        "Educational use; not clinical guidance."
                    ),
                    canonical_json(snapshot.manifest()),
                ),
            )
            modules = json.loads(snapshot.modules_json)
            session.many(
                "INSERT INTO meta_module VALUES (%s,%s)",
                [("core", "0.2.0")] + [(m, modules[m]["schema_version"]) for m in selected.modules],
            )
            session.many(
                "INSERT INTO meta_table_digest VALUES (%s,%s,%s)",
                [(t.spec.name, len(t.rows), t.digest()) for t in tables],
            )
            session.execute(
                "INSERT INTO meta_backend VALUES (" + ", ".join(["%s"] * 9) + ")",
                (
                    1,
                    engine,
                    "0.1.0",
                    dialect_identity(engine, selected.modules),
                    signature,
                    session.server_version,
                    session.driver_version,
                    dict(source_identities())["generator_sha256"],
                    sha256(resource_text("requirements", "servers.txt").encode()),
                ),
            )
            report = validate_session(session)
            # A native round trip must reproduce every logical value, not just row counts.
            if table_data(session, selected.modules) != tables:
                raise ValidationError(["native row round trip changed source values"])
            session.connection.commit()
            return report
        except BaseException:
            session.connection.rollback()
            if owned and engine != "postgresql":
                session.drop_owned(namespace)
            raise


def build_server_set(snapshot, engine, prefix, *, connection_env=None):
    namespace_name(prefix)
    if len(prefix) > 38:
        raise ValueError("six-distribution namespace prefix cannot exceed 38 characters")
    names = {key: f"{prefix}_{key}" for key in DISTRIBUTIONS}
    with closing(Session(engine, connection_env=connection_env)) as session:
        if any(session.exists(name) for name in names.values()):
            raise FileExistsError("a target namespace already exists; choose a new prefix")
    reports = []
    created = []
    try:
        for selection, name in names.items():
            reports.append(
                build_server(snapshot, engine, name, selection, connection_env=connection_env)
            )
            created.append(name)
        return {
            "valid": True,
            "engine": engine,
            "dataset_id": snapshot.dataset_id,
            "distributions": reports,
        }
    except BaseException:
        with closing(Session(engine, connection_env=connection_env)) as session:
            for name in reversed(created):
                session.drop_owned(name)
        raise


def view_value(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def view_rows(session, name):
    return sorted(
        canonical_json([view_value(v) for v in row.values()])
        for row in session.rows(f"SELECT * FROM {name}")
    )
