"""Local-only command line interface. No asset or publication commands."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from ahatadb import __version__
from ahatadb.backends.sqlite import validate_database
from ahatadb.build.core import build_core
from ahatadb.config import load_config
from ahatadb.generators.core import generate_core
from ahatadb.model.snapshot import read_snapshot, write_snapshot
from ahatadb.validation import validate_source


def _generation_arguments(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--profile", choices=("tiny", "small", "medium"))
    group.add_argument("--config", type=Path, help="custom TOML profile")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--as-of-date", help="explicit simulated date, YYYY-MM-DD")
    for name in ("people", "organisations", "employees", "departments", "locations"):
        parser.add_argument(f"--{name}", type=int)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="AhataDB synthetic example database tools")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="build AhataCore.sqlite atomically")
    _generation_arguments(build)
    build.add_argument("--from-snapshot", type=Path)
    build.add_argument("--output", type=Path, default=Path("databases/AhataCore.sqlite"))
    build.add_argument("--force", action="store_true", help="replace output only after validation")
    snapshot_parser = commands.add_parser(
        "snapshot", help="export an immutable Core source snapshot"
    )
    _generation_arguments(snapshot_parser)
    snapshot_parser.add_argument("--output", type=Path, required=True)
    validate = commands.add_parser(
        "validate", help="validate a database using a read-only connection"
    )
    validate.add_argument("database", type=Path)
    validate.add_argument(
        "--no-digest-check",
        action="store_true",
        help="check schema and semantics after edits, ignoring source counts/digests",
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            report = validate_database(args.database, check_digests=not args.no_digest_check)
        else:
            override_keys = (
                "seed",
                "as_of_date",
                "people",
                "organisations",
                "employees",
                "departments",
                "locations",
            )
            if getattr(args, "from_snapshot", None):
                if (
                    args.profile
                    or args.config
                    or any(getattr(args, k) is not None for k in override_keys)
                ):
                    parser.error("--from-snapshot cannot be combined with generation arguments")
                snapshot = read_snapshot(args.from_snapshot)
                validate_source(snapshot)
            else:
                overrides = {key: getattr(args, key) for key in override_keys}
                snapshot = generate_core(
                    load_config(args.profile or "tiny", path=args.config, **overrides)
                )
            if args.command == "snapshot":
                write_snapshot(snapshot, args.output)
                report = {"dataset_id": snapshot.dataset_id, "snapshot": str(args.output)}
            else:
                report = build_core(snapshot, args.output, overwrite=args.force)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, sqlite3.Error, RuntimeError, KeyError, TypeError) as exc:
        print(f"ahatadb: {exc}", file=sys.stderr)
        return 2
