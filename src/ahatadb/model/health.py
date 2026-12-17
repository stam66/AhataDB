"""Backend-independent synthetic outpatient records and relational keys."""

from dataclasses import dataclass

from ahatadb.model.core import TableSpec


@dataclass(frozen=True, slots=True)
class Patient:
    patient_id: int
    person_party_id: int
    patient_code: str
    registered_on: str
    scenario_code: str
    allergy_status: str


@dataclass(frozen=True, slots=True)
class Clinician:
    clinician_id: int
    person_party_id: int
    clinician_code: str
    specialty: str
    registered_on: str


@dataclass(frozen=True, slots=True)
class Facility:
    facility_id: int
    location_id: int
    facility_code: str


@dataclass(frozen=True, slots=True)
class ConditionType:
    condition_code: str
    condition_name: str
    is_chronic: int


@dataclass(frozen=True, slots=True)
class ProcedureType:
    procedure_code: str
    procedure_name: str


@dataclass(frozen=True, slots=True)
class Medication:
    medication_code: str
    generic_name: str
    strength_mg: int
    route_code: str


@dataclass(frozen=True, slots=True)
class ObservationType:
    observation_code: str
    observation_name: str
    unit_code: str
    decimal_places: int
    minimum_scaled: int
    maximum_scaled: int


@dataclass(frozen=True, slots=True)
class LabTest:
    test_code: str
    test_name: str
    unit_code: str
    decimal_places: int
    reference_low_scaled: int | None
    reference_high_scaled: int | None


@dataclass(frozen=True, slots=True)
class Appointment:
    appointment_id: int
    patient_id: int
    clinician_id: int
    facility_id: int
    starts_at: str
    ends_at: str
    appointment_status: str


@dataclass(frozen=True, slots=True)
class Encounter:
    encounter_id: int
    appointment_id: int
    patient_id: int
    clinician_id: int
    facility_id: int
    scenario_code: str
    visit_kind: str
    started_at: str
    ended_at: str


@dataclass(frozen=True, slots=True)
class Diagnosis:
    diagnosis_id: int
    encounter_id: int
    condition_code: str
    onset_on: str
    resolved_on: str | None
    laterality_code: str


@dataclass(frozen=True, slots=True)
class Procedure:
    procedure_id: int
    encounter_id: int
    procedure_code: str
    performed_at: str
    laterality_code: str


@dataclass(frozen=True, slots=True)
class Prescription:
    prescription_id: int
    encounter_id: int
    patient_id: int
    medication_code: str
    prescription_intent: str
    issued_at: str
    starts_on: str
    ends_on: str | None
    dose_mg: int
    minimum_interval_hours: int
    maximum_doses_per_day: int
    is_as_needed: int
    instructions: str


@dataclass(frozen=True, slots=True)
class Administration:
    administration_id: int
    encounter_id: int
    patient_id: int
    prescription_id: int
    medication_code: str
    administered_at: str
    dose_mg: int
    route_code: str


@dataclass(frozen=True, slots=True)
class LabOrder:
    lab_order_id: int
    encounter_id: int
    patient_id: int
    ordered_at: str
    specimen_collected_at: str


@dataclass(frozen=True, slots=True)
class LabResult:
    lab_result_id: int
    lab_order_id: int
    test_code: str
    resulted_at: str
    value_scaled: int
    abnormal_flag: str


@dataclass(frozen=True, slots=True)
class Measurement:
    measurement_id: int
    encounter_id: int
    observation_code: str
    measured_at: str
    value_scaled: int


@dataclass(frozen=True, slots=True)
class Report:
    report_id: int
    encounter_id: int
    author_clinician_id: int
    signed_at: str
    report_status: str
    report_text: str


