import json
import sqlite3
from contextlib import closing
from dataclasses import replace

import pytest

from ahatadb.backends.sqlite import connect, validate_database
from ahatadb.build import core
from ahatadb.cli import main
from ahatadb.model.snapshot import read_snapshot
from ahatadb.resources import sha256


def test_same_source_builds_have_equal_records(snapshot, tmp_path):
    reports = [core.build_core(snapshot, tmp_path / f"{i}.sqlite") for i in range(2)]
    assert reports[0]["dataset_id"] == reports[1]["dataset_id"] == snapshot.dataset_id
    assert reports[0]["row_counts"] == reports[1]["row_counts"]


def test_failure_does_not_replace_existing_database(snapshot, database, monkeypatch):
    original = database.read_bytes()

    def fail(_connection):
        raise ValueError("deliberate final-validation failure")

    monkeypatch.setattr(core, "validate_connection", fail)
    with pytest.raises(ValueError, match="deliberate"):
        core.build_core(snapshot, database, overwrite=True)
    assert database.read_bytes() == original
    assert not list(database.parent.glob(".ahatadb-*"))
    assert validate_database(database)["valid"]


def test_no_clobber_and_invalid_source(snapshot, database):
    original = sha256(database.read_bytes())
    with pytest.raises(FileExistsError):
        core.build_core(snapshot, database)
    identities = tuple((k, "0" * 64 if k == "schema_sha256" else v) for k, v in snapshot.identities)
    with pytest.raises(ValueError, match="different schema"):
        core.build_core(replace(snapshot, identities=identities), database, overwrite=True)
    assert sha256(database.read_bytes()) == original


def test_unsafe_extension_and_active_sidecars_rejected(snapshot, tmp_path):
    with pytest.raises(ValueError, match="extension"):
        core.build_core(snapshot, tmp_path / "README.md")
    destination = tmp_path / "active.sqlite"
    (tmp_path / "active.sqlite-wal").write_text("active")
    with pytest.raises(ValueError, match="sidecars"):
        core.build_core(snapshot, destination, overwrite=True)


def test_cli_snapshot_build_validate_and_errors(tmp_path, capsys):
    source, output = tmp_path / "source", tmp_path / "Core.sqlite"
    assert main(["snapshot", "--output", str(source), "--seed", "1234"]) == 0
    dataset_id = json.loads(capsys.readouterr().out)["dataset_id"]
    assert read_snapshot(source).dataset_id == dataset_id
    assert main(["build", "--from-snapshot", str(source), "--output", str(output)]) == 0
    assert json.loads(capsys.readouterr().out)["dataset_id"] == dataset_id
    assert main(["validate", str(output)]) == 0
    assert json.loads(capsys.readouterr().out)["valid"]
    assert main(["build", "--output", str(output)]) == 2
    assert "exists" in capsys.readouterr().err
    assert main(["validate", str(tmp_path / "missing.sqlite")]) == 2
    assert not (tmp_path / "missing.sqlite").exists()
    assert main(["build", "--people", "0", "--employees", "1", "--output", str(output)]) == 2
    assert "employees cannot exceed" in capsys.readouterr().err
    with pytest.raises(SystemExit) as error:
        main(["build", "--from-snapshot", str(source), "--seed", "3"])
    assert error.value.code == 2


def test_metadata_provenance_and_readonly_validation(database, snapshot):
    before = database.read_bytes()
    report = validate_database(database)
    assert report["dataset_id"] == snapshot.dataset_id
    assert database.read_bytes() == before
    with closing(connect(database, read_only=True)) as connection:
        metadata = connection.execute("SELECT * FROM meta_build").fetchone()
        assert "synthetic" in metadata["synthetic_notice"]
        assert json.loads(metadata["source_runtime_json"])["faker"] == "40.69.0"
        assert json.loads(metadata["config_json"])["as_of_date"] == "2026-01-01"
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("DELETE FROM core_employee")
