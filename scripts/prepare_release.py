"""Assemble checked local release packages; never publish or replace an existing set."""

import argparse
import json
import shutil
import tarfile
import tempfile
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from ahatadb import __version__
from ahatadb.backends.render import ENGINES
from ahatadb.build.set import validate_build_set
from ahatadb.distributions import DISTRIBUTIONS
from ahatadb.model.snapshot import read_snapshot
from ahatadb.resources import canonical_json, sha256, source_identities


def checked_files(root, paths):
    result = {}
    for path in paths:
        path = Path(path)
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError("release input must be a regular file inside its declared root")
        result[path.relative_to(root).as_posix()] = path.read_bytes()
    return result


def write_zip(path, contents):
    if "SHA256SUMS" in contents:
        raise ValueError("archive checksum inventory is generated internally")
    for name in contents:
        if Path(name).is_absolute() or ".." in Path(name).parts or "\\" in name:
            raise ValueError("unsafe release archive path")
    checksums = "".join(f"{sha256(data)}  {name}\n" for name, data in sorted(contents.items()))
    with ZipFile(path, "x", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(dict(contents, SHA256SUMS=checksums.encode()).items()):
            # Fixed ZIP headers; artifact reproducibility remains tied to input bytes.
            info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    verify_zip(path)


def verify_zip(path):
    with ZipFile(path) as archive:
        if archive.testzip() is not None or len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError("invalid release ZIP members/CRC")
        expected = {}
        for line in archive.read("SHA256SUMS").decode().splitlines():
            digest, name = line.split("  ", 1)
            if name in expected:
                raise ValueError("duplicate checksum entry")
            expected[name] = digest
        if set(archive.namelist()) != set(expected) | {"SHA256SUMS"}:
            raise ValueError("release ZIP inventory mismatch")
        if any(sha256(archive.read(name)) != digest for name, digest in expected.items()):
            raise ValueError("release ZIP content hash mismatch")


def validate_native_reports(paths, dataset_id):
    reports = {}
    expected = {d.name for d in DISTRIBUTIONS.values()}
    for path in paths:
        report = json.loads(path.read_text("utf-8"))
        engine = report.get("engine")
        projections = report.get("distributions", [])
        if (
            engine not in ENGINES
            or engine in reports
            or report.get("valid") is not True
            or report.get("dataset_id") != dataset_id
            or len(projections) != 6
            or {p.get("distribution") for p in projections} != expected
            or any(
                p.get("valid") is not True
                or p.get("dataset_id") != dataset_id
                or p.get("table_values_match_sqlite") is not True
                for p in projections
            )
        ):
            raise ValueError(
                "native conformance reports must cover this source and all six projections"
            )
        reports[engine] = report
    if set(reports) != set(ENGINES):
        raise ValueError("native conformance reports must cover all three engines")
    return reports


def validate_packages(root, wheel, sdist):
    with ZipFile(wheel) as archive:
        metadata_path = f"ahatadb-{__version__}.dist-info/METADATA"
        metadata = BytesParser().parsebytes(archive.read(metadata_path))
        if metadata["Name"] != "ahatadb" or metadata["Version"] != __version__:
            raise ValueError("wheel version/name mismatch")
        mappings = [
            ("src/ahatadb", "ahatadb", "*.py"),
            ("schema", "ahatadb/schema", "*.sql"),
            ("reference", "ahatadb/reference", "*.json"),
            ("config", "ahatadb/profiles", "*.toml"),
            ("requirements", "ahatadb/requirements", "*.txt"),
        ]
        for source, target, pattern in mappings:
            for path in (root / source).rglob(pattern):
                if source == "requirements" and path.name == "dev.txt":
                    continue
                name = target + "/" + path.relative_to(root / source).as_posix()
                if archive.read(name) != path.read_bytes():
                    raise ValueError(f"wheel contains stale resources: {name}")
    with tarfile.open(sdist) as archive:
        prefix = f"ahatadb-{__version__}/"
        for name in ("pyproject.toml", "README.md", "LICENSE", "THIRD_PARTY_NOTICES.md"):
            if archive.extractfile(prefix + name).read() != (root / name).read_bytes():
                raise ValueError(f"source package contains stale file: {name}")
        if any(
            "/work/" in name or "/.env" in name and not name.endswith("/.env.example")
            for name in archive.getnames()
        ):
            raise ValueError("private files present in source package")


def prepare(args):
    root = Path(__file__).resolve().parents[1]
    destination = args.output.resolve()
    if destination.exists():
        raise FileExistsError("release destination already exists; choose a new directory")
    source = read_snapshot(args.snapshot)
    if dict(source.identities) != dict(source_identities()):
        raise ValueError("release source must be generated by the current code/runtime/lock")
    checked = validate_build_set(args.sqlite_set)
    if checked["dataset_id"] != source.dataset_id:
        raise ValueError("release source and SQLite set differ")
    reports = validate_native_reports(args.native_report, source.dataset_id)
    validate_packages(root, args.wheel, args.sdist)
    verification = json.loads(args.verification.read_text("utf-8"))
    if verification.get("dataset_id") != source.dataset_id or verification.get("valid") is not True:
        raise ValueError("verification record must cover this release source")
    common_paths = [
        root / name
        for name in ("LICENSE", "README.md", "AGENTS.md", "CHANGELOG.md", "THIRD_PARTY_NOTICES.md")
    ]
    common_paths += sorted((root / "docs").glob("*.md"))
    common_paths += sorted((root / "docs").glob("*.sql"))
    common_paths += sorted((root / "notices").glob("*"))
    common_paths += sorted((root / "schema").rglob("*.sql"))
    common_paths += sorted((root / "config").glob("*.toml"))
    common_paths += sorted((root / "reference").glob("*.json"))
    common_paths += sorted((root / "requirements").glob("*.txt"))
    common = checked_files(root, common_paths)
    common["assets/provenance.json"] = (args.snapshot / "provenance.json").read_bytes()
    evidence = {
        f"reports/{e}-conformance.json": (canonical_json(r) + "\n").encode()
        for e, r in reports.items()
    }
    evidence["reports/verification.json"] = (canonical_json(verification) + "\n").encode()
    common.update(evidence)
    snapshot_root = args.snapshot.resolve()
    source_paths = [snapshot_root / (t.spec.name + ".jsonl") for t in source.tables]
    source_paths += [
        snapshot_root / name for name in ("manifest.json", "provenance.json", "LICENSE")
    ]
    source_paths += [
        snapshot_root / "blobs" / sha256(value)
        for table in source.tables
        for row in table.values()
        for value in row
        if type(value) is bytes
    ]
    source_files = checked_files(snapshot_root, source_paths)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".ahatadb-release-", dir=destination.parent))
    try:
        prefix = f"AhataDB-{__version__}"
        sqlite_root = args.sqlite_set.resolve()
        sqlite_names = [d.filename for d in DISTRIBUTIONS.values()]
        sqlite_names += ["build-set.json", "LICENSE", "provenance.json"]
        sqlite_files = checked_files(sqlite_root, [sqlite_root / name for name in sqlite_names])
        write_zip(
            temporary / f"{prefix}-sqlite.zip",
            dict(common, **{"databases/" + k: v for k, v in sqlite_files.items()}),
        )
        write_zip(
            temporary / f"{prefix}-source-data.zip",
            dict(common, **{"source/" + k: v for k, v in source_files.items()}),
        )
        native = dict(common, **{"source/" + k: v for k, v in source_files.items()})
        native.update(checked_files(root, sorted((root / "schema").rglob("*.sql"))))
        native.update(
            checked_files(root, [root / "config/servers.compose.yml", root / ".env.example"])
        )
        native.update(checked_files(root, sorted((root / "requirements").glob("*.txt"))))
        native["packages/" + args.wheel.name] = args.wheel.read_bytes()
        write_zip(temporary / f"{prefix}-native.zip", native)
        for path in (args.wheel, args.sdist):
            shutil.copyfile(path, temporary / path.name)
        manifest = {
            "release_manifest_version": 1,
            "version": __version__,
            "dataset_id": source.dataset_id,
            "status": "prepared-locally-publication-pending",
            "source_manifest": source.manifest(),
            "sqlite_set": json.loads((args.sqlite_set / "build-set.json").read_text("utf-8")),
            "verification": verification,
            "artifacts": [
                {
                    "filename": p.name,
                    "byte_length": p.stat().st_size,
                    "sha256": sha256(p.read_bytes()),
                }
                for p in sorted(temporary.iterdir())
            ],
        }
        (temporary / "release-manifest.json").write_text(
            canonical_json(manifest) + "\n", encoding="utf-8"
        )
        (temporary / "RELEASE.md").write_bytes((root / "docs/release.md").read_bytes())
        (temporary / "verification.json").write_text(
            canonical_json(verification) + "\n", encoding="utf-8"
        )
        (temporary / "SHA256SUMS").write_text(
            "".join(f"{sha256(p.read_bytes())}  {p.name}\n" for p in sorted(temporary.iterdir())),
            encoding="utf-8",
        )
        temporary.rename(destination)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "sqlite-set", "wheel", "sdist", "verification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--native-report", type=Path, action="append", required=True)
    result = prepare(parser.parse_args())
    print(
        json.dumps(
            {
                "version": result["version"],
                "dataset_id": result["dataset_id"],
                "artifacts": result["artifacts"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
