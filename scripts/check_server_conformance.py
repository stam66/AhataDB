"""Build or verify six native projections against one source and its SQLite set."""

import argparse
import json
from contextlib import closing
from pathlib import Path

from ahatadb.backends.server import ENGINES, Session
from ahatadb.backends.sqlite import connect, tables_from_connection
from ahatadb.build.server import (
    build_server_set,
    table_data,
    validate_server,
    view_rows,
    view_value,
)
from ahatadb.distributions import DISTRIBUTIONS
from ahatadb.model.snapshot import read_snapshot
from ahatadb.resources import canonical_json, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=ENGINES, required=True)
    parser.add_argument("--from-snapshot", type=Path, required=True)
    parser.add_argument("--sqlite-set", type=Path, required=True)
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--connection-env")
    parser.add_argument(
        "--use-existing", action="store_true", help="verify instead of creating namespaces"
    )
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        raise FileExistsError("conformance report already exists; choose a new path")
    snapshot = read_snapshot(args.from_snapshot)
    manifest = json.loads((args.sqlite_set / "build-set.json").read_text("utf-8"))
    if manifest["dataset_id"] != snapshot.dataset_id:
        raise ValueError("SQLite set and canonical source differ")
    entries = {entry["filename"]: entry for entry in manifest["files"]}
    if not args.use_existing:
        build_server_set(snapshot, args.engine, args.prefix, connection_env=args.connection_env)
    checks = []
    for selection, distribution in DISTRIBUTIONS.items():
        namespace = args.prefix + "_" + selection
        report = validate_server(args.engine, namespace, connection_env=args.connection_env)
        if report["dataset_id"] != snapshot.dataset_id:
            raise ValueError("native namespace has a different source identity")
        path = args.sqlite_set / distribution.filename
        entry = entries[distribution.filename]
        if (
            path.stat().st_size != entry["byte_length"]
            or sha256(path.read_bytes()) != entry["file_sha256"]
        ):
            raise ValueError("SQLite reference file no longer matches its validated set")
        with (
            closing(Session(args.engine, connection_env=args.connection_env)) as session,
            closing(connect(path, read_only=True)) as reference,
        ):
            session.use(namespace)
            actual = table_data(session, distribution.modules)
            expected = tables_from_connection(reference, modules=distribution.modules)
            if actual != expected:
                raise ValueError("native table rows differ from SQLite reference")
            view_checks = []
            for view in session.objects()["views"]:
                query = f"SELECT * FROM {view}"
                cursor = reference.execute(query)
                names = [c[0] for c in cursor.description]
                expected_rows = sorted(
                    canonical_json([view_value(v) for v in r]) for r in cursor.fetchall()
                )
                columns = session.rows(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position",
                    (namespace, view),
                )
                if [r["column_name"] for r in columns] != names or view_rows(
                    session, view
                ) != expected_rows:
                    raise ValueError(f"native view differs from SQLite: {view}")
                view_checks.append({"name": view, "rows": len(expected_rows)})
            checks.append(dict(report, table_values_match_sqlite=True, views=view_checks))
    document = {
        "valid": True,
        "engine": args.engine,
        "dataset_id": snapshot.dataset_id,
        "distributions": checks,
        "canonical_source": str(args.from_snapshot),
        "sqlite_reference": str(args.sqlite_set),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "valid": True,
                "engine": args.engine,
                "dataset_id": snapshot.dataset_id,
                "distributions": len(checks),
                "report": str(args.report),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
