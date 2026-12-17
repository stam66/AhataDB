"""Deterministic, bounded synthetic adult outpatient histories; entirely offline."""

import json
import random
from dataclasses import asdict, replace
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ahatadb.config import ConfigurationError
from ahatadb.health_config import HealthConfig
from ahatadb.health_rules import (
    CONDITIONS,
    FOLLOWUP_DAYS,
    PROCEDURES,
    REGIMENS,
    bmi_scaled,
    render_report,
    result_flag,
)
from ahatadb.model import health as m
from ahatadb.model.snapshot import Snapshot, TableData
from ahatadb.resources import canonical_json, resource_text, sha256
from ahatadb.validation import config_from_json, validate_source


def _rng(seed, entity):
    return random.Random(
        int(sha256(canonical_json(["ahatadb-seed-v1", seed, "health", entity]).encode()), 16)
    )


def _at(value):
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _age(birth, on):
    return on.year - birth.year - ((on.month, on.day) < (birth.month, birth.day))


def generate_health(source: Snapshot, config: HealthConfig) -> Snapshot:
    validate_source(source)
    modules = json.loads(source.modules_json)
    if "health" in modules:
        raise ValueError("source already contains Health records")
    core = config_from_json(source.config_json)
    config.validate_core(core)
    day = core.as_of_date
    beginning = day - timedelta(days=config.history_days)
    rows = source.row_maps()
    records = {spec.record_type: [] for spec in m.TABLES}

    def add(row):
        records[type(row)].append(row)
        return row

    def next_id(record):
        return len(records[record]) + 1

    fixture = json.loads(resource_text("reference", "health.json"))
    for spec in m.TABLES:
        name = spec.name.removeprefix("health_")
        for values in fixture.get(name, []):
            add(spec.record_type(*values))
    # Choose ages explicitly; never infer clinical traits from names, locale or nationality.
    eligible = [
        p
        for p in rows["core_person"]
        if p["birth_on"] and _age(date.fromisoformat(p["birth_on"]), beginning) >= 19
    ]
    clinician_pool = [
        p for p in eligible if _age(date.fromisoformat(p["birth_on"]), beginning) >= 25
    ]
    rng = _rng(core.seed, "roles")
    if len(clinician_pool) < config.clinicians:
        raise ConfigurationError(
            "Health lacks enough Core people aged 25+ at history start for clinicians"
        )
    clinicians = rng.sample(clinician_pool, config.clinicians)
    clinician_ids = {p["party_id"] for p in clinicians}
    patient_pool = [p for p in eligible if p["party_id"] not in clinician_ids]
    if len(patient_pool) < config.patients:
        raise ConfigurationError(
            "Health lacks enough disjoint adult Core patients at history start"
        )
    for i, person in enumerate(clinicians, 1):
        add(
            m.Clinician(
                i, person["party_id"], f"CLN-{i:05d}", "primary_care", beginning.isoformat()
            )
        )
    patients = rng.sample(patient_pool, config.patients)
    for i, person in enumerate(patients, 1):
        add(
            m.Patient(
                i,
                person["party_id"],
                f"PAT-{i:06d}",
                beginning.isoformat(),
                m.SCENARIOS[(i - 1) % 4],
                "none_known",
            )
        )
    zones = {}
    for i, loc in enumerate(rows["core_location"][: config.facilities], 1):
        add(m.Facility(i, loc["location_id"], f"CLINIC-{i:04d}"))
        zones[i] = ZoneInfo(loc["time_zone_name"])

    occupied = set()

    def book(patient, clinician, facility, target, latest):
        """Six weekday clinic slots in the facility's local time, persisted as UTC."""
        cursor = target
        while cursor <= latest:
            if cursor.weekday() < 5:
                for slot in range(6):
                    local = datetime.combine(cursor, time(9), zones[facility]) + timedelta(
                        minutes=30 * slot
                    )
                    instant = _at(local)
                    keys = (("clinician", clinician, instant), ("patient", patient, instant))
                    if not any(k in occupied for k in keys):
                        occupied.update(keys)
                        return local.astimezone(UTC)
            cursor += timedelta(days=1)
        raise ConfigurationError(
            "Health appointment capacity exhausted in the configured history window"
        )

    first_visits = {}
    prescriptions_by_encounter = {}
    administrations_by_encounter = {}
    results_by_encounter = {}
    measurements_by_encounter = {}
    diagnoses_by_encounter = {}
    report_times = {}
    patient_values = {}
    for i in range(config.encounters):
        patient = records[m.Patient][i % config.patients]
        pid = patient.patient_id
        cid = (pid - 1) % config.clinicians + 1
        fid = (cid - 1) % config.facilities + 1
        scenario = patient.scenario_code
        review = pid in first_visits
        prng = _rng(core.seed, ["patient", pid])
        if not review:
            target = beginning + timedelta(days=prng.randrange(config.history_days - 399))
            start = book(pid, cid, fid, target, day - timedelta(days=368))
            first_visits[pid] = start
            height = prng.randint(1600, 1900)
            weight = prng.randint(550, 950)
            # Bound BMI coherently by deriving weight from height and an illustrative BMI.
            target_bmi = (
                prng.randint(2500, 3200) if scenario == "diabetes" else prng.randint(2000, 2900)
            )
            weight = (target_bmi * height * height + 5_000_000) // 10_000_000
            patient_values[pid] = (height, weight, prng.randint(66, 76))
        else:
            target = first_visits[pid].astimezone(zones[fid]).date() + timedelta(
                days=FOLLOWUP_DAYS[scenario]
            )
            start = book(pid, cid, fid, target, day - timedelta(days=2))
        eid = i + 1
        end = start + timedelta(minutes=30)
        aid = next_id(m.Appointment)
        add(m.Appointment(aid, pid, cid, fid, _at(start), _at(end), "completed"))
        encounter = add(
            m.Encounter(
                eid,
                aid,
                pid,
                cid,
                fid,
                scenario,
                "review" if review else "initial",
                _at(start + timedelta(minutes=2)),
                _at(start + timedelta(minutes=27)),
            )
        )
        first_day = first_visits[pid].date()
        onset = (
            (first_day - timedelta(days=365))
            if scenario in {"hypertension", "diabetes"}
            else (first_day - timedelta(days=1))
            if scenario == "ankle_sprain"
            else start.date()
        )
        resolved = start.date().isoformat() if scenario == "ankle_sprain" and review else None
        side = ("left" if pid % 2 else "right") if scenario == "ankle_sprain" else "none"
        diagnosis = add(
            m.Diagnosis(
                next_id(m.Diagnosis), eid, CONDITIONS[scenario], onset.isoformat(), resolved, side
            )
        )
        diagnoses_by_encounter[eid] = asdict(diagnosis)
        for code in sorted(PROCEDURES[scenario]):
            add(
                m.Procedure(
                    next_id(m.Procedure),
                    eid,
                    code,
                    _at(start + timedelta(minutes=10)),
                    side if scenario == "ankle_sprain" else "none",
                )
            )
        height, weight, a1c = patient_values[pid]
        vrng = _rng(core.seed, ["encounter", eid])
        systolic = vrng.randint(126, 138) if scenario == "hypertension" else vrng.randint(110, 130)
        measured = {
            "systolic_bp": systolic,
            "diastolic_bp": vrng.randint(70, 84),
            "pulse": vrng.randint(64, 88),
            "respiratory_rate": vrng.randint(14, 18),
            "oxygen_saturation": vrng.randint(97, 100),
            "temperature": vrng.randint(363, 372),
            "height": height,
            "weight": weight,
            "bmi": bmi_scaled(height, weight),
            "pain": vrng.randint(3, 5) if scenario == "ankle_sprain" and not review else 0,
        }
        for code, value in sorted(measured.items()):
            add(
                m.Measurement(
                    next_id(m.Measurement), eid, code, _at(start + timedelta(minutes=5)), value
                )
            )
        measurements_by_encounter[eid] = measured
        results = []
        last_result = end
        if scenario == "diabetes":
            order = add(
                m.LabOrder(
                    next_id(m.LabOrder),
                    eid,
                    pid,
                    _at(start + timedelta(minutes=6)),
                    _at(start + timedelta(minutes=10)),
                )
            )
            last_result = start + timedelta(days=1)
            for code, value in (
                ("AH-HBA1C", a1c - (2 if review else 0)),
                ("AH-EGFR", vrng.randint(95, 115)),
            ):
                test = next(t for t in records[m.LabTest] if t.test_code == code)
                result = add(
                    m.LabResult(
                        next_id(m.LabResult),
                        order.lab_order_id,
                        code,
                        _at(last_result),
                        value,
                        result_flag(value, test.reference_low_scaled, test.reference_high_scaled),
                    )
                )
                results.append(asdict(result))
        results_by_encounter[eid] = results
        prescribed = []
        administered = []
        if not review and scenario in REGIMENS:
            code, dose, interval, maximum, prn, intent, instructions = REGIMENS[scenario]
            issued = (
                last_result + timedelta(minutes=15)
                if scenario == "diabetes"
                else start + timedelta(minutes=20)
            )
            starts = issued.date()
            ends = (starts + timedelta(days=3)).isoformat() if scenario == "ankle_sprain" else None
            prescription = add(
                m.Prescription(
                    next_id(m.Prescription),
                    eid,
                    pid,
                    code,
                    intent,
                    _at(issued),
                    starts.isoformat(),
                    ends,
                    dose,
                    interval,
                    maximum,
                    prn,
                    instructions,
                )
            )
            prescribed.append(asdict(prescription))
            if scenario == "ankle_sprain":
                administration = add(
                    m.Administration(
                        next_id(m.Administration),
                        eid,
                        pid,
                        prescription.prescription_id,
                        code,
                        _at(issued + timedelta(minutes=2)),
                        dose,
                        "oral",
                    )
                )
                administered.append(asdict(administration))
        prescriptions_by_encounter[eid] = prescribed
        administrations_by_encounter[eid] = administered
        report_times[eid] = _at(last_result + timedelta(minutes=30))

    extra_rng = _rng(core.seed, "unattended_appointments")
    for i in range(config.appointments - config.encounters):
        pid = i % config.patients + 1
        cid = (pid - 1) % config.clinicians + 1
        fid = (cid - 1) % config.facilities + 1
        status = ("scheduled", "cancelled", "no_show")[i % 3]
        target = (
            day + timedelta(days=7 + extra_rng.randrange(14))
            if status == "scheduled"
            else day - timedelta(days=30 + extra_rng.randrange(30))
        )
        latest = day + timedelta(days=90) if status == "scheduled" else day - timedelta(days=1)
        start = book(pid, cid, fid, target, latest)
        add(
            m.Appointment(
                next_id(m.Appointment),
                pid,
                cid,
                fid,
                _at(start),
                _at(start + timedelta(minutes=30)),
                status,
            )
        )
    for encounter in records[m.Encounter]:
        eid = encounter.encounter_id
        text = render_report(
            asdict(encounter),
            diagnoses_by_encounter[eid],
            measurements_by_encounter[eid],
            results_by_encounter[eid],
            prescriptions_by_encounter[eid],
            administrations_by_encounter[eid],
        )
        add(
            m.Report(
                next_id(m.Report), eid, encounter.clinician_id, report_times[eid], "final", text
            )
        )

    modules["health"] = {
        "schema_version": "0.1.0",
        "config": asdict(config),
        "schema_sha256": sha256(resource_text("schema", "health.sql").encode()),
        "fixture_sha256": sha256(resource_text("reference", "health.json").encode()),
    }
    health_tables = tuple(
        TableData(
            spec,
            tuple(
                sorted(
                    records[spec.record_type],
                    key=lambda r: tuple(getattr(r, k) for k in spec.primary_key),
                )
            ),
        )
        for spec in m.TABLES
    )
    result = replace(
        source, tables=source.tables + health_tables, modules_json=canonical_json(modules)
    )
    validate_source(result)
    return result
