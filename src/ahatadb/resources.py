"""Explicit package resources work in editable installs and standalone wheels."""

import hashlib
import json
import platform
import sqlite3
from importlib.metadata import version
from importlib.resources import files


def resource_text(package: str, name: str) -> str:
    return files(f"ahatadb.{package}").joinpath(name).read_text(encoding="utf-8")


def resource_bytes(package: str, name: str) -> bytes:
    return files(f"ahatadb.{package}").joinpath(name).read_bytes()


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def canonical_json(value) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def runtime_identity() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "faker": version("Faker"),
    }


def source_identities() -> tuple[tuple[str, str], ...]:
    # Resource packages live outside src in editable installs. Exclude those package
    # marker modules from the code hash in both layouts, and hash their data explicitly.
    root = files("ahatadb")
    code = []
    for subdir in ("", "model", "generators", "build", "backends", "assets"):
        directory = root if not subdir else root.joinpath(subdir)
        for item in sorted(directory.iterdir(), key=lambda item: item.name):
            if item.name.endswith(".py"):
                code.append((f"{subdir}/{item.name}", sha256(item.read_bytes())))
    return tuple(
        sorted(
            {
                "generator_sha256": sha256(canonical_json(code).encode()),
                "fixture_sha256": sha256(resource_text("reference", "core.json").encode()),
                "schema_sha256": sha256(resource_text("schema", "core.sql").encode()),
                "lock_sha256": sha256(resource_text("requirements", "runtime.txt").encode()),
                "runtime_json": canonical_json(runtime_identity()),
            }.items()
        )
    )
