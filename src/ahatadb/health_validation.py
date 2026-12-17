"""Independent relational, temporal and bounded clinical consistency checks."""

import json
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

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
from ahatadb.resources import canonical_json, resource_text, sha256
from ahatadb.validation import ValidationError, config_from_json


def _instant(value):
    parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise ValueError("noncanonical UTC instant")
    return parsed


def _age(birth, on):
    return on.year - birth.year - ((on.month, on.day) < (birth.month, birth.day))


def validate_health_rows(tables: dict[str, list[dict]], as_of_date: date):
    errors = []

    def require(condition, message):
        if not condition:
            errors.append("Health: " + message)

    def checkpoint():
        if errors:
            raise ValidationError(errors)

    cutoff = datetime.combine(as_of_date + timedelta(days=1), datetime.min.time(), UTC)
    enums = {
        "scenario_code": m.SCENARIOS,
        "allergy_status": ("none_known",),
        "specialty": ("primary_care",),
        "route_code": ("oral",),
        "appointment_status": ("completed", "cancelled", "no_show", "scheduled"),
        "visit_kind": ("initial", "review"),
        "laterality_code": ("none", "left", "right"),
        "prescription_intent": ("renewal", "short_course"),
        "abnormal_flag": ("low", "normal", "high"),
        "report_status": ("final",),
    }
    for spec in m.TABLES:
        for row in tables[spec.name]:
            require(set(row) == set(spec.columns), f"{spec.name}: column inventory")
            checkpoint()
            for col in spec.schema()["columns"]:
                key, value = col["name"], row[col["name"]]
                if value is None:
                    require(col["nullable"], f"{spec.name}.{key}: required value is NULL")
                    continue
                expected = {"integer": int, "text": str}[col["type"]]
                require(type(value) is expected, f"{spec.name}.{key}: wrong logical type")
                if type(value) is not expected:
                    continue
                if expected is int:
                    require(-(2**63) <= value < 2**63, f"{spec.name}.{key}: integer range")
                if key.endswith("_id"):
                    require(value > 0, f"{spec.name}.{key}: positive ID required")
                if key.startswith("is_"):
                    require(value in (0, 1), f"{spec.name}.{key}: invalid flag")
                if expected is str:
                    require(bool(value.strip()), f"{spec.name}.{key}: blank text")
                if key in enums:
                    require(value in enums[key], f"{spec.name}.{key}: unsupported value")
                try:
                    if key.endswith("_on"):
                        parsed = date.fromisoformat(value)
                        require(
                            parsed.isoformat() == value, f"{spec.name}.{key}: noncanonical date"
                        )
                        if key != "ends_on":
                            require(parsed <= as_of_date, f"{spec.name}.{key}: future date")
                    if key.endswith("_at"):
                        instant = _instant(value)
                        if spec.name != "health_appointment":
                            require(instant < cutoff, f"{spec.name}.{key}: future clinical event")
                except ValueError:
                    require(False, f"{spec.name}.{key}: invalid date/UTC instant")
            checkpoint()
        for key in (spec.primary_key, *m.UNIQUE_KEYS.get(spec.name, ())):
            values = [tuple(r[k] for k in key) for r in tables[spec.name]]
            values = [v for v in values if None not in v]
            require(len(set(values)) == len(values), f"{spec.name}: duplicate key {key}")
    for child, cols, parent, pcols in m.FOREIGN_KEYS:
        parent_keys = {tuple(r[k] for k in pcols) for r in tables[parent]}
        for row in tables[child]:
            value = tuple(row[k] for k in cols)
            require(None in value or value in parent_keys, f"{child}: missing {parent} reference")
    checkpoint()
    # Fixed catalogues bind units, scales and ranges to the documented scenario version.
    fixture = json.loads(resource_text("reference", "health.json"))
    for spec in m.TABLES:
        name = spec.name.removeprefix("health_")
        if name in fixture:
            expected = {tuple(r) for r in fixture[name]}
            actual = {tuple(r[k] for k in spec.columns) for r in tables[spec.name]}
            require(
                actual == expected, f"{spec.name}: unsupported catalogue, units or reference ranges"
            )
    checkpoint()
    indexes = {
        spec.name.removeprefix("health_"): {r[spec.primary_key[0]]: r for r in tables[spec.name]}
        for spec in m.TABLES
    }

    def group(name, key):
        result = defaultdict(list)
        for row in tables["health_" + name]:
            result[row[key]].append(row)
        return result

    people = {p["party_id"]: p for p in tables["core_person"]}
    locations = {p["location_id"]: p for p in tables["core_location"]}
    patient_people = {p["person_party_id"] for p in indexes["patient"].values()}
    clinician_people = {c["person_party_id"] for c in indexes["clinician"].values()}
    require(
        not patient_people & clinician_people,
        "scenario requires disjoint patient and clinician people",
    )
    for role, minimum_age in (("patient", 18), ("clinician", 25)):
        for row in indexes[role].values():
            birth = people[row["person_party_id"]]["birth_on"]
            require(birth is not None, f"{role}: known synthetic birth date required")
            if birth:
                require(
                    _age(date.fromisoformat(birth), date.fromisoformat(row["registered_on"]))
                    >= minimum_age,
                    f"{role}: age at registration",
                )

    appointments = indexes["appointment"]
    encounters_by_appointment = group("encounter", "appointment_id")
    for row in appointments.values():
        start, end = _instant(row["starts_at"]), _instant(row["ends_at"])
        require(end - start == timedelta(minutes=30), "appointment duration must be 30 minutes")
        expected_count = 1 if row["appointment_status"] == "completed" else 0
        require(
            len(encounters_by_appointment[row["appointment_id"]]) == expected_count,
            "appointment status/encounter mismatch",
        )
        if row["appointment_status"] in {"completed", "no_show"}:
            require(end < cutoff, "completed/no-show appointment cannot be in future")
        if row["appointment_status"] == "scheduled":
            require(start >= cutoff, "scheduled appointment must be after simulated date")
        for role in ("patient", "clinician"):
            require(
                indexes[role][row[role + "_id"]]["registered_on"] <= start.date().isoformat(),
                f"appointment precedes {role} registration",
            )
        facility = indexes["facility"][row["facility_id"]]
        location = locations[facility["location_id"]]
        local = start.astimezone(ZoneInfo(location["time_zone_name"]))
        require(
            local.weekday() < 5
            and 9 <= local.hour < 12
            and local.minute in {0, 30}
            and local.second == 0,
            "appointment outside local clinic slots",
        )
    for role in ("patient_id", "clinician_id"):
        for sequence in group("appointment", role).values():
            ordered = sorted(sequence, key=lambda r: r["starts_at"])
            for previous, following in zip(ordered, ordered[1:], strict=False):
                require(
                    previous["ends_at"] <= following["starts_at"],
                    f"overlapping {role} appointments",
                )
    checkpoint()
    diagnoses = group("diagnosis", "encounter_id")
    procedures = group("procedure", "encounter_id")
    measurements = group("measurement", "encounter_id")
    prescriptions = group("prescription", "encounter_id")
    administrations = group("administration", "encounter_id")
    orders = group("lab_order", "encounter_id")
    results = group("lab_result", "lab_order_id")
    reports = group("report", "encounter_id")
    patient_encounters = group("encounter", "patient_id")
    for patient_id, history in patient_encounters.items():
        ordered = sorted(history, key=lambda r: r["started_at"])
        require(
            len(ordered) <= 2
            and [r["visit_kind"] for r in ordered] == ["initial", "review"][: len(ordered)],
            "patient history must be initial then optional review",
        )
        first = ordered[0]
        for row in ordered:
            require(
                row["scenario_code"] == indexes["patient"][patient_id]["scenario_code"],
                "encounter/patient scenario mismatch",
            )
            require(
                (row["clinician_id"], row["facility_id"])
                == (first["clinician_id"], first["facility_id"]),
                "review must retain clinician and facility",
            )
        if len(ordered) == 2:
            elapsed = (
                _instant(ordered[1]["started_at"]) - _instant(first["started_at"])
            ).total_seconds() / 86400
            # UTC daylight-saving changes can move the local-day interval by one hour.
            required = FOLLOWUP_DAYS[first["scenario_code"]]
            require(
                required - 1 <= elapsed <= required + 30, "review timing outside scenario window"
            )
    checkpoint()
    for encounter in indexes["encounter"].values():
        eid, pid = encounter["encounter_id"], encounter["patient_id"]
        scenario, review = encounter["scenario_code"], encounter["visit_kind"] == "review"
        start, end = encounter["started_at"], encounter["ended_at"]
        appointment = appointments[encounter["appointment_id"]]
        require(
            appointment["starts_at"] <= start < end <= appointment["ends_at"],
            "encounter outside appointment interval",
        )
        require(
            len(diagnoses[eid]) == 1 and len(reports[eid]) == 1,
            "encounter requires one diagnosis/reason and final report",
        )
        require(
            {r["procedure_code"] for r in procedures[eid]} == PROCEDURES[scenario],
            "scenario procedure coverage",
        )
        measured = {r["observation_code"]: r["value_scaled"] for r in measurements[eid]}
        require(set(measured) == set(indexes["observation_type"]), "measurement coverage")
        checkpoint()
        diagnosis = diagnoses[eid][0]
        report = reports[eid][0]
        require(diagnosis["condition_code"] == CONDITIONS[scenario], "diagnosis/scenario mismatch")
        require(diagnosis["onset_on"] <= start[:10], "diagnosis onset after encounter")
        birth = date.fromisoformat(people[indexes["patient"][pid]["person_party_id"]]["birth_on"])
        require(
            _age(birth, date.fromisoformat(diagnosis["onset_on"])) >= 18,
            "scenario requires adult at condition onset",
        )
        if diagnosis["resolved_on"]:
            require(
                diagnosis["onset_on"] <= diagnosis["resolved_on"] <= end[:10],
                "diagnosis resolution timeline",
            )
        require(
            (diagnosis["laterality_code"] in {"left", "right"}) == (scenario == "ankle_sprain"),
            "diagnosis laterality",
        )
        if scenario != "ankle_sprain":
            require(diagnosis["resolved_on"] is None, "unexpected resolved condition")
        else:
            require(
                (diagnosis["resolved_on"] is not None) == review, "sprain must resolve at review"
            )
        if scenario in {"hypertension", "diabetes"}:
            require(
                diagnosis["onset_on"] < start[:10],
                "chronic condition must be established before visit",
            )
        history = sorted(patient_encounters[pid], key=lambda r: r["started_at"])
        if review:
            first_id = history[0]["encounter_id"]
            first_diagnosis = diagnoses[first_id][0]
            require(
                diagnosis["laterality_code"] == first_diagnosis["laterality_code"],
                "review changes injury side",
            )
            if scenario != "wellness":
                require(
                    diagnosis["onset_on"] == first_diagnosis["onset_on"],
                    "review changes condition onset",
                )
            first_measured = {
                r["observation_code"]: r["value_scaled"] for r in measurements[first_id]
            }
            require(
                measured["height"] == first_measured["height"],
                "adult height changes between visits",
            )
        for row in procedures[eid]:
            require(start <= row["performed_at"] <= end, "procedure outside encounter")
            require(
                row["laterality_code"] == diagnosis["laterality_code"],
                "procedure/diagnosis laterality mismatch",
            )
        for row in measurements[eid]:
            definition = indexes["observation_type"][row["observation_code"]]
            require(
                definition["minimum_scaled"] <= row["value_scaled"] <= definition["maximum_scaled"],
                "measurement out of scenario bounds",
            )
            require(start <= row["measured_at"] <= end, "measurement outside encounter")
        require(
            measured["systolic_bp"] > measured["diastolic_bp"], "blood pressure component order"
        )
        require(
            measured["height"] > 0
            and measured["bmi"] == bmi_scaled(measured["height"], measured["weight"]),
            "BMI/height/weight mismatch",
        )
        expected_pain = range(3, 6) if scenario == "ankle_sprain" and not review else (0,)
        require(measured["pain"] in expected_pain, "pain contradicts scenario/recovery")
        require(
            measured["oxygen_saturation"] >= 97 and 363 <= measured["temperature"] <= 372,
            "scenario requires stable oxygenation and temperature",
        )
        if scenario == "hypertension":
            require(
                120 <= measured["systolic_bp"] <= 140 and 65 <= measured["diastolic_bp"] <= 90,
                "hypertension review outside bounded stable scenario",
            )
        lab_results = []
        require(
            len(orders[eid]) == (1 if scenario == "diabetes" else 0),
            "scenario laboratory order coverage",
        )
        for order in orders[eid]:
            require(
                start <= order["ordered_at"] <= order["specimen_collected_at"] <= end,
                "laboratory order/specimen timeline",
            )
            collected = [
                p["performed_at"]
                for p in procedures[eid]
                if p["procedure_code"] == "AH-VENEPUNCTURE"
            ]
            require(collected == [order["specimen_collected_at"]], "venepuncture/specimen mismatch")
            lab_results = results[order["lab_order_id"]]
            require(
                {r["test_code"] for r in lab_results} == {"AH-HBA1C", "AH-EGFR"},
                "diabetes laboratory result coverage",
            )
            for result in lab_results:
                test = indexes["lab_test"][result["test_code"]]
                require(
                    order["specimen_collected_at"] <= result["resulted_at"] <= report["signed_at"],
                    "result before collection or after signed report",
                )
                require(
                    result["abnormal_flag"]
                    == result_flag(
                        result["value_scaled"],
                        test["reference_low_scaled"],
                        test["reference_high_scaled"],
                    ),
                    "laboratory flag/reference mismatch",
                )
                if result["test_code"] == "AH-HBA1C":
                    require(
                        60 <= result["value_scaled"] <= 85,
                        "A1c outside established diabetes scenario",
                    )
                else:
                    require(
                        90 <= result["value_scaled"] <= 120,
                        "scenario excludes significant renal impairment",
                    )
        expected_rx = 1 if scenario in REGIMENS and not review else 0
        require(len(prescriptions[eid]) == expected_rx, "scenario prescription coverage")
        checkpoint()
        for prescription in prescriptions[eid]:
            regimen = REGIMENS[scenario]
            keys = (
                "medication_code",
                "dose_mg",
                "minimum_interval_hours",
                "maximum_doses_per_day",
                "is_as_needed",
                "prescription_intent",
                "instructions",
            )
            require(
                tuple(prescription[k] for k in keys) == regimen,
                "prescription drug/dose/interval/instructions contradict scenario",
            )
            require(
                start <= prescription["issued_at"] <= report["signed_at"],
                "prescription issue timeline",
            )
            require(
                prescription["starts_on"] == prescription["issued_at"][:10],
                "prescription start/issue date mismatch",
            )
            if scenario == "diabetes":
                require(
                    all(r["resulted_at"] <= prescription["issued_at"] for r in lab_results),
                    "renewal precedes renal/laboratory review",
                )
            if scenario == "ankle_sprain":
                require(
                    prescription["ends_on"]
                    == (
                        date.fromisoformat(prescription["starts_on"]) + timedelta(days=3)
                    ).isoformat(),
                    "short course must have three-day exclusive end",
                )
            else:
                require(prescription["ends_on"] is None, "established regimen unexpectedly ended")
            require(
                prescription["minimum_interval_hours"] * prescription["maximum_doses_per_day"]
                <= 24,
                "prescription interval/daily limit conflict",
            )
        require(
            len(administrations[eid]) == (1 if scenario == "ankle_sprain" and not review else 0),
            "scenario administration coverage",
        )
        checkpoint()
        for row in administrations[eid]:
            prescription = indexes["prescription"][row["prescription_id"]]
            medication = indexes["medication"][row["medication_code"]]
            require(
                prescription["issued_at"] <= row["administered_at"] <= end,
                "administration before prescription or outside encounter",
            )
            require(
                row["dose_mg"] == prescription["dose_mg"]
                and row["route_code"] == medication["route_code"],
                "administration dose/route mismatch",
            )
            require(
                prescription["starts_on"] <= row["administered_at"][:10]
                and (
                    prescription["ends_on"] is None
                    or row["administered_at"][:10] < prescription["ends_on"]
                ),
                "administration outside prescription interval",
            )
        require(report["signed_at"] >= end, "report signed before encounter closed")
        expected_text = render_report(
            encounter, diagnosis, measured, lab_results, prescriptions[eid], administrations[eid]
        )
        require(
            report["report_text"] == expected_text,
            "report text contradicts structured clinical facts",
        )
    checkpoint()
    # Check medication continuity without treating a prescription as evidence of a dose.
    for pid, sequence in patient_encounters.items():
        if indexes["patient"][pid]["scenario_code"] not in {"hypertension", "diabetes"}:
            continue
        all_rx = [r for e in sequence for r in prescriptions[e["encounter_id"]]]
        for encounter in sequence:
            if encounter["visit_kind"] == "review":
                require(
                    sum(
                        r["starts_on"] <= encounter["started_at"][:10]
                        and (r["ends_on"] is None or encounter["started_at"][:10] < r["ends_on"])
                        for r in all_rx
                    )
                    == 1,
                    "chronic review lacks one continuing regimen",
                )
    for sequence in group("prescription", "patient_id").values():
        for code in {r["medication_code"] for r in sequence}:
            ordered = sorted(
                (r for r in sequence if r["medication_code"] == code), key=lambda r: r["starts_on"]
            )
            for previous, following in zip(ordered, ordered[1:], strict=False):
                require(
                    previous["ends_on"] is not None
                    and previous["ends_on"] <= following["starts_on"],
                    "overlapping prescriptions",
                )
    for sequence in group("administration", "prescription_id").values():
        prescription = indexes["prescription"][sequence[0]["prescription_id"]]
        ordered = sorted(sequence, key=lambda r: r["administered_at"])
        for previous, following in zip(ordered, ordered[1:], strict=False):
            require(
                _instant(following["administered_at"]) - _instant(previous["administered_at"])
                >= timedelta(hours=prescription["minimum_interval_hours"]),
                "administrations too close together",
            )
        require(
            all(
                n <= prescription["maximum_doses_per_day"]
                for n in Counter(r["administered_at"][:10] for r in sequence).values()
            ),
            "administration daily dose limit",
        )
    checkpoint()


def validate_health_source(snapshot):
    modules = json.loads(snapshot.modules_json)
    module = modules["health"]
    if (
        canonical_json(modules) != snapshot.modules_json
        or set(module) != {"schema_version", "config", "schema_sha256", "fixture_sha256"}
        or module["schema_version"] != "0.1.0"
        or module["schema_sha256"] != sha256(resource_text("schema", "health.sql").encode())
        or module["fixture_sha256"] != sha256(resource_text("reference", "health.json").encode())
    ):
        raise ValidationError(["invalid or incompatible Health module metadata"])
    config = HealthConfig(**module["config"])
    core = config_from_json(snapshot.config_json)
    config.validate_core(core)
    rows = snapshot.row_maps()
    validate_health_rows(rows, core.as_of_date)
    for entity in ("patient", "clinician", "facility", "encounter", "appointment"):
        plural = "facilities" if entity == "facility" else entity + "s"
        if len(rows[f"health_{entity}"]) != getattr(config, plural):
            raise ValidationError([f"health_{entity}: count differs from source configuration"])
