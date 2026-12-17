import json
import shutil
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from ahatadb.backends.sqlite import (
    connect,
    schema_inventory,
    tables_from_connection,
    validate_database,
)
from ahatadb.build import core as builder
from ahatadb.build import set as set_builder
from ahatadb.cli import main
from ahatadb.config import load_config
from ahatadb.distributions import DISTRIBUTIONS, MODULE_ORDER
from ahatadb.generators.core import generate_core
from ahatadb.generators.health import generate_health
from ahatadb.generators.integration import generate_integration
from ahatadb.generators.media import generate_media
from ahatadb.generators.retail import generate_retail
from ahatadb.health_config import load_health_config
from ahatadb.integration_validation import validate_integration_rows
from ahatadb.media_config import load_media_config
from ahatadb.model.snapshot import TableData, read_snapshot, table_specs, write_snapshot
from ahatadb.resources import canonical_json, sha256, source_identities
from ahatadb.retail_config import load_retail_config
from ahatadb.validation import ValidationError, validate_source


@pytest.fixture(scope="session")
def full_base(snapshot):
    return generate_health(
        generate_media(generate_retail(snapshot, load_retail_config()), load_media_config()),
        load_health_config(),
    )


@pytest.fixture(scope="session")
def integrated_source(full_base):
    return generate_integration(full_base)


@pytest.fixture(scope="session")
def six_files(integrated_source, tmp_path_factory):
    directory = tmp_path_factory.mktemp("phase5") / "six"
    set_builder.build_set(integrated_source, directory)
    return directory


@pytest.fixture
def editable_set(six_files, tmp_path):
    destination = tmp_path / "set"
    shutil.copytree(six_files, destination)
    return destination


def test_bridge_generation_preserves_all_sibling_rows(full_base, integrated_source):
    assert integrated_source.tables[: len(full_base.tables)] == full_base.tables
    assert generate_integration(full_base) == integrated_source
    assert set(json.loads(integrated_source.modules_json)) == set(MODULE_ORDER)
    rows = integrated_source.row_maps()
    assert len(rows["integration_product_asset"]) == 35
    assert len(rows["integration_patient_asset"]) == 12
    assert len(rows["integration_report_asset"]) == 24
    assert sum(r["is_primary"] for r in rows["integration_product_asset"]) == 30
    assets = {r["asset_id"]: r for r in rows["media_asset"]}
    for name in ("integration_product_asset", "integration_patient_asset"):
        assert all(assets[r["asset_id"]]["asset_kind"] == "illustration" for r in rows[name])
        assert all(assets[r["asset_id"]]["contains_identifiable_people"] == 0 for r in rows[name])
    assert all(r["link_role"] == "educational_attachment" for r in rows["integration_report_asset"])
    assert all(
        r["caption_text"] == "General synthetic educational document."
        for r in rows["integration_report_asset"]
    )
    assert all(r["linked_on"] == "2026-01-01" for r in rows["integration_report_asset"])
    with pytest.raises(ValueError, match="already contains"):
        generate_integration(integrated_source)


@pytest.mark.parametrize("assets", [0, 1])
def test_empty_or_limited_media_is_a_valid_relational_source(snapshot, assets, tmp_path):
    config = replace(load_media_config(), assets=assets)
    source = generate_integration(
        generate_health(
            generate_media(generate_retail(snapshot, load_retail_config()), config),
            load_health_config(),
        )
    )
    rows = source.row_maps()
    assert len(rows["integration_report_asset"]) == 0
    assert len(rows["integration_patient_asset"]) == (12 if assets else 0)
    report = builder.build_lite(source, tmp_path / "lite.sqlite")
    assert report["valid"] and report["row_counts"]["media_blob"] == 0


def test_optional_bridge_dependencies(snapshot):
    for sibling, config in (
        (generate_retail, load_retail_config()),
        (generate_health, load_health_config()),
    ):
        # Retail precedes Media; Health follows Media in canonical table order.
        source = (
            generate_media(sibling(snapshot, config), load_media_config())
            if sibling is generate_retail
            else sibling(generate_media(snapshot, load_media_config()), config)
        )
        result = generate_integration(source)
        assert len(json.loads(result.modules_json)) == 3
        validate_source(result)
    with pytest.raises(ValueError, match="requires Media"):
        generate_integration(snapshot)
    with pytest.raises(ValueError, match="missing module dependency"):
        table_specs('{"integration_health_media": {}}')


