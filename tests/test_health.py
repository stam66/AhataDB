import json
import random
import subprocess
import sys
from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ahatadb.backends.sqlite import connect, schema_sql, tables_from_connection, validate_database
from ahatadb.build import core as builder
from ahatadb.cli import main
from ahatadb.config import ConfigurationError, load_config
from ahatadb.generators.core import generate_core
from ahatadb.generators.health import generate_health
from ahatadb.generators.media import generate_media
from ahatadb.generators.retail import generate_retail
from ahatadb.health_config import HealthConfig, load_health_config
from ahatadb.health_rules import bmi_scaled, result_flag
from ahatadb.health_validation import validate_health_rows
from ahatadb.media_config import load_media_config
from ahatadb.model import health as m
from ahatadb.model.snapshot import TableData, read_snapshot, write_snapshot
from ahatadb.resources import canonical_json, sha256
from ahatadb.retail_config import load_retail_config
from ahatadb.validation import ValidationError, validate_source


@pytest.fixture(scope="session")
def health_source(snapshot):
    return generate_health(snapshot, load_health_config())


@pytest.fixture
def health_db(health_source, tmp_path):
    path = tmp_path / "AhataHealth.sqlite"
    builder.build_health(health_source, path)
    return path


def test_scenario_history_and_independent_clinical_facts(health_source, snapshot):
    assert health_source.tables[:13] == snapshot.tables
    rows = health_source.row_maps()
    assert {r["scenario_code"] for r in rows["health_encounter"]} == set(m.SCENARIOS)
    assert {r["appointment_status"] for r in rows["health_appointment"]} == {
        "completed",
        "cancelled",
        "no_show",
        "scheduled",
    }
    assert len(rows["health_encounter"]) == len(rows["health_report"]) == 24
    assert len(rows["health_measurement"]) == 240
    for patient in rows["health_patient"]:
        visits = sorted(
            [r for r in rows["health_encounter"] if r["patient_id"] == patient["patient_id"]],
            key=lambda r: r["started_at"],
        )
        assert [r["visit_kind"] for r in visits] == ["initial", "review"]
        for visit in visits:
            eid = visit["encounter_id"]
            report = next(
                r["report_text"] for r in rows["health_report"] if r["encounter_id"] == eid
            )
            doses = [r for r in rows["health_administration"] if r["encounter_id"] == eid]
            if visit["scenario_code"] == "ankle_sprain" and visit["visit_kind"] == "initial":
                assert len(doses) == 1 and doses[0]["dose_mg"] == 500
                assert "Administered in clinic: AH-PARACETAMOL-500 500 mg oral" in report
            else:
                assert not doses
                assert "No medication administration recorded" in report
            if visit["scenario_code"] == "diabetes":
                assert "AH-HBA1C:" in report and "laboratory flag high" in report
                assert "mL/min/1.73m2; laboratory flag normal" in report
            if visit["scenario_code"] == "ankle_sprain" and visit["visit_kind"] == "review":
                assert "pain resolved" in report and "pain: 0 score/10" in report
    meds = {r["medication_code"]: r for r in rows["health_medication"]}
    for rx in rows["health_prescription"]:
        assert rx["dose_mg"] == meds[rx["medication_code"]]["strength_mg"]
        assert rx["minimum_interval_hours"] * rx["maximum_doses_per_day"] <= 24
        if rx["medication_code"] == "AH-PARACETAMOL-500":
            assert rx["is_as_needed"] == 1 and rx["maximum_doses_per_day"] == 4
            assert date.fromisoformat(rx["ends_on"]) - date.fromisoformat(
                rx["starts_on"]
            ) == timedelta(days=3)
        else:
            assert rx["prescription_intent"] == "renewal" and rx["ends_on"] is None


