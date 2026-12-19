import io
import json
import random
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from PIL import Image

from ahatadb.assets.formats import avi, pdf, probe, raster, svg, wav
from ahatadb.assets.provenance import export_media, manifest
from ahatadb.backends.sqlite import connect, tables_from_connection, validate_database
from ahatadb.build import core as builder
from ahatadb.cli import main
from ahatadb.config import ConfigurationError, load_config
from ahatadb.generators.core import generate_core
from ahatadb.generators.media import generate_media
from ahatadb.generators.retail import generate_retail
from ahatadb.media_config import MediaConfig, load_media_config
from ahatadb.model.snapshot import TableData, read_snapshot, write_snapshot
from ahatadb.names import name_presentation
from ahatadb.resources import resource_bytes, resource_text, sha256
from ahatadb.retail_config import load_retail_config
from ahatadb.validation import ValidationError, validate_source


@pytest.fixture(scope="session")
def media_source(snapshot):
    return generate_media(snapshot, load_media_config())


@pytest.fixture
def media_db(media_source, tmp_path):
    destination = tmp_path / "AhataMedia.sqlite"
    builder.build_media(media_source, destination)
    return destination


def test_original_asset_coverage_and_provenance(media_source, snapshot):
    assert media_source.tables[:13] == snapshot.tables
    assert media_source.manifest()["snapshot_version"] == 3
    rows = media_source.row_maps()
    assert {r["mime_type"] for r in rows["media_content"]} == {
        "image/png",
        "image/jpeg",
        "image/svg+xml",
        "audio/wav",
        "video/x-msvideo",
        "application/pdf",
    }
    assert len(rows["media_blob"]) == len(rows["media_content"]) == 44
    assert all(
        r["is_synthetic"] == 1 and r["contains_identifiable_people"] == 0
        for r in rows["media_asset"]
    )
    assert all(r["license_id"] == "MIT" for r in rows["media_provenance"])
    assert Counter(r["source_kind"] for r in rows["media_provenance"]) == {
        "original": 12,
        "ai_generated": 12,
    }
    assert {
        r["creator_name"] for r in rows["media_provenance"] if r["source_kind"] == "ai_generated"
    } == {"Grok image generation"}
    assert all(r["rights_holder"] == "Stamatis Kapetanakis" for r in rows["media_provenance"])
    assert all(sha256(r["content"]) == r["content_sha256"] for r in rows["media_blob"])
    document = manifest(media_source)
    assert len(document["assets"]) == 24
    assert document["source_dataset_id"] == media_source.dataset_id
    assert all(not p.get("source_url") for p in rows["media_provenance"])


def test_media_determinism_and_no_core_mutation(media_source, snapshot):
    random.seed(987654)
    assert generate_media(snapshot, load_media_config()) == media_source


def test_three_projections_share_source_and_core(snapshot, tmp_path):
    retail = generate_retail(snapshot, load_retail_config())
    source = generate_media(retail, load_media_config())
    assert source.tables[: len(retail.tables)] == retail.tables
    for name, build in (
        ("Core", builder.build_core),
        ("Retail", builder.build_retail),
        ("Media", builder.build_media),
    ):
        path = tmp_path / f"{name}.sqlite"
        result = build(source, path)
        assert result["dataset_id"] == source.dataset_id
        with closing(connect(path, read_only=True)) as connection:
            assert tables_from_connection(connection) == snapshot.tables
            if name == "Media":
                assert not connection.execute(
                    "SELECT name FROM sqlite_master WHERE name LIKE 'retail_%'"
                ).fetchall()
            elif name == "Retail":
                assert not connection.execute(
                    "SELECT name FROM sqlite_master WHERE name LIKE 'media_%'"
                ).fetchall()