TABLES = tuple(
    TableSpec("health_" + name, record, (key,))
    for name, record, key in (
        ("patient", Patient, "patient_id"),
        ("clinician", Clinician, "clinician_id"),
        ("facility", Facility, "facility_id"),
        ("condition_type", ConditionType, "condition_code"),
        ("procedure_type", ProcedureType, "procedure_code"),
        ("medication", Medication, "medication_code"),
        ("observation_type", ObservationType, "observation_code"),
        ("lab_test", LabTest, "test_code"),
        ("appointment", Appointment, "appointment_id"),
        ("encounter", Encounter, "encounter_id"),
        ("diagnosis", Diagnosis, "diagnosis_id"),
        ("procedure", Procedure, "procedure_id"),
        ("prescription", Prescription, "prescription_id"),
        ("administration", Administration, "administration_id"),
        ("lab_order", LabOrder, "lab_order_id"),
        ("lab_result", LabResult, "lab_result_id"),
        ("measurement", Measurement, "measurement_id"),
        ("report", Report, "report_id"),
    )
)

SCENARIOS = ("wellness", "hypertension", "diabetes", "ankle_sprain")
UNIQUE_KEYS = {
    "health_patient": (("person_party_id",), ("patient_code",)),
    "health_clinician": (("person_party_id",), ("clinician_code",)),
    "health_facility": (("location_id",), ("facility_code",)),
    "health_appointment": (("appointment_id", "patient_id", "clinician_id", "facility_id"),),
    "health_encounter": (
        ("appointment_id",),
        ("encounter_id", "patient_id"),
        ("encounter_id", "clinician_id"),
    ),
    "health_diagnosis": (("encounter_id", "condition_code"),),
    "health_procedure": (("encounter_id", "procedure_code"),),
    "health_prescription": (("prescription_id", "encounter_id", "patient_id", "medication_code"),),
    "health_lab_order": (("encounter_id",),),
    "health_lab_result": (("lab_order_id", "test_code"),),
    "health_measurement": (("encounter_id", "observation_code"),),
    "health_report": (("encounter_id",),),
}
FOREIGN_KEYS = (
    ("health_patient", ("person_party_id",), "core_person", ("party_id",)),
    ("health_clinician", ("person_party_id",), "core_person", ("party_id",)),
    ("health_facility", ("location_id",), "core_location", ("location_id",)),
    ("health_appointment", ("patient_id",), "health_patient", ("patient_id",)),
    ("health_appointment", ("clinician_id",), "health_clinician", ("clinician_id",)),
    ("health_appointment", ("facility_id",), "health_facility", ("facility_id",)),
    (
        "health_encounter",
        ("appointment_id", "patient_id", "clinician_id", "facility_id"),
        "health_appointment",
        ("appointment_id", "patient_id", "clinician_id", "facility_id"),
    ),
    ("health_diagnosis", ("encounter_id",), "health_encounter", ("encounter_id",)),
    ("health_diagnosis", ("condition_code",), "health_condition_type", ("condition_code",)),
    ("health_procedure", ("encounter_id",), "health_encounter", ("encounter_id",)),
    ("health_procedure", ("procedure_code",), "health_procedure_type", ("procedure_code",)),
    (
        "health_prescription",
        ("encounter_id", "patient_id"),
        "health_encounter",
        ("encounter_id", "patient_id"),
    ),
    ("health_prescription", ("medication_code",), "health_medication", ("medication_code",)),
    (
        "health_administration",
        ("prescription_id", "encounter_id", "patient_id", "medication_code"),
        "health_prescription",
        ("prescription_id", "encounter_id", "patient_id", "medication_code"),
    ),
    (
        "health_lab_order",
        ("encounter_id", "patient_id"),
        "health_encounter",
        ("encounter_id", "patient_id"),
    ),
    ("health_lab_result", ("lab_order_id",), "health_lab_order", ("lab_order_id",)),
    ("health_lab_result", ("test_code",), "health_lab_test", ("test_code",)),
    ("health_measurement", ("encounter_id",), "health_encounter", ("encounter_id",)),
    ("health_measurement", ("observation_code",), "health_observation_type", ("observation_code",)),
    (
        "health_report",
        ("encounter_id", "author_clinician_id"),
        "health_encounter",
        ("encounter_id", "clinician_id"),
    ),
)
