"""Local generation, snapshot and validation commands. No acquisition or publishing."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from ahatadb import __version__
from ahatadb.assets.provenance import export_media
from ahatadb.backends.render import ENGINES
from ahatadb.backends.server import ServerError
from ahatadb.backends.sqlite import validate_database
from ahatadb.build.core import build_distribution
from ahatadb.build.server import build_server, build_server_set, validate_server
from ahatadb.build.set import build_set, validate_build_set
from ahatadb.config import load_config
from ahatadb.distributions import DISTRIBUTIONS
from ahatadb.generators.core import generate_core
from ahatadb.generators.health import generate_health
from ahatadb.generators.integration import generate_integration
from ahatadb.generators.media import generate_media
from ahatadb.generators.retail import generate_retail
from ahatadb.health_config import load_health_config
from ahatadb.media_config import load_media_config
from ahatadb.model.snapshot import read_snapshot, write_snapshot
from ahatadb.retail_config import load_retail_config

CORE_OVERRIDES = (
    "seed",
    "as_of_date",
    "people",
    "organisations",
    "employees",
    "departments",
    "locations",
)
RETAIL_OVERRIDES = ("customers", "suppliers", "categories", "products", "warehouses", "orders")
MEDIA_OVERRIDES = (
    "assets",
    "collections",
    "tags",
    "person_avatars",
    "organisation_avatars",
    "formal_portraits",
    "casual_portraits",
)
HEALTH_OVERRIDES = (
    "patients",
    "clinicians",
    "facilities",
    "encounters",
    "appointments",
    "history_days",
)


def _generation_arguments(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--profile", choices=("tiny", "small", "medium"))
    group.add_argument("--config", type=Path, help="custom Core TOML profile")
    parser.add_argument(
        "--module",
        choices=tuple(DISTRIBUTIONS),
        help="generation scope or source projection",
    )
    parser.add_argument(
        "--with-retail", action="store_true", help="include Retail in a Media or Health source"
    )
    parser.add_argument(
        "--with-media", action="store_true", help="include original Media in a Health source"
    )
    parser.add_argument("--health-config", type=Path, help="custom Health TOML profile")
    parser.add_argument("--media-config", type=Path, help="custom original Media TOML profile")
    parser.add_argument("--retail-config", type=Path, help="custom Retail TOML profile")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--as-of-date", help="explicit simulated date, YYYY-MM-DD")
    for name in CORE_OVERRIDES[2:] + RETAIL_OVERRIDES + MEDIA_OVERRIDES + HEALTH_OVERRIDES:
        parser.add_argument(f"--{name.replace('_', '-')}", type=int)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="AhataDB synthetic example database tools")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="build one of the six distributions atomically")
    _generation_arguments(build)
    build.add_argument("--from-snapshot", type=Path)
    build.add_argument("--output", type=Path)
    build.add_argument(
        "--without-blobs", action="store_true", help="omit Media BLOB rows while keeping metadata"
    )
    build.add_argument("--force", action="store_true", help="replace output only after validation")
    build_all = commands.add_parser(
        "build-set", help="stage all six distributions in a new directory"
    )
    _generation_arguments(build_all)
    build_all.add_argument("--from-snapshot", type=Path)
    build_all.add_argument("--output", type=Path, required=True)
    validate_all = commands.add_parser(
        "validate-set", help="verify six files, hashes and shared rows"
    )
    validate_all.add_argument("directory", type=Path)
    export = commands.add_parser("snapshot", help="export an immutable source snapshot")
    _generation_arguments(export)
    export.add_argument("--output", type=Path, required=True)
    validate = commands.add_parser(
        "validate", help="validate a database using a read-only connection"
    )
    validate.add_argument("database", type=Path)
    validate.add_argument(
        "--no-digest-check",
        action="store_true",
        help="check schema and semantics after edits, ignoring original counts/digests",
    )
    media_export = commands.add_parser(
        "export-media", help="export original files and provenance locally"
    )
    media_export.add_argument("--from-snapshot", type=Path, required=True)
    media_export.add_argument("--output", type=Path, required=True)
    discover = commands.add_parser(
        "discover-assets",
        help="search Openverse for CC0 image candidates and record them in a local ledger",
    )
    discover.add_argument("--query", required=True)
    discover.add_argument("--intended-use", required=True)
    discover.add_argument("--ledger", type=Path, required=True)
    discover.add_argument("--page-size", type=int, default=10)
    discover.add_argument("--page", type=int, default=1)
    discover.add_argument("--any-category", action="store_true", help="not only photographs")
    review = commands.add_parser(
        "review-asset", help="record a reviewed state change for a ledger candidate"
    )
    review.add_argument("--ledger", type=Path, required=True)
    review.add_argument("--id", required=True, help="Openverse record ID")
    review.add_argument("--state", required=True)
    review.add_argument("--actor", required=True)
    review.add_argument("--note", required=True)
    for name in ("build-server", "build-server-set", "validate-server"):
        native = commands.add_parser(name, help="native PostgreSQL/MySQL/MariaDB support")
        native.add_argument("--engine", choices=ENGINES, required=True)
        native.add_argument(
            "--connection-env", help="environment variable containing connection settings"
        )
        if name == "build-server-set":
            native.add_argument(
                "--prefix", required=True, help="new namespace prefix for six projections"
            )
        else:
            native.add_argument("--namespace", required=True, help="target schema/database name")
        if name == "validate-server":
            native.add_argument("--no-digest-check", action="store_true")
        else:
            native.add_argument("--from-snapshot", type=Path, required=True)
            if name == "build-server":
                native.add_argument("--module", choices=tuple(DISTRIBUTIONS), default="all")
    args = parser.parse_args(argv)
    if (
        args.command == "build"
        and args.without_blobs
        and (
            (args.module is not None and args.module != "media")
            or (args.module is None and args.from_snapshot is None)
        )
    ):
        parser.error("--without-blobs requires a Media distribution; use --module lite")
    try:
        if args.command in {"build-server", "build-server-set", "validate-server"}:
            try:
                if args.command == "validate-server":
                    report = validate_server(
                        args.engine,
                        args.namespace,
                        connection_env=args.connection_env,
                        check_digests=not args.no_digest_check,
                    )
                elif args.command == "build-server-set":
                    report = build_server_set(
                        read_snapshot(args.from_snapshot),
                        args.engine,
                        args.prefix,
                        connection_env=args.connection_env,
                    )
                else:
                    report = build_server(
                        read_snapshot(args.from_snapshot),
                        args.engine,
                        args.namespace,
                        args.module,
                        connection_env=args.connection_env,
                    )
            except (ValueError, OSError, RuntimeError, KeyError, TypeError):
                raise
            except Exception as exc:
                raise ServerError(
                    f"{args.engine} operation failed ({type(exc).__name__}); "
                    "the server returned an error"
                ) from exc
        elif args.command in ("discover-assets", "review-asset"):
            from datetime import UTC, datetime

            from ahatadb.assets import openverse

            now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            ledger = openverse.read_ledger(args.ledger)
            if args.command == "discover-assets":
                found = openverse.search(
                    args.query,
                    page_size=args.page_size,
                    page=args.page,
                    photographs_only=not args.any_category,
                )
                added = openverse.record_discovered(
                    ledger, found, query=args.query, intended_use=args.intended_use, at=now
                )
                report = {"query": args.query, "cc0_candidates": len(found), "added": added}
            else:
                changed = openverse.transition(
                    ledger, args.id, args.state, actor=args.actor, note=args.note, at=now
                )
                report = {"id": args.id, "state": changed["state"]}
            openverse.write_ledger(args.ledger, ledger)
        elif args.command == "export-media":
            report = export_media(read_snapshot(args.from_snapshot), args.output)
        elif args.command == "validate-set":
            report = validate_build_set(args.directory)
        elif args.command == "validate":
            report = validate_database(args.database, check_digests=not args.no_digest_check)
        else:
            if getattr(args, "from_snapshot", None):
                if (
                    args.profile
                    or args.config
                    or args.retail_config
                    or args.media_config
                    or args.health_config
                    or args.with_media
                    or args.with_retail
                    or any(
                        getattr(args, k) is not None
                        for k in CORE_OVERRIDES
                        + RETAIL_OVERRIDES
                        + MEDIA_OVERRIDES
                        + HEALTH_OVERRIDES
                    )
                ):
                    parser.error("--from-snapshot cannot be combined with generation arguments")
                snapshot = read_snapshot(args.from_snapshot)
                modules = json.loads(snapshot.modules_json)
                module = args.module or (
                    "all"
                    if "integration_retail_media" in modules
                    and "integration_health_media" in modules
                    else "health"
                    if "health" in modules
                    else "media"
                    if "media" in modules
                    else "retail"
                    if "retail" in modules
                    else "core"
                )
            else:
                module = args.module or ("all" if args.command == "build-set" else "core")
                integrated = module in {"all", "lite"}
                if args.command == "build-set" and not integrated:
                    parser.error("build-set requires --module all or lite")
                if integrated and (args.with_retail or args.with_media):
                    parser.error(
                        "all/lite already include every module; omit --with-retail/--with-media"
                    )
                if args.with_retail and module not in {"media", "health"}:
                    parser.error("--with-retail requires --module media or health")
                if args.with_media and module != "health":
                    parser.error("--with-media requires --module health")
                retail_requested = integrated or module == "retail" or args.with_retail
                media_requested = integrated or module == "media" or args.with_media
                if not (integrated or module == "health") and (
                    args.health_config
                    or any(getattr(args, k) is not None for k in HEALTH_OVERRIDES)
                ):
                    parser.error("Health generation arguments require --module health")
                if not retail_requested and (
                    args.retail_config
                    or any(getattr(args, k) is not None for k in RETAIL_OVERRIDES)
                ):
                    parser.error(
                        "Retail generation arguments require --module retail or --with-retail"
                    )
                if not media_requested and (
                    args.media_config or any(getattr(args, k) is not None for k in MEDIA_OVERRIDES)
                ):
                    parser.error(
                        "Media generation arguments require --module media or --with-media"
                    )
                snapshot = generate_core(
                    load_config(
                        args.profile or "tiny",
                        path=args.config,
                        **{k: getattr(args, k) for k in CORE_OVERRIDES},
                    )
                )
                if retail_requested:
                    retail_config = load_retail_config(
                        args.profile or "tiny",
                        path=args.retail_config,
                        **{k: getattr(args, k) for k in RETAIL_OVERRIDES},
                    )
                    snapshot = generate_retail(snapshot, retail_config)
                if media_requested:
                    media_config = load_media_config(
                        args.profile or "tiny",
                        path=args.media_config,
                        **{k: getattr(args, k) for k in MEDIA_OVERRIDES},
                    )
                    snapshot = generate_media(snapshot, media_config)
                if integrated or module == "health":
                    health_config = load_health_config(
                        args.profile or "tiny",
                        path=args.health_config,
                        **{k: getattr(args, k) for k in HEALTH_OVERRIDES},
                    )
                    snapshot = generate_health(snapshot, health_config)
                if integrated:
                    snapshot = generate_integration(snapshot)
            if args.command == "build-set":
                if args.module is not None and args.module not in {"all", "lite"}:
                    parser.error("build-set requires --module all or lite")
                report = build_set(snapshot, args.output)
            elif args.command == "snapshot":
                write_snapshot(snapshot, args.output)
                report = {"dataset_id": snapshot.dataset_id, "snapshot": str(args.output)}
            else:
                output = args.output or Path("databases") / DISTRIBUTIONS[module].filename
                if args.without_blobs and module != "media":
                    parser.error("--without-blobs requires a Media distribution; use --module lite")
                report = build_distribution(
                    snapshot, output, module, overwrite=args.force, without_blobs=args.without_blobs
                )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, sqlite3.Error, RuntimeError, KeyError, TypeError) as exc:
        print(f"ahatadb: {exc}", file=sys.stderr)
        return 2