def test_metadata_only_build_has_same_metadata_and_identity(media_source, media_db, tmp_path):
    path = tmp_path / "metadata.sqlite"
    report = builder.build_media(media_source, path, without_blobs=True)
    assert report["dataset_id"] == media_source.dataset_id
    assert report["row_counts"]["media_blob"] == 0
    assert validate_database(path)["valid"]
    with (
        closing(connect(path, read_only=True)) as no_blob,
        closing(connect(media_db, read_only=True)) as full,
    ):
        for table in media_source.tables:
            if table.spec.name == "media_blob":
                continue
            query = f"SELECT * FROM {table.spec.name} ORDER BY {', '.join(table.spec.primary_key)}"
            assert list(map(tuple, no_blob.execute(query))) == list(map(tuple, full.execute(query)))
        assert (
            no_blob.execute(
                "SELECT sum(has_blob) FROM vw_media_representation_availability"
            ).fetchone()[0]
            == 0
        )
        assert (
            full.execute(
                "SELECT sum(has_blob) FROM vw_media_representation_availability"
            ).fetchone()[0]
            == 44
        )


def test_binary_snapshot_roundtrip_and_tampering(media_source, tmp_path):
    directory = tmp_path / "source"
    write_snapshot(media_source, directory)
    assert read_snapshot(directory) == media_source
    assert (directory / "LICENSE").read_text().startswith("MIT License\n")
    assert len(list((directory / "blobs").iterdir())) == 44
    references = [
        json.loads(line) for line in (directory / "media_blob.jsonl").read_text().splitlines()
    ]
    assert all(set(row[1]) == {"$blob", "byte_length"} for row in references)
    blob = directory / "blobs" / references[0][1]["$blob"]
    blob.write_bytes(blob.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="BLOB hash/length"):
        read_snapshot(directory)


def test_snapshot_rejects_missing_or_unsafe_blob_reference(media_source, tmp_path):
    directory = tmp_path / "source"
    write_snapshot(media_source, directory)
    data = directory / "media_blob.jsonl"
    rows = [json.loads(line) for line in data.read_text().splitlines()]
    rows[0][1]["$blob"] = "../../private"
    data.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
    with pytest.raises(ValueError, match="BLOB reference"):
        read_snapshot(directory)


def test_snapshot_provenance_cannot_drift(media_source, tmp_path):
    directory = tmp_path / "source"
    write_snapshot(media_source, directory)
    provenance = directory / "provenance.json"
    data = json.loads(provenance.read_text())
    data["assets"][0]["provenance"]["license_id"] = "unknown"
    provenance.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="provenance manifest"):
        read_snapshot(directory)


def test_export_bytes_and_manifest_match_source(media_source, tmp_path):
    path = tmp_path / "assets"
    report = export_media(media_source, path)
    assert report["assets"] == 24
    exported = json.loads((path / "provenance.json").read_text())
    assert exported == manifest(media_source)
    assert "Stamatis Kapetanakis" in (path / "LICENSE").read_text()
    for asset in exported["assets"]:
        for representation in asset["representations"]:
            data = (path / representation["relative_path"]).read_bytes()
            assert len(data) == representation["byte_length"]
            assert sha256(data) == representation["content_sha256"]
            probe(data, representation["mime_type"])
    with pytest.raises(FileExistsError):
        export_media(media_source, path)


@pytest.mark.parametrize(
    "values",
    [
        (-1, 1, 1),
        (True, 1, 1),
        (10001, 1, 1),
        (1, 0, 1),
        (1, 1, 0),
        (1, 1, 1, 2, 0),
        (1, 1, 1, 0, 2, 3, 0),
        (1, 1, 1, 2, 2, 3, 3),
        (1, 1, 1, 0, 0, 3, 3),
    ],
)
def test_invalid_media_config(values):
    with pytest.raises(ConfigurationError):
        MediaConfig(*values)


@settings(max_examples=8, deadline=None)
@given(count=st.integers(0, 12), seed=st.integers(0, 100000))
def test_boundary_media_counts(count, seed):
    source = generate_core(
        replace(
            load_config(),
            seed=seed,
            people=0,
            employees=0,
            organisations=1,
            locations=1,
            departments=1,
        )
    )
    result = generate_media(source, MediaConfig(count, 1 if count else 0, 1 if count else 0))
    validate_source(result)
    assert len(result.row_maps()["media_asset"]) == count