@pytest.mark.parametrize(
    "table,updates,match",
    [
        ("integration_product_asset", {"product_id": 99999999}, "missing endpoint"),
        ("integration_patient_asset", {"patient_id": 99999999}, "missing endpoint"),
        ("integration_report_asset", {"report_id": 99999999}, "missing endpoint"),
        ("integration_patient_asset", {"asset_id": 3}, "safe original synthetic illustration"),
        ("integration_report_asset", {"asset_id": 1}, "safe original synthetic document"),
        ("integration_product_asset", {"is_primary": 2}, "invalid primary"),
        ("integration_patient_asset", {"caption_text": "Patient photograph"}, "misleading caption"),
        ("integration_report_asset", {"link_role": "clinical_report_pdf"}, "unsupported role"),
        ("integration_product_asset", {"linked_on": "2027-01-01"}, "asset timeline"),
        ("integration_product_asset", {"linked_on": "2020-01-01"}, "asset timeline"),
        ("integration_report_asset", {"linked_on": "2025-02-30"}, "calendar date"),
        ("integration_patient_asset", {"patient_id": True}, "invalid type"),
    ],
)
def test_invalid_bridges_rejected(integrated_source, table, updates, match):
    rows = integrated_source.row_maps()
    rows[table][0].update(updates)
    with pytest.raises(ValidationError, match=match):
        validate_integration_rows(rows, date(2026, 1, 1))


def test_identifying_or_external_assets_and_duplicate_primary_rejected(integrated_source):
    for key, value in (("contains_identifiable_people", 1), ("is_synthetic", 0)):
        rows = integrated_source.row_maps()
        rows["media_asset"][0][key] = value
        with pytest.raises(ValidationError, match="safe original synthetic"):
            validate_integration_rows(rows, date(2026, 1, 1))
    rows = integrated_source.row_maps()
    rows["media_provenance"][0]["source_kind"] = "external"
    with pytest.raises(ValidationError, match="safe original synthetic"):
        validate_integration_rows(rows, date(2026, 1, 1))
    rows = integrated_source.row_maps()
    rows["integration_product_asset"][1]["is_primary"] = 1
    with pytest.raises(ValidationError, match="duplicate primary"):
        validate_integration_rows(rows, date(2026, 1, 1))


def test_bridge_source_coverage_and_policy_metadata(integrated_source):
    tables = tuple(
        TableData(t.spec, ()) if t.spec.name == "integration_patient_asset" else t
        for t in integrated_source.tables
    )
    with pytest.raises(ValidationError, match="source bridge coverage"):
        validate_source(replace(integrated_source, tables=tables))
    modules = json.loads(integrated_source.modules_json)
    modules["integration_health_media"]["policy_version"] = True
    with pytest.raises(ValidationError, match="integration module metadata"):
        validate_source(replace(integrated_source, modules_json=canonical_json(modules)))
    modules["integration_health_media"] = []
    with pytest.raises(ValidationError, match="integration module metadata"):
        validate_source(replace(integrated_source, modules_json=canonical_json(modules)))


def test_extending_earlier_source_records_the_integration_generator(full_base):
    identities = dict(full_base.identities)
    identities["generator_sha256"] = "0" * 64
    previous = replace(full_base, identities=tuple(sorted(identities.items())))
    result = generate_integration(previous)
    assert result.identities == previous.identities
    assert result.tables[: len(previous.tables)] == previous.tables
    info = json.loads(result.modules_json)["integration_health_media"]
    assert info["generator_sha256"] == dict(source_identities())["generator_sha256"]