def test_health_is_deterministic_and_independent_of_identity_text(snapshot, health_source):
    random.seed(12345)
    assert generate_health(snapshot, load_health_config()) == health_source
    changed = replace(
        snapshot,
        tables=tuple(
            TableData(t.spec, tuple(replace(r, display_name="架空 Δοκιμή") for r in t.rows))
            if t.spec.name == "core_party"
            else t
            for t in snapshot.tables
        ),
    )
    assert generate_health(changed, load_health_config()).tables[13:] == health_source.tables[13:]
    with pytest.raises(ValueError, match="already contains"):
        generate_health(health_source, load_health_config())


@settings(max_examples=8, deadline=None)
@given(
    seed=st.integers(min_value=0, max_value=2**32),
    simulated=st.sampled_from(["2024-02-29", "2026-01-01", "2030-08-31"]),
)
def test_health_different_seeds_and_calendar_boundaries(seed, simulated):
    source = generate_health(
        generate_core(load_config(seed=seed, as_of_date=simulated)), load_health_config()
    )
    validate_source(source)


@settings(max_examples=30)
@given(height=st.integers(1500, 2000), weight=st.integers(500, 1500))
def test_bmi_exact_decimal_rounding(height, weight):
    bmi = (Decimal(weight) / 10) / (Decimal(height) / 1000) ** 2
    assert bmi_scaled(height, weight) == int(
        (bmi * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    )


@pytest.mark.parametrize(
    "value,low,high,expected",
    [
        (39, 40, 56, "low"),
        (40, 40, 56, "normal"),
        (56, 40, 56, "normal"),
        (57, 40, 56, "high"),
        (100, 90, None, "normal"),
        (20, None, 56, "normal"),
    ],
)
def test_lab_reference_boundaries(value, low, high, expected):
    assert result_flag(value, low, high) == expected


@pytest.mark.parametrize(
    "overrides",
    [
        {"patients": -1},
        {"patients": True},
        {"encounters": 25},
        {"appointments": 23},
        {"clinicians": 0},
        {"facilities": 0},
        {"history_days": 399},
        {"history_days": 3651},
    ],
)
def test_invalid_health_configuration(overrides):
    with pytest.raises(ConfigurationError):
        replace(load_health_config(), **overrides)


def test_capacity_and_age_failures_are_explicit(snapshot):
    with pytest.raises(ConfigurationError, match="exceed Core people"):
        generate_health(snapshot, replace(load_health_config(), patients=40))
    with pytest.raises(ConfigurationError, match="exceed Core locations"):
        generate_health(snapshot, replace(load_health_config(), facilities=9))
    with pytest.raises(ConfigurationError, match="aged 25"):
        generate_health(
            snapshot,
            replace(
                load_health_config(),
                history_days=3650,
                clinicians=40,
                patients=0,
                encounters=0,
                appointments=0,
            ),
        )
    zero = HealthConfig(0, 0, 0, 0, 0)
    result = generate_health(snapshot, zero)
    assert not result.row_maps()["health_patient"]
    validate_source(result)


@pytest.mark.parametrize(
    "table,index,updates,message",
    [
        ("patient", 0, {"person_party_id": 999999999}, "missing core_person"),
        ("patient", 0, {"allergy_status": "unknown"}, "unsupported value"),
        ("patient", 0, {"registered_on": "2025-02-30"}, "invalid date"),
        ("appointment", 0, {"appointment_status": "cancelled"}, "status/encounter"),
        ("appointment", 0, {"ends_at": "2020-01-01T00:00:00Z"}, "duration"),
        ("appointment", 0, {"starts_at": "2024-01-01T10:00:00+00:00"}, "invalid date/UTC"),
        ("encounter", 0, {"patient_id": 2}, "missing health_appointment"),
        ("encounter", 0, {"scenario_code": "diabetes"}, "scenario mismatch"),
        ("encounter", 0, {"visit_kind": "review"}, "initial then optional review"),
        ("diagnosis", 0, {"condition_code": "AH-DIABETES-T2"}, "diagnosis/scenario"),
        ("diagnosis", 0, {"onset_on": "2026-01-01"}, "onset after encounter"),
        ("diagnosis", 3, {"laterality_code": "none"}, "laterality"),
        ("diagnosis", 15, {"resolved_on": None}, "must resolve"),
        ("procedure", 0, {"performed_at": "2020-01-01T00:00:00Z"}, "procedure outside"),
        ("observation_type", 0, {"unit_code": "lb"}, "units or reference"),
        ("lab_test", 1, {"decimal_places": 0}, "units or reference"),
        ("measurement", 0, {"value_scaled": 1}, "measurement out"),
        ("prescription", 0, {"dose_mg": 500}, "drug/dose/interval"),
        ("prescription", 0, {"starts_on": "2020-01-01"}, "start/issue"),
        ("prescription", 2, {"ends_on": None}, "three-day"),
        ("prescription", 2, {"maximum_doses_per_day": 8}, "drug/dose/interval"),
        ("administration", 0, {"patient_id": 5}, "missing health_prescription"),
        ("administration", 0, {"route_code": "intravenous"}, "unsupported value"),
        ("administration", 0, {"dose_mg": 1000}, "dose/route mismatch"),
        ("administration", 0, {"administered_at": "2020-01-01T00:00:00Z"}, "administration before"),
        ("lab_order", 0, {"ordered_at": "2025-12-31T00:00:00Z"}, "order/specimen"),
        ("lab_result", 1, {"value_scaled": 30}, "renal impairment"),
        ("lab_result", 0, {"abnormal_flag": "normal"}, "flag/reference"),
        ("lab_result", 0, {"resulted_at": "2020-01-01T00:00:00Z"}, "result before collection"),
        ("report", 0, {"author_clinician_id": 2}, "missing health_encounter"),
        ("report", 0, {"signed_at": "2020-01-01T00:00:00Z"}, "report signed before"),
        ("report", 0, {"signed_at": "2027-01-01T00:00:00Z"}, "future clinical event"),
        (
            "report",
            0,
            {"report_text": "All tests normal and no diagnoses."},
            "contradicts structured",
        ),
    ],
)
def test_clinical_corruption_is_rejected(health_source, table, index, updates, message):
    rows = health_source.row_maps()
    rows["health_" + table][index].update(updates)
    with pytest.raises(ValidationError, match=message):
        validate_health_rows(rows, date(2026, 1, 1))


def test_missing_results_bmi_recovery_and_registration_checks(health_source):
    rows = health_source.row_maps()
    rows["health_lab_result"].pop()
    with pytest.raises(ValidationError, match="result coverage"):
        validate_health_rows(rows, date(2026, 1, 1))
    rows = health_source.row_maps()
    next(r for r in rows["health_measurement"] if r["observation_code"] == "bmi")[
        "value_scaled"
    ] += 10
    with pytest.raises(ValidationError, match="BMI/height/weight"):
        validate_health_rows(rows, date(2026, 1, 1))
    rows = health_source.row_maps()
    next(
        r
        for r in rows["health_measurement"]
        if r["observation_code"] == "pain" and r["encounter_id"] == 16
    )["value_scaled"] = 4
    with pytest.raises(ValidationError, match="recovery"):
        validate_health_rows(rows, date(2026, 1, 1))
    rows = health_source.row_maps()
    clinician = rows["health_clinician"][0]
    next(p for p in rows["core_person"] if p["party_id"] == clinician["person_party_id"])[
        "birth_on"
    ] = "2010-01-01"
    with pytest.raises(ValidationError, match="age at registration"):
        validate_health_rows(rows, date(2026, 1, 1))


def test_unexpected_prescription_on_preventive_visit_rejected(health_source):
    rows = health_source.row_maps()
    # Valid parent keys, but this scenario has no medication indication.
    prescription = dict(rows["health_prescription"][0])
    prescription.update(prescription_id=999, encounter_id=1, patient_id=1)
    rows["health_prescription"].append(prescription)
    with pytest.raises(ValidationError, match="scenario prescription coverage"):
        validate_health_rows(rows, date(2026, 1, 1))


def test_health_source_configured_counts_are_verified(health_source):
    modules = json.loads(health_source.modules_json)
    modules["health"]["config"]["patients"] = 13
    with pytest.raises(ValidationError, match="count differs from source configuration"):
        validate_source(replace(health_source, modules_json=canonical_json(modules)))


def test_clinician_overlap_and_self_care_rejected(health_source):
    rows = health_source.row_maps()
    first, fifth = rows["health_appointment"][0], rows["health_appointment"][4]
    assert first["clinician_id"] == fifth["clinician_id"]
    fifth.update(starts_at=first["starts_at"], ends_at=first["ends_at"])
    with pytest.raises(ValidationError, match="overlapping clinician"):
        validate_health_rows(rows, date(2026, 1, 1))
    rows = health_source.row_maps()
    rows["health_clinician"][0]["person_party_id"] = rows["health_patient"][0]["person_party_id"]
    with pytest.raises(ValidationError, match="disjoint"):
        validate_health_rows(rows, date(2026, 1, 1))


@pytest.mark.parametrize(
    "field,value",
    [("fixture_sha256", "0" * 64), ("schema_version", "9.0.0"), ("config", {"patients": 999})],
)
def test_module_metadata_is_checked(health_source, field, value):
    modules = json.loads(health_source.modules_json)
    modules["health"][field] = value
    with pytest.raises((ValidationError, TypeError)):
        validate_source(replace(health_source, modules_json=canonical_json(modules)))


def test_snapshot_roundtrip_projection_and_wheel_resources(health_source, tmp_path):
    source = tmp_path / "source"
    write_snapshot(health_source, source)
    assert read_snapshot(source) == health_source
    built = builder.build_health(read_snapshot(source), tmp_path / "health.sqlite")
    assert built["distribution"] == "AhataHealth"
    assert built["dataset_id"] == health_source.dataset_id
    report = builder.build_core(health_source, tmp_path / "core.sqlite")
    assert report["dataset_id"] == built["dataset_id"]
    with closing(connect(tmp_path / "health.sqlite", read_only=True)) as connection:
        assert tables_from_connection(connection, include_health=True) == health_source.tables


def test_four_distributions_share_one_source_and_no_sibling_tables(snapshot, tmp_path):
    source = generate_health(
        generate_media(generate_retail(snapshot, load_retail_config()), load_media_config()),
        load_health_config(),
    )
    assert source.manifest()["snapshot_version"] == 3
    for module in ("core", "retail", "media", "health"):
        path = tmp_path / f"{module}.sqlite"
        report = getattr(builder, f"build_{module}")(source, path)
        assert report["dataset_id"] == source.dataset_id
        with closing(connect(path, read_only=True)) as connection:
            assert tables_from_connection(connection) == snapshot.tables
            names = [
                r[0]
                for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            ]
            assert all(n.startswith(("core_", "meta_", module + "_")) for n in names)
    write_snapshot(source, tmp_path / "full-source")
    assert read_snapshot(tmp_path / "full-source") == source


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE health_patient SET person_party_id=999999999 WHERE patient_id=1",
        "UPDATE health_encounter SET patient_id=2 WHERE encounter_id=1",
        "UPDATE health_encounter SET appointment_id=25 WHERE encounter_id=1",
        "UPDATE health_appointment SET appointment_status='cancelled' WHERE appointment_id=1",
        "UPDATE health_appointment SET ends_at=starts_at WHERE appointment_id=1",
        "UPDATE health_diagnosis SET condition_code='UNKNOWN' WHERE diagnosis_id=1",
        "UPDATE health_prescription SET minimum_interval_hours=24 WHERE prescription_id=3",
        "UPDATE health_administration SET patient_id=5 WHERE administration_id=1",
        "UPDATE health_report SET author_clinician_id=2 WHERE report_id=1",
        "INSERT INTO health_encounter SELECT 999,25,1,1,1,'wellness','initial',"
        "'2025-01-01T09:00:00Z','2025-01-01T09:20:00Z'",
    ],
)
def test_sql_constraints_and_both_encounter_trigger_paths(health_db, sql):
    import sqlite3

    with closing(connect(health_db)) as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(sql)