@pytest.mark.parametrize(
    "sql,parameters",
    [
        ("UPDATE media_asset SET is_synthetic = 0 WHERE asset_id = 1", ()),
        ("UPDATE media_asset SET contains_identifiable_people = 1 WHERE asset_id = 1", ()),
        ("UPDATE media_asset SET owner_organisation_id = 1 WHERE asset_id = 1", ()),
        ("UPDATE media_provenance SET source_kind = 'external' WHERE asset_id = 1", ()),
        ("UPDATE media_provenance SET license_id = 'unknown' WHERE asset_id = 1", ()),
        (
            "UPDATE media_representation SET parent_representation_id = 4 "
            "WHERE representation_id = 2",
            (),
        ),
        (
            "UPDATE media_representation SET parent_representation_id = 2 "
            "WHERE representation_id = 1",
            (),
        ),
        ("UPDATE media_representation SET width_px = 0 WHERE representation_id = 1", ()),
        ("UPDATE media_representation SET height_px = NULL WHERE representation_id = 1", ()),
        ("UPDATE media_collection_item SET position_index = 0 WHERE asset_id = 1", ()),
        ("UPDATE media_blob SET content = ?", (b"",)),
        ("UPDATE media_blob SET content = 'not binary'", ()),
        ("UPDATE media_asset SET asset_id = 999 WHERE asset_id = 1", ()),
        ("DELETE FROM media_content", ()),
    ],
)
def test_media_sql_constraints(media_db, sql, parameters):
    with closing(connect(media_db)) as connection, pytest.raises(sqlite3.IntegrityError):
        connection.execute(sql, parameters)


@pytest.mark.parametrize(
    "sql,parameters,error",
    [
        ("UPDATE media_blob SET content = ?", (b"tampered",), "hash/length"),
        ("UPDATE media_content SET byte_length = byte_length + 1", (), "hash/length"),
        (
            "UPDATE media_representation SET width_px = 255 WHERE representation_id = 1",
            (),
            "encoded dimensions",
        ),
        (
            "UPDATE media_content SET mime_type = 'application/pdf' WHERE mime_type = 'image/png'",
            (),
            "MIME/extension",
        ),
        ("DELETE FROM media_provenance WHERE asset_id = 1", (), "missing original provenance"),
        (
            "UPDATE media_provenance SET generated_on = '2025-02-30' WHERE asset_id = 1",
            (),
            "calendar date",
        ),
        ("UPDATE media_asset SET created_on = '2099-01-01' WHERE asset_id = 1", (), "future date"),
        ("DELETE FROM media_asset_tag WHERE asset_id = 1", (), "membership missing"),
        ("DELETE FROM media_collection_item WHERE asset_id = 1", (), "membership missing"),
        (
            "UPDATE media_representation SET width_px = 512, height_px = 384 "
            "WHERE representation_id = 2",
            (),
            "reduce dimensions",
        ),
        (
            "UPDATE media_representation SET recipe_json = '[]' WHERE representation_id = 1",
            (),
            "recipe must",
        ),
    ],
)
def test_media_validator_detects_cross_row_errors(media_db, sql, parameters, error):
    with closing(connect(media_db)) as connection:
        connection.execute(sql, parameters)
    with pytest.raises(ValidationError, match=error):
        validate_database(media_db, check_digests=False)


def test_derivative_cycle_guards(media_db):
    with closing(connect(media_db)) as connection:
        connection.execute(
            "UPDATE media_representation SET parent_representation_id = 2 "
            "WHERE representation_id = 3"
        )
        with pytest.raises(sqlite3.IntegrityError, match="hierarchy cycle"):
            connection.execute(
                "UPDATE media_representation SET parent_representation_id = 3 "
                "WHERE representation_id = 2"
            )