def test_all_six_files_share_source_and_project_exact_rows(integrated_source, six_files):
    report = set_builder.validate_build_set(six_files)
    assert report["valid"] and len(report["distributions"]) == 6
    assert report["dataset_id"] == integrated_source.dataset_id
    for distribution in DISTRIBUTIONS.values():
        path = six_files / distribution.filename
        with closing(connect(path, read_only=True)) as connection:
            tables = tables_from_connection(connection, modules=distribution.modules)
            expected = tuple(
                t
                for t in integrated_source.tables
                if t.spec in table_specs(canonical_json({m: {} for m in distribution.modules}))
            )
            if distribution.without_blobs:
                expected = tuple(
                    TableData(t.spec, ()) if t.spec.name == "media_blob" else t for t in expected
                )
            assert tables == expected
            assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert not connection.execute("PRAGMA foreign_key_check").fetchall()
            names = {
                r[0]
                for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if distribution.name not in {"Ahata", "AhataLite"}:
                assert not any(n.startswith("integration_") for n in names)


def test_lite_differs_only_in_blobs_and_availability_views(six_files):
    with (
        closing(connect(six_files / "Ahata.sqlite", read_only=True)) as full,
        closing(connect(six_files / "AhataLite.sqlite", read_only=True)) as lite,
    ):
        assert schema_inventory(full) == schema_inventory(lite)
        for spec in table_specs(canonical_json({m: {} for m in MODULE_ORDER})):
            cols = ", ".join(spec.columns)
            keys = ", ".join(spec.primary_key)
            query = f"SELECT {cols} FROM {spec.name} ORDER BY {keys}"
            a, b = list(map(tuple, full.execute(query))), list(map(tuple, lite.execute(query)))
            assert (not b and a) if spec.name == "media_blob" else a == b
        for view in (
            "vw_integration_product_asset",
            "vw_integration_patient_asset",
            "vw_integration_report_asset",
        ):
            assert {r[0] for r in full.execute(f"SELECT is_embedded FROM {view}")} == {1}
            assert {r[0] for r in lite.execute(f"SELECT is_embedded FROM {view}")} == {0}
        assert full.execute("SELECT count(*) FROM media_blob").fetchone()[0] == 12
        assert lite.execute("SELECT count(*) FROM media_blob").fetchone()[0] == 0


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE integration_product_asset SET product_id=999 WHERE product_id=1",
        "UPDATE integration_product_asset SET is_primary=1 WHERE product_id=1",
        "UPDATE integration_patient_asset SET link_role='portrait' WHERE patient_id=1",
        "UPDATE integration_patient_asset SET asset_id=3 WHERE patient_id=1",
        "INSERT INTO integration_patient_asset VALUES "
        "(1,3,'non_identifying_placeholder',0,'Example','2026-01-01')",
        "INSERT INTO integration_report_asset VALUES "
        "(999,5,'educational_attachment','Example','2026-01-01')",
        "UPDATE media_asset SET asset_kind='audio' WHERE asset_id=1",
        "UPDATE media_asset SET asset_kind='illustration' WHERE asset_id=5",
    ],
)
def test_sql_bridge_constraints_and_safety_triggers(editable_set, sql):
    with closing(connect(editable_set / "Ahata.sqlite")) as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(sql)


def test_bridge_semantics_checked_after_edits_without_digests(editable_set):
    path = editable_set / "Ahata.sqlite"
    with closing(connect(path)) as connection:
        connection.execute(
            "UPDATE integration_report_asset SET caption_text='Clinical report' WHERE report_id=1"
        )
    with pytest.raises(ValidationError, match="misleading caption"):
        validate_database(path, check_digests=False)


@pytest.mark.parametrize("check_digests", [True, False])
def test_lite_rejects_even_valid_small_blob_payload(editable_set, check_digests):
    with closing(connect(editable_set / "Ahata.sqlite", read_only=True)) as full:
        blob = tuple(full.execute("SELECT * FROM media_blob LIMIT 1").fetchone())
    path = editable_set / "AhataLite.sqlite"
    with closing(connect(path)) as connection:
        connection.execute("INSERT INTO media_blob VALUES (?,?)", blob)
    with pytest.raises(ValidationError, match="zero BLOB"):
        validate_database(path, check_digests=check_digests)


def test_full_rejects_missing_source_payload_even_with_updated_local_digest(editable_set):
    path = editable_set / "Ahata.sqlite"
    with closing(connect(path)) as connection:
        connection.execute("DELETE FROM media_blob")
        spec = next(
            t.spec
            for t in tables_from_connection(connection, modules=MODULE_ORDER)
            if t.spec.name == "media_blob"
        )
        connection.execute(
            "UPDATE meta_table_digest SET row_count=0,logical_sha256=? "
            "WHERE table_name='media_blob'",
            (TableData(spec, ()).digest(),),
        )
    with pytest.raises(ValidationError, match="integrated BLOB payloads differ"):
        validate_database(path)