def test_schema_relational_audit_and_views(health_db, health_source):
    with closing(connect(health_db, read_only=True)) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not connection.execute("PRAGMA foreign_key_check").fetchall()
        actual = set()
        for spec in m.TABLES:
            groups = {}
            for row in connection.execute(f"PRAGMA foreign_key_list({spec.name})"):
                groups.setdefault(row["id"], []).append(row)
            for rows in groups.values():
                rows.sort(key=lambda r: r["seq"])
                actual.add(
                    (
                        spec.name,
                        tuple(r["from"] for r in rows),
                        rows[0]["table"],
                        tuple(r["to"] for r in rows),
                    )
                )
        assert actual == set(m.FOREIGN_KEYS)
        assert (
            connection.execute("SELECT count(*) FROM vw_health_encounter_summary").fetchone()[0]
            == 24
        )
        assert connection.execute("SELECT count(*) FROM vw_health_lab_result").fetchone()[0] == 12
        assert (
            connection.execute("SELECT count(*) FROM vw_health_active_prescription").fetchone()[0]
            == 6
        )
        assert all(
            r[0] == "normal"
            for r in connection.execute(
                "SELECT abnormal_flag FROM vw_health_lab_result WHERE test_code='AH-EGFR'"
            )
        )
        plan = connection.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM health_appointment "
            "WHERE clinician_id=1 AND starts_at>'2024-01-01'"
        ).fetchall()
        assert any("ix_health_appointment_clinician_time" in r[3] for r in plan)
        for name in connection.execute(
            "SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        ):
            assert len(name[0]) <= 63
    examples = Path(__file__).resolve().parents[1] / "docs/health-examples.sql"
    with closing(connect(health_db, read_only=True)) as connection:
        connection.executescript(examples.read_text())


def test_edited_database_clinical_semantics_checked_without_digests(health_db):
    with closing(connect(health_db)) as connection:
        connection.execute(
            "UPDATE health_report SET report_text='Contradictory facts' WHERE report_id=1"
        )
    with pytest.raises(ValidationError, match="contradicts structured"):
        validate_database(health_db, check_digests=False)


def test_failed_health_rebuild_preserves_existing_file(health_source, health_db):
    previous = sha256(health_db.read_bytes())
    broken = replace(
        health_source,
        tables=tuple(
            TableData(t.spec, ()) if t.spec.name == "health_lab_result" else t
            for t in health_source.tables
        ),
    )
    with pytest.raises(ValidationError):
        builder.build_health(broken, health_db, overwrite=True)
    assert sha256(health_db.read_bytes()) == previous


def test_health_cli_and_argument_boundaries(tmp_path, capsys):
    source = tmp_path / "source"
    assert main(["snapshot", "--module", "health", "--output", str(source)]) == 0
    capsys.readouterr()
    output = tmp_path / "health.sqlite"
    assert main(["build", "--from-snapshot", str(source), "--output", str(output)]) == 0
    assert json.loads(capsys.readouterr().out)["distribution"] == "AhataHealth"
    for args in (
        ["build", "--patients", "2"],
        ["build", "--module", "retail", "--with-media"],
        ["build", "--from-snapshot", str(source), "--history-days", "730"],
        ["build", "--module", "health", "--without-blobs"],
    ):
        with pytest.raises(SystemExit):
            main(args)


def test_health_reproducibility_in_fresh_offline_process(health_source):
    script = """
import socket, random
def blocked(*a, **k): raise AssertionError('network forbidden')
socket.socket.connect=blocked
socket.create_connection=blocked
random.seed(999)
from ahatadb.config import load_config
from ahatadb.generators.core import generate_core
from ahatadb.generators.health import generate_health
from ahatadb.health_config import load_health_config
print(generate_health(generate_core(load_config()), load_health_config()).dataset_id)
"""
    result = subprocess.run(
        [sys.executable, "-c", script], check=True, capture_output=True, text=True
    )
    assert result.stdout.strip() == health_source.dataset_id


def test_health_schema_is_independent_of_siblings():
    assert "REFERENCES media_" not in schema_sql("health")
    assert "REFERENCES retail_" not in schema_sql("health")