def test_content_is_deduplicated_across_assets(media_db):
    with closing(connect(media_db)) as connection:
        original = connection.execute(
            "SELECT * FROM media_representation WHERE representation_id = 1"
        ).fetchone()
        old = connection.execute(
            "SELECT content_sha256 FROM media_representation WHERE representation_id = 4"
        ).fetchone()[0]
        seed = connection.execute(
            "SELECT generation_seed FROM media_provenance WHERE asset_id = 1"
        ).fetchone()[0]
        connection.execute(
            "UPDATE media_representation SET content_sha256 = ?, file_extension = 'png', "
            "recipe_json = ? WHERE representation_id = 4",
            (original["content_sha256"], original["recipe_json"]),
        )
        connection.execute(
            "UPDATE media_provenance SET original_content_sha256 = ?, recipe_json = ?, "
            "generation_seed = ? WHERE asset_id = 2",
            (original["content_sha256"], original["recipe_json"], seed),
        )
        connection.execute("DELETE FROM media_blob WHERE content_sha256 = ?", (old,))
        connection.execute("DELETE FROM media_content WHERE content_sha256 = ?", (old,))
        assert connection.execute("SELECT count(*) FROM media_blob").fetchone()[0] == 43
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO media_blob SELECT * FROM media_blob LIMIT 1")
    assert validate_database(media_db, check_digests=False)["valid"]


def test_missing_blob_is_allowed_semantically_and_detected_by_default_digests(media_db):
    with closing(connect(media_db)) as connection:
        connection.execute(
            "DELETE FROM media_blob WHERE content_sha256 = "
            "(SELECT content_sha256 FROM media_blob LIMIT 1)"
        )
    assert validate_database(media_db, check_digests=False)["valid"]
    with pytest.raises(ValidationError, match="digest/count"):
        validate_database(media_db)


def test_failure_preserves_previous_media_database(media_source, media_db, monkeypatch):
    previous = media_db.read_bytes()

    def fail(_connection):
        raise ValueError("deliberate media validation failure")

    monkeypatch.setattr(builder, "validate_connection", fail)
    with pytest.raises(ValueError, match="deliberate"):
        builder.build_media(media_source, media_db, overwrite=True)
    assert media_db.read_bytes() == previous
    assert not list(media_db.parent.glob(".ahatadb-*"))