@pytest.mark.parametrize(
    "mutation", ["missing", "tamper", "traversal", "duplicate", "source", "provenance", "licence"]
)
def test_invalid_or_incomplete_build_set_rejected(editable_set, mutation):
    path = editable_set / "build-set.json"
    document = json.loads(path.read_text())
    if mutation == "missing":
        (editable_set / "AhataRetail.sqlite").unlink()
    elif mutation == "tamper":
        with (editable_set / "AhataCore.sqlite").open("ab") as stream:
            stream.write(b"bad")
    elif mutation == "traversal":
        document["files"][0]["filename"] = "../Ahata.sqlite"
    elif mutation == "duplicate":
        document["files"][0] = document["files"][1]
    elif mutation == "source":
        document["dataset_id"] = "0" * 64
    elif mutation == "provenance":
        (editable_set / "provenance.json").write_text("{}")
    else:
        (editable_set / "LICENSE").write_text("different licence")
    path.write_text(canonical_json(document))
    with pytest.raises(ValidationError):
        set_builder.validate_build_set(editable_set)


def test_mixed_valid_sources_rejected_even_when_file_hash_updated(editable_set, snapshot):
    path = editable_set / "AhataCore.sqlite"
    builder.build_core(snapshot, path, overwrite=True)
    manifest = editable_set / "build-set.json"
    document = json.loads(manifest.read_text())
    entry = next(e for e in document["files"] if e["filename"] == "AhataCore.sqlite")
    entry.update(byte_length=path.stat().st_size, file_sha256=sha256(path.read_bytes()))
    manifest.write_text(canonical_json(document))
    with pytest.raises(ValidationError, match="mixed source"):
        set_builder.validate_build_set(editable_set)


def test_set_failure_preserves_prior_set_and_removes_partial_output(
    integrated_source, six_files, tmp_path, monkeypatch
):
    with pytest.raises(FileExistsError):
        set_builder.build_set(integrated_source, six_files)

    def fail(*a, **k):
        raise RuntimeError("simulated staging failure")

    monkeypatch.setattr(set_builder, "validate_build_set", fail)
    destination = tmp_path / "failed"
    with pytest.raises(RuntimeError, match="staging failure"):
        set_builder.build_set(integrated_source, destination)
    assert not destination.exists()
    assert not list(tmp_path.glob(".ahatadb-set-*"))


def test_integrated_cli_snapshot_default_projection_and_set(integrated_source, tmp_path, capsys):
    source = tmp_path / "source"
    write_snapshot(integrated_source, source)
    assert read_snapshot(source) == integrated_source
    assert (
        main(["build", "--from-snapshot", str(source), "--output", str(tmp_path / "all.sqlite")])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["distribution"] == "Ahata"
    assert (
        main(["build-set", "--from-snapshot", str(source), "--output", str(tmp_path / "set")]) == 0
    )
    capsys.readouterr()
    assert main(["validate-set", str(tmp_path / "set")]) == 0
    assert json.loads(capsys.readouterr().out)["valid"]
    for args in (
        ["build", "--module", "all", "--with-media"],
        ["build", "--module", "lite", "--without-blobs"],
        ["build-set", "--module", "retail", "--output", str(tmp_path / "wrong")],
    ):
        with pytest.raises(SystemExit):
            main(args)


def test_integrated_build_requires_bridge_source(full_base, tmp_path):
    with pytest.raises(ValueError, match="requires source modules"):
        builder.build_integrated(full_base, tmp_path / "missing.sqlite")


def test_all_integration_examples_and_indexed_queries(six_files):
    examples = Path(__file__).resolve().parents[1] / "docs/integration-examples.sql"
    for filename in ("Ahata.sqlite", "AhataLite.sqlite"):
        with closing(connect(six_files / filename, read_only=True)) as connection:
            connection.executescript(examples.read_text())
            for name, _sql in connection.execute(
                "SELECT name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
            ):
                assert len(name) <= 63
            plan = connection.execute(
                "EXPLAIN QUERY PLAN SELECT * FROM integration_product_asset WHERE asset_id=1"
            ).fetchall()
            assert any("ix_integration_product_asset_asset" in r[3] for r in plan)


def test_changed_seed_keeps_bridge_rules():
    source = generate_integration(
        generate_health(
            generate_media(
                generate_retail(generate_core(load_config(seed=42)), load_retail_config()),
                load_media_config(),
            ),
            load_health_config(),
        )
    )
    validate_source(source)
