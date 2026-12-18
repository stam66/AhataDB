"""Release packaging must refuse mixed data, stale packages and altered archives."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from ahatadb.distributions import DISTRIBUTIONS

spec = importlib.util.spec_from_file_location(
    "prepare_release", Path(__file__).resolve().parents[1] / "scripts/prepare_release.py"
)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def test_release_zip_inventory_and_hashes(tmp_path):
    path = tmp_path / "release.zip"
    release.write_zip(path, {"LICENSE": b"license", "source/manifest.json": b"{}"})
    release.verify_zip(path)
    with pytest.raises(FileExistsError):
        release.write_zip(path, {})
    # Valid ZIP CRC is insufficient when the declared SHA-256 is wrong.
    altered = tmp_path / "altered.zip"
    with ZipFile(path) as original, ZipFile(altered, "w") as archive:
        for name in original.namelist():
            archive.writestr(name, b"changed" if name == "LICENSE" else original.read(name))
    with pytest.raises(ValueError, match="content hash mismatch"):
        release.verify_zip(altered)


@pytest.mark.parametrize(
    "name", ["/outside", "../outside", "source/../../outside", "source\\outside"]
)
def test_release_archive_paths_rejected(tmp_path, name):
    with pytest.raises(ValueError, match="unsafe release archive path"):
        release.write_zip(tmp_path / "release.zip", {name: b"data"})
    assert not (tmp_path / "release.zip").exists()


def test_release_symlinks_and_external_inputs_rejected(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    external = tmp_path / "private"
    external.write_text("never package")
    symlink = root / "link"
    symlink.symlink_to(external)
    for path in (external, symlink):
        with pytest.raises(ValueError, match="regular file inside"):
            release.checked_files(root, [path])


def test_release_destination_preserved(tmp_path):
    (tmp_path / "keep").write_text("existing")
    with pytest.raises(FileExistsError, match="already exists"):
        release.prepare(SimpleNamespace(output=tmp_path))
    assert (tmp_path / "keep").read_text() == "existing"


@pytest.fixture
def reports(tmp_path):
    paths = []
    for engine in ("postgresql", "mysql", "mariadb"):
        report = {
            "valid": True,
            "engine": engine,
            "dataset_id": "a" * 64,
            "distributions": [
                {
                    "distribution": d.name,
                    "dataset_id": "a" * 64,
                    "valid": True,
                    "table_values_match_sqlite": True,
                }
                for d in DISTRIBUTIONS.values()
            ],
        }
        path = tmp_path / (engine + ".json")
        path.write_text(json.dumps(report))
        paths.append(path)
    return paths


def test_native_release_requires_complete_matching_engine_reports(reports):
    assert len(release.validate_native_reports(reports, "a" * 64)) == 3
    for paths, identity in (
        (reports[:2], "a" * 64),
        (reports, "b" * 64),
        (reports + [reports[0]], "a" * 64),
    ):
        with pytest.raises(ValueError, match="conformance reports must cover"):
            release.validate_native_reports(paths, identity)
    record = json.loads(reports[0].read_text())
    record["distributions"][0]["table_values_match_sqlite"] = False
    reports[0].write_text(json.dumps(record))
    with pytest.raises(ValueError, match="conformance reports must cover"):
        release.validate_native_reports(reports, "a" * 64)