def test_cli_media_snapshot_projections_and_export(tmp_path, capsys):
    source = tmp_path / "source"
    assert main(["snapshot", "--module", "media", "--with-retail", "--output", str(source)]) == 0
    dataset_id = json.loads(capsys.readouterr().out)["dataset_id"]
    for module in ("core", "retail", "media"):
        path = tmp_path / f"{module}.sqlite"
        assert (
            main(
                ["build", "--module", module, "--from-snapshot", str(source), "--output", str(path)]
            )
            == 0
        )
        assert json.loads(capsys.readouterr().out)["dataset_id"] == dataset_id
    path = tmp_path / "metadata.sqlite"
    assert (
        main(["build", "--from-snapshot", str(source), "--without-blobs", "--output", str(path)])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["row_counts"]["media_blob"] == 0
    assert (
        main(["export-media", "--from-snapshot", str(source), "--output", str(tmp_path / "assets")])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["assets"] == 24


@pytest.mark.parametrize(
    "arguments",
    [
        ["build", "--module", "retail", "--with-retail"],
        ["build", "--assets", "1"],
        ["build", "--module", "media", "--orders", "10"],
        ["build", "--without-blobs"],
    ],
)
def test_cli_invalid_media_argument_combinations(arguments):
    with pytest.raises(SystemExit):
        main(arguments)


def test_core_runs_with_pillow_imports_blocked(tmp_path):
    code = """
import builtins, socket
original_import = builtins.__import__
def guarded(name, *a, **kw):
    if name == 'PIL' or name.startswith('PIL.'): raise ImportError('Pillow blocked')
    return original_import(name, *a, **kw)
def denied(*a, **kw): raise AssertionError('network blocked')
builtins.__import__ = guarded
socket.socket.connect = denied
from ahatadb.cli import main
raise SystemExit(main(['build', '--output', 'Core.sqlite']))
"""
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["distribution"] == "AhataCore"


@pytest.mark.parametrize("family", ["raster", "svg", "wav", "avi", "pdf"])
def test_original_formats_are_valid_and_deterministic(family):
    seed = "1234567890abcdef" * 4
    producer = {"raster": raster, "svg": svg, "wav": wav, "avi": avi}
    first = pdf(1, "2026-01-01") if family == "pdf" else producer[family](seed)
    second = pdf(1, "2026-01-01") if family == "pdf" else producer[family](seed)
    assert first == second
    representations = first if family == "raster" else (first,)
    for data, _extension, mime, physical, _recipe in representations:
        assert probe(data, mime) == physical


@pytest.mark.parametrize(
    "mime",
    [
        "image/png",
        "image/jpeg",
        "image/svg+xml",
        "audio/wav",
        "video/x-msvideo",
        "application/pdf",
        "unknown/type",
    ],
)
def test_invalid_payloads_fail_format_checks(mime):
    with pytest.raises((ValueError, OSError)):
        probe(b"not a valid file", mime)


def test_active_or_external_svg_is_rejected():
    payload = b'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="192"><script/></svg>'
    with pytest.raises(ValueError, match="active or external"):
        probe(payload, "image/svg+xml")


def test_svg_event_handlers_are_rejected():
    payload = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="192" onload="alert(1)"/>'
    )
    with pytest.raises(ValueError, match="active or unsupported"):
        probe(payload, "image/svg+xml")


def test_asset_code_cannot_escape_export_directory(media_source, tmp_path):
    tables = tuple(
        TableData(t.spec, (replace(t.rows[0], asset_code="../../escape"), *t.rows[1:]))
        if t.spec.name == "media_asset"
        else t
        for t in media_source.tables
    )
    invalid = replace(media_source, tables=tables)
    with pytest.raises(ValidationError, match="safe portable path"):
        export_media(invalid, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_missing_snapshot_payload_is_not_downloaded(media_source, tmp_path):
    directory = tmp_path / "source"
    write_snapshot(media_source, directory)
    next((directory / "blobs").iterdir()).unlink()
    with pytest.raises(FileNotFoundError):
        read_snapshot(directory)


def test_export_requires_available_bytes_before_creating_output(media_source, tmp_path):
    tables = tuple(
        TableData(t.spec, ()) if t.spec.name == "media_blob" else t for t in media_source.tables
    )
    metadata = replace(media_source, tables=tables)
    validate_source(metadata)
    with pytest.raises(ValueError, match="requires all locally available"):
        export_media(metadata, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_export_write_failure_removes_partial_directory(media_source, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("simulated disk full")

    monkeypatch.setattr(Path, "write_bytes", fail)
    with pytest.raises(OSError, match="disk full"):
        export_media(media_source, tmp_path / "output")
    assert not (tmp_path / "output").exists()
    assert not list(tmp_path.glob(".ahatadb-media-*"))


def test_recipe_processor_matches_recorded_encoder(media_source):
    modules = json.loads(media_source.modules_json)
    modules["media"]["processor"]["pillow"] = "different"
    from ahatadb.resources import canonical_json

    with pytest.raises(ValidationError, match="recipe processor"):
        validate_source(replace(media_source, modules_json=canonical_json(modules)))


def test_optional_independent_video_decoder(tmp_path):
    ffprobe, ffmpeg = shutil.which("ffprobe"), shutil.which("ffmpeg")
    if not ffprobe or not ffmpeg:
        pytest.skip("optional external video tools not installed")
    path = tmp_path / "original.avi"
    path.write_bytes(avi("1234567890abcdef" * 4)[0])
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name,width,height,nb_frames",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stream = json.loads(result.stdout)["streams"][0]
    assert (stream["codec_name"], stream["width"], stream["height"], stream["nb_frames"]) == (
        "rawvideo",
        64,
        48,
        "4",
    )
    subprocess.run(
        [ffmpeg, "-v", "error", "-protocol_whitelist", "file", "-i", str(path), "-f", "null", "-"],
        capture_output=True,
        check=True,
    )


def test_optional_independent_pdf_reader(tmp_path):
    tool = shutil.which("pdfinfo")
    if not tool:
        pytest.skip("optional PDF reader not installed")
    path = tmp_path / "original.pdf"
    path.write_bytes(pdf(1, "2026-01-01")[0])
    output = subprocess.run([tool, str(path)], capture_output=True, text=True, check=True).stdout
    assert any(
        line.startswith("Pages:") and line.split()[-1] == "1" for line in output.splitlines()
    )


def test_media_documented_queries_execute(media_db):
    examples = Path(__file__).resolve().parents[1] / "docs/media-examples.sql"
    with closing(connect(media_db, read_only=True)) as connection:
        statement = ""
        for line in examples.read_text().splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                assert connection.execute(statement).fetchall()
                statement = ""


def test_every_party_has_a_suitable_avatar(media_source, media_db):
    rows = media_source.row_maps()
    kinds = {r["party_id"]: r["party_kind"] for r in rows["core_party"]}
    operations = {
        r["asset_id"]: json.loads(r["recipe_json"])["operation"] for r in rows["media_provenance"]
    }
    sets = {
        r["asset_id"]: json.loads(r["recipe_json"]).get("portrait_set")
        for r in rows["media_provenance"]
    }
    asset_kinds = Counter(r["asset_kind"] for r in rows["media_asset"])
    assert (asset_kinds["avatar"], asset_kinds["portrait"]) == (4, 12)
    employees = {r["person_party_id"] for r in rows["core_employee"]}
    assert employees and employees < {p for p, kind in kinds.items() if kind == "person"}
    assert {r["party_id"] for r in rows["media_party_avatar"]} == set(kinds)
    for link in rows["media_party_avatar"]:
        party = link["party_id"]
        if kinds[party] == "organisation":
            assert operations[link["asset_id"]] == "organisation_emblem"
        else:
            assert operations[link["asset_id"]] == "ai_portrait"
            assert sets[link["asset_id"]] == ("formal" if party in employees else "casual")
    with closing(connect(media_db, read_only=True)) as connection:
        view = connection.execute(
            "SELECT party_kind, count(*), min(has_blob), min(width_px), max(height_px), "
            "group_concat(DISTINCT mime_type) FROM vw_media_party_avatar GROUP BY party_kind "
            "ORDER BY party_kind"
        ).fetchall()
    people = sum(kind == "person" for kind in kinds.values())
    assert list(map(tuple, view)) == [
        ("organisation", len(kinds) - people, 1, 128, 128, "image/png"),
        ("person", people, 1, 320, 480, "image/jpeg"),
    ]


def test_portraits_are_declared_ai_generated_and_match_their_manifest(media_source):
    document = json.loads(resource_text("portraits", "manifest.json"))
    assert document["source_kind"] == "ai_generated" and document["license_id"] == "MIT"
    entries = document["portraits"]
    assert Counter((e["portrait_set"], e["presentation"]) for e in entries) == {
        ("formal", "feminine"): 28,
        ("formal", "masculine"): 24,
        ("casual", "feminine"): 20,
        ("casual", "masculine"): 21,
    }
    assert len({e["sha256"] for e in entries}) == len({e["source_sha256"] for e in entries}) == 93
    for entry in entries:
        for name, digest, size in (
            (entry["file"], entry["sha256"], (320, 480)),
            (entry["thumbnail_file"], entry["thumbnail_sha256"], (96, 144)),
        ):
            data = resource_bytes("portraits", name)
            assert sha256(data) == digest
            with Image.open(io.BytesIO(data)) as image:
                assert image.format == "JPEG" and image.size == size
                assert dict(image.getexif()) == {270: document["notice"].split(" Any ")[0]}
    rows = media_source.row_maps()
    for row in rows["media_provenance"]:
        recipe = json.loads(row["recipe_json"])
        if recipe["operation"] == "ai_portrait":
            assert row["source_kind"] == "ai_generated"
            assert row["original_content_sha256"] in {e["sha256"] for e in entries}


def test_portraits_suit_given_names(media_source):
    assert name_presentation("Mary", "en_GB") == "feminine"
    assert name_presentation("Robert", "en_GB") == "masculine"
    assert name_presentation("Zzyzx", "en_GB") is None
    assert name_presentation(None, "en_GB") is None
    assert name_presentation("Mary", "xx_XX") is None
    rows = media_source.row_maps()
    presentations = {
        r["asset_id"]: json.loads(r["recipe_json"]).get("presentation")
        for r in rows["media_provenance"]
    }
    shown = {r["party_id"]: presentations[r["asset_id"]] for r in rows["media_party_avatar"]}
    outcomes = Counter()
    for person in rows["core_person"]:
        wanted = name_presentation(person["given_name"], person["name_locale"])
        outcomes[wanted] += 1
        assert wanted in (None, shown[person["party_id"]])
    assert outcomes["feminine"] and outcomes["masculine"]
    person = next(
        p for p in rows["core_person"] if name_presentation(p["given_name"], p["name_locale"])
    )
    employees = {r["person_party_id"] for r in rows["core_employee"]}
    sets = {
        r["asset_id"]: json.loads(r["recipe_json"]).get("portrait_set")
        for r in rows["media_provenance"]
    }
    wanted_set = "formal" if person["party_id"] in employees else "casual"
    other = next(
        a
        for a, shows in presentations.items()
        if shows not in (None, shown[person["party_id"]]) and sets[a] == wanted_set
    )
    tables = tuple(
        TableData(
            t.spec,
            tuple(
                replace(r, asset_id=other) if r.party_id == person["party_id"] else r
                for r in t.rows
            ),
        )
        if t.spec.name == "media_party_avatar"
        else t
        for t in media_source.tables
    )
    with pytest.raises(ValidationError, match="does not suit the given name"):
        validate_source(replace(media_source, tables=tables))


def test_employee_must_not_take_a_casual_portrait(media_source):
    rows = media_source.row_maps()
    employee = rows["core_employee"][0]["person_party_id"]
    given = {r["party_id"]: (r["given_name"], r["name_locale"]) for r in rows["core_person"]}
    casual = next(
        r["asset_id"]
        for r in rows["media_provenance"]
        if json.loads(r["recipe_json"]).get("portrait_set") == "casual"
        and json.loads(r["recipe_json"])["presentation"]
        == (name_presentation(*given[employee]) or "feminine")
    )
    tables = tuple(
        TableData(
            t.spec,
            tuple(replace(r, asset_id=casual) if r.party_id == employee else r for r in t.rows),
        )
        if t.spec.name == "media_party_avatar"
        else t
        for t in media_source.tables
    )
    with pytest.raises(ValidationError, match="employees take formal portraits"):
        validate_source(replace(media_source, tables=tables))


def test_drawn_person_avatars_remain_available(snapshot):
    config = replace(load_media_config(), person_avatars=8, formal_portraits=0, casual_portraits=0)
    source = generate_media(snapshot, config)
    validate_source(source)
    rows = source.row_maps()
    kinds = {r["party_id"]: r["party_kind"] for r in rows["core_party"]}
    operations = {
        r["asset_id"]: json.loads(r["recipe_json"])["operation"] for r in rows["media_provenance"]
    }
    assert {r["source_kind"] for r in rows["media_provenance"]} == {"original"}
    for link in rows["media_party_avatar"]:
        expected = "person_avatar" if kinds[link["party_id"]] == "person" else "organisation_emblem"
        assert operations[link["asset_id"]] == expected


def test_avatar_must_suit_party_kind(media_source):
    rows = media_source.row_maps()
    person = next(r["party_id"] for r in rows["core_party"] if r["party_kind"] == "person")
    emblem = next(
        r["asset_id"]
        for r in rows["media_provenance"]
        if json.loads(r["recipe_json"])["operation"] == "organisation_emblem"
    )
    tables = tuple(
        TableData(
            t.spec,
            tuple(replace(r, asset_id=emblem) if r.party_id == person else r for r in t.rows),
        )
        if t.spec.name == "media_party_avatar"
        else t
        for t in media_source.tables
    )
    with pytest.raises(ValidationError, match="does not suit the party kind"):
        validate_source(replace(media_source, tables=tables))
