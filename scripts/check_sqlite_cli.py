"""Replay a distribution's schema/data using another SQLite CLI (no downloads)."""

import argparse
import subprocess
from contextlib import closing
from pathlib import Path

from ahatadb.backends.sqlite import connect, schema_sql, validate_database
from ahatadb.distributions import distribution_by_name
from ahatadb.model.snapshot import table_specs
from ahatadb.resources import canonical_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--sqlite", type=Path, required=True)
    args = parser.parse_args()
    report = validate_database(args.database)
    selected = distribution_by_name(report["distribution"])
    include_retail = "retail" in selected.modules
    include_media = "media" in selected.modules
    include_health = "health" in selected.modules
    statements = ["PRAGMA foreign_keys = ON;", "BEGIN;", schema_sql()]
    statements.extend(schema_sql(name) for name in selected.modules)
    with closing(connect(args.database, read_only=True)) as connection:
        specs = table_specs(canonical_json({name: {} for name in selected.modules}))
        names = [spec.name for spec in specs] + ["meta_build", "meta_module", "meta_table_digest"]
        for name in names:
            columns = [r["name"] for r in connection.execute(f"PRAGMA table_info({name})")]
            keys = [r["name"] for r in connection.execute(f"PRAGMA table_info({name})") if r["pk"]]
            rows = connection.execute(f"SELECT * FROM {name} ORDER BY {', '.join(keys)}")
            for row in rows:
                literals = [
                    connection.execute("SELECT quote(?)", (value,)).fetchone()[0] for value in row
                ]
                statements.append(
                    f"INSERT INTO {name} ({', '.join(columns)}) VALUES ({', '.join(literals)});"
                )
    statements += [
        "COMMIT;",
        "PRAGMA foreign_keys;",
        "PRAGMA integrity_check;",
        "PRAGMA foreign_key_check;",
        "SELECT count(*) FROM vw_core_employee_directory;",
        "SELECT count(*) FROM vw_core_organisation_tree;",
        "SELECT count(*) FROM vw_core_department_tree;",
    ]
    counts = report["row_counts"]
    expected = [
        "1",
        "ok",
        str(counts["core_employee"]),
        str(counts["core_organisation"]),
        str(counts["core_department"]),
    ]
    if include_retail:
        statements.extend(
            [
                "SELECT count(*) FROM vw_retail_order_summary;",
                "SELECT count(*) FROM vw_retail_invoice_balance;",
                "SELECT count(*) FROM vw_retail_inventory_balance;",
            ]
        )
        expected.extend(
            [
                str(counts["retail_order"]),
                str(counts["retail_invoice"]),
                str(counts["retail_warehouse"] * counts["retail_product"]),
            ]
        )
    if include_media:
        statements.extend(
            [
                "SELECT count(*) FROM vw_media_asset_catalogue;",
                "SELECT count(*) FROM vw_media_representation_availability;",
                "SELECT count(*) FROM media_blob;",
            ]
        )
        expected.extend(
            [
                str(counts["media_asset"]),
                str(counts["media_representation"]),
                str(counts["media_blob"]),
            ]
        )
    if include_health:
        statements.extend(
            [
                "SELECT count(*) FROM vw_health_encounter_summary;",
                "SELECT count(*) FROM vw_health_lab_result;",
                "SELECT count(*) FROM health_report;",
            ]
        )
        expected.extend(
            [
                str(counts["health_encounter"]),
                str(counts["health_lab_result"]),
                str(counts["health_report"]),
            ]
        )
    if "integration_retail_media" in selected.modules:
        for name in ("product_asset", "patient_asset", "report_asset"):
            statements.append(f"SELECT count(*) FROM vw_integration_{name};")
            expected.append(str(counts[f"integration_{name}"]))
    run = subprocess.run(
        [str(args.sqlite), "-batch", "-bail", ":memory:"],
        input="\n".join(statements),
        text=True,
        capture_output=True,
        check=True,
    )
    assert run.stdout.splitlines() == expected, run.stdout
    version = subprocess.run(
        [str(args.sqlite), "--version"], check=True, text=True, capture_output=True
    ).stdout.strip()
    print(f"SQLite schema/data replay passed: {version}")


if __name__ == "__main__":
    main()
