"""Replay the schema and actual Core rows using another SQLite CLI (no downloads)."""

import argparse
import subprocess
from contextlib import closing
from pathlib import Path

from ahatadb.backends.sqlite import connect, schema_sql, validate_database
from ahatadb.model.core import TABLES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--sqlite", type=Path, required=True)
    args = parser.parse_args()
    report = validate_database(args.database)
    statements = ["PRAGMA foreign_keys = ON;", "BEGIN;", schema_sql()]
    with closing(connect(args.database, read_only=True)) as connection:
        names = [spec.name for spec in TABLES] + ["meta_build", "meta_module", "meta_table_digest"]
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
    run = subprocess.run(
        [str(args.sqlite), "-batch", "-bail", ":memory:"],
        input="\n".join(statements),
        text=True,
        capture_output=True,
        check=True,
    )
    counts = report["row_counts"]
    expected = [
        "1",
        "ok",
        str(counts["core_employee"]),
        str(counts["core_organisation"]),
        str(counts["core_department"]),
    ]
    assert run.stdout.splitlines() == expected, run.stdout
    version = subprocess.run(
        [str(args.sqlite), "--version"], check=True, text=True, capture_output=True
    ).stdout.strip()
    print(f"SQLite schema/data replay passed: {version}")


if __name__ == "__main__":
    main()
