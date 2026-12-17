-- Ahata Health 0.1.0: bounded, wholly synthetic adult outpatient records.
-- Requires Core 0.2.0. Dates/instants and clinical cross-row rules also require validation.

CREATE TABLE health_patient (
    patient_id INTEGER NOT NULL CHECK (patient_id > 0),
    person_party_id INTEGER NOT NULL CHECK (person_party_id > 0),
    patient_code TEXT NOT NULL CHECK (length(trim(patient_code)) > 0),
    registered_on TEXT NOT NULL CHECK (length(trim(registered_on)) > 0 AND registered_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    scenario_code TEXT NOT NULL CHECK (length(trim(scenario_code)) > 0 AND scenario_code IN ('wellness','hypertension','diabetes','ankle_sprain')),
    allergy_status TEXT NOT NULL CHECK (length(trim(allergy_status)) > 0 AND allergy_status = 'none_known'),
    PRIMARY KEY (patient_id),
    UNIQUE (person_party_id),
    UNIQUE (patient_code),
    FOREIGN KEY (person_party_id) REFERENCES core_person(party_id) ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER trg_health_patient_key_update BEFORE UPDATE ON health_patient
WHEN NEW.patient_id IS NOT OLD.patient_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_clinician (
    clinician_id INTEGER NOT NULL CHECK (clinician_id > 0),
    person_party_id INTEGER NOT NULL CHECK (person_party_id > 0),
    clinician_code TEXT NOT NULL CHECK (length(trim(clinician_code)) > 0),
    specialty TEXT NOT NULL CHECK (length(trim(specialty)) > 0 AND specialty = 'primary_care'),
    registered_on TEXT NOT NULL CHECK (length(trim(registered_on)) > 0 AND registered_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    PRIMARY KEY (clinician_id),
    UNIQUE (person_party_id),
    UNIQUE (clinician_code),
    FOREIGN KEY (person_party_id) REFERENCES core_person(party_id) ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER trg_health_clinician_key_update BEFORE UPDATE ON health_clinician
WHEN NEW.clinician_id IS NOT OLD.clinician_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_facility (
    facility_id INTEGER NOT NULL CHECK (facility_id > 0),
    location_id INTEGER NOT NULL CHECK (location_id > 0),
    facility_code TEXT NOT NULL CHECK (length(trim(facility_code)) > 0),
    PRIMARY KEY (facility_id),
    UNIQUE (location_id),
    UNIQUE (facility_code),
    FOREIGN KEY (location_id) REFERENCES core_location(location_id) ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER trg_health_facility_key_update BEFORE UPDATE ON health_facility
WHEN NEW.facility_id IS NOT OLD.facility_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_condition_type (
    condition_code TEXT NOT NULL CHECK (length(trim(condition_code)) > 0),
    condition_name TEXT NOT NULL CHECK (length(trim(condition_name)) > 0),
    is_chronic INTEGER NOT NULL CHECK (is_chronic IN (0, 1)),
    PRIMARY KEY (condition_code)
) STRICT;

CREATE TRIGGER trg_health_condition_type_key_update BEFORE UPDATE ON health_condition_type
WHEN NEW.condition_code IS NOT OLD.condition_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_procedure_type (
    procedure_code TEXT NOT NULL CHECK (length(trim(procedure_code)) > 0),
    procedure_name TEXT NOT NULL CHECK (length(trim(procedure_name)) > 0),
    PRIMARY KEY (procedure_code)
) STRICT;

CREATE TRIGGER trg_health_procedure_type_key_update BEFORE UPDATE ON health_procedure_type
WHEN NEW.procedure_code IS NOT OLD.procedure_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_medication (
    medication_code TEXT NOT NULL CHECK (length(trim(medication_code)) > 0),
    generic_name TEXT NOT NULL CHECK (length(trim(generic_name)) > 0),
    strength_mg INTEGER NOT NULL CHECK (strength_mg BETWEEN 1 AND 2000),
    route_code TEXT NOT NULL CHECK (length(trim(route_code)) > 0 AND route_code = 'oral'),
    PRIMARY KEY (medication_code)
) STRICT;

CREATE TRIGGER trg_health_medication_key_update BEFORE UPDATE ON health_medication
WHEN NEW.medication_code IS NOT OLD.medication_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_observation_type (
    observation_code TEXT NOT NULL CHECK (length(trim(observation_code)) > 0),
    observation_name TEXT NOT NULL CHECK (length(trim(observation_name)) > 0),
    unit_code TEXT NOT NULL CHECK (length(trim(unit_code)) > 0),
    decimal_places INTEGER NOT NULL CHECK (decimal_places BETWEEN 0 AND 3),
    minimum_scaled INTEGER NOT NULL,
    maximum_scaled INTEGER NOT NULL,
    PRIMARY KEY (observation_code),
    CHECK (minimum_scaled < maximum_scaled)
) STRICT;

CREATE TRIGGER trg_health_observation_type_key_update BEFORE UPDATE ON health_observation_type
WHEN NEW.observation_code IS NOT OLD.observation_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_lab_test (
    test_code TEXT NOT NULL CHECK (length(trim(test_code)) > 0),
    test_name TEXT NOT NULL CHECK (length(trim(test_name)) > 0),
    unit_code TEXT NOT NULL CHECK (length(trim(unit_code)) > 0),
    decimal_places INTEGER NOT NULL CHECK (decimal_places BETWEEN 0 AND 3),
    reference_low_scaled INTEGER,
    reference_high_scaled INTEGER,
    PRIMARY KEY (test_code),
    CHECK (reference_low_scaled IS NULL OR reference_high_scaled IS NULL OR reference_high_scaled >= reference_low_scaled)
) STRICT;

CREATE TRIGGER trg_health_lab_test_key_update BEFORE UPDATE ON health_lab_test
WHEN NEW.test_code IS NOT OLD.test_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_appointment (
    appointment_id INTEGER NOT NULL CHECK (appointment_id > 0),
    patient_id INTEGER NOT NULL CHECK (patient_id > 0),
    clinician_id INTEGER NOT NULL CHECK (clinician_id > 0),
    facility_id INTEGER NOT NULL CHECK (facility_id > 0),
    starts_at TEXT NOT NULL CHECK (length(trim(starts_at)) > 0 AND starts_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    ends_at TEXT NOT NULL CHECK (length(trim(ends_at)) > 0 AND ends_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    appointment_status TEXT NOT NULL CHECK (length(trim(appointment_status)) > 0 AND appointment_status IN ('completed','cancelled','no_show','scheduled')),
    PRIMARY KEY (appointment_id),
    UNIQUE (appointment_id, patient_id, clinician_id, facility_id),
    FOREIGN KEY (patient_id) REFERENCES health_patient(patient_id) ON DELETE RESTRICT,
    FOREIGN KEY (clinician_id) REFERENCES health_clinician(clinician_id) ON DELETE RESTRICT,
    FOREIGN KEY (facility_id) REFERENCES health_facility(facility_id) ON DELETE RESTRICT,
    CHECK (ends_at > starts_at)
) STRICT;

CREATE INDEX ix_health_appointment_ref1 ON health_appointment(patient_id);

CREATE INDEX ix_health_appointment_ref2 ON health_appointment(clinician_id);

CREATE INDEX ix_health_appointment_ref3 ON health_appointment(facility_id);

CREATE TRIGGER trg_health_appointment_key_update BEFORE UPDATE ON health_appointment
WHEN NEW.appointment_id IS NOT OLD.appointment_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_encounter (
    encounter_id INTEGER NOT NULL CHECK (encounter_id > 0),
    appointment_id INTEGER NOT NULL CHECK (appointment_id > 0),
    patient_id INTEGER NOT NULL CHECK (patient_id > 0),
    clinician_id INTEGER NOT NULL CHECK (clinician_id > 0),
    facility_id INTEGER NOT NULL CHECK (facility_id > 0),
    scenario_code TEXT NOT NULL CHECK (length(trim(scenario_code)) > 0 AND scenario_code IN ('wellness','hypertension','diabetes','ankle_sprain')),
    visit_kind TEXT NOT NULL CHECK (length(trim(visit_kind)) > 0 AND visit_kind IN ('initial','review')),
    started_at TEXT NOT NULL CHECK (length(trim(started_at)) > 0 AND started_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    ended_at TEXT NOT NULL CHECK (length(trim(ended_at)) > 0 AND ended_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    PRIMARY KEY (encounter_id),
    UNIQUE (appointment_id),
    UNIQUE (encounter_id, patient_id),
    UNIQUE (encounter_id, clinician_id),
    FOREIGN KEY (appointment_id, patient_id, clinician_id, facility_id) REFERENCES health_appointment(appointment_id, patient_id, clinician_id, facility_id) ON DELETE RESTRICT,
    CHECK (ended_at > started_at)
) STRICT;

CREATE INDEX ix_health_encounter_ref1 ON health_encounter(appointment_id, patient_id, clinician_id, facility_id);

CREATE TRIGGER trg_health_encounter_key_update BEFORE UPDATE ON health_encounter
WHEN NEW.encounter_id IS NOT OLD.encounter_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_diagnosis (
    diagnosis_id INTEGER NOT NULL CHECK (diagnosis_id > 0),
    encounter_id INTEGER NOT NULL CHECK (encounter_id > 0),
    condition_code TEXT NOT NULL CHECK (length(trim(condition_code)) > 0),
    onset_on TEXT NOT NULL CHECK (length(trim(onset_on)) > 0 AND onset_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    resolved_on TEXT CHECK (length(trim(resolved_on)) > 0 AND resolved_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    laterality_code TEXT NOT NULL CHECK (length(trim(laterality_code)) > 0 AND laterality_code IN ('none','left','right')),
    PRIMARY KEY (diagnosis_id),
    UNIQUE (encounter_id, condition_code),
    FOREIGN KEY (encounter_id) REFERENCES health_encounter(encounter_id) ON DELETE RESTRICT,
    FOREIGN KEY (condition_code) REFERENCES health_condition_type(condition_code) ON DELETE RESTRICT,
    CHECK (resolved_on IS NULL OR resolved_on >= onset_on)
) STRICT;

CREATE INDEX ix_health_diagnosis_ref2 ON health_diagnosis(condition_code);

CREATE TRIGGER trg_health_diagnosis_key_update BEFORE UPDATE ON health_diagnosis
WHEN NEW.diagnosis_id IS NOT OLD.diagnosis_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_procedure (
    procedure_id INTEGER NOT NULL CHECK (procedure_id > 0),
    encounter_id INTEGER NOT NULL CHECK (encounter_id > 0),
    procedure_code TEXT NOT NULL CHECK (length(trim(procedure_code)) > 0),
    performed_at TEXT NOT NULL CHECK (length(trim(performed_at)) > 0 AND performed_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    laterality_code TEXT NOT NULL CHECK (length(trim(laterality_code)) > 0 AND laterality_code IN ('none','left','right')),
    PRIMARY KEY (procedure_id),
    UNIQUE (encounter_id, procedure_code),
    FOREIGN KEY (encounter_id) REFERENCES health_encounter(encounter_id) ON DELETE RESTRICT,
    FOREIGN KEY (procedure_code) REFERENCES health_procedure_type(procedure_code) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_health_procedure_ref2 ON health_procedure(procedure_code);

CREATE TRIGGER trg_health_procedure_key_update BEFORE UPDATE ON health_procedure
WHEN NEW.procedure_id IS NOT OLD.procedure_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_prescription (
    prescription_id INTEGER NOT NULL CHECK (prescription_id > 0),
    encounter_id INTEGER NOT NULL CHECK (encounter_id > 0),
    patient_id INTEGER NOT NULL CHECK (patient_id > 0),
    medication_code TEXT NOT NULL CHECK (length(trim(medication_code)) > 0),
    prescription_intent TEXT NOT NULL CHECK (length(trim(prescription_intent)) > 0 AND prescription_intent IN ('renewal','short_course')),
    issued_at TEXT NOT NULL CHECK (length(trim(issued_at)) > 0 AND issued_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    starts_on TEXT NOT NULL CHECK (length(trim(starts_on)) > 0 AND starts_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    ends_on TEXT CHECK (length(trim(ends_on)) > 0 AND ends_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    dose_mg INTEGER NOT NULL CHECK (dose_mg BETWEEN 1 AND 2000),
    minimum_interval_hours INTEGER NOT NULL CHECK (minimum_interval_hours BETWEEN 1 AND 24),
    maximum_doses_per_day INTEGER NOT NULL CHECK (maximum_doses_per_day BETWEEN 1 AND 24),
    is_as_needed INTEGER NOT NULL CHECK (is_as_needed IN (0, 1)),
    instructions TEXT NOT NULL CHECK (length(trim(instructions)) > 0),
    PRIMARY KEY (prescription_id),
    UNIQUE (prescription_id, encounter_id, patient_id, medication_code),
    FOREIGN KEY (encounter_id, patient_id) REFERENCES health_encounter(encounter_id, patient_id) ON DELETE RESTRICT,
    FOREIGN KEY (medication_code) REFERENCES health_medication(medication_code) ON DELETE RESTRICT,
    CHECK (ends_on IS NULL OR ends_on > starts_on),
    CHECK (minimum_interval_hours * maximum_doses_per_day <= 24)
) STRICT;

CREATE INDEX ix_health_prescription_ref1 ON health_prescription(encounter_id, patient_id);

CREATE INDEX ix_health_prescription_ref2 ON health_prescription(medication_code);

CREATE TRIGGER trg_health_prescription_key_update BEFORE UPDATE ON health_prescription
WHEN NEW.prescription_id IS NOT OLD.prescription_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_administration (
    administration_id INTEGER NOT NULL CHECK (administration_id > 0),
    encounter_id INTEGER NOT NULL CHECK (encounter_id > 0),
    patient_id INTEGER NOT NULL CHECK (patient_id > 0),
    prescription_id INTEGER NOT NULL CHECK (prescription_id > 0),
    medication_code TEXT NOT NULL CHECK (length(trim(medication_code)) > 0),
    administered_at TEXT NOT NULL CHECK (length(trim(administered_at)) > 0 AND administered_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    dose_mg INTEGER NOT NULL CHECK (dose_mg BETWEEN 1 AND 2000),
    route_code TEXT NOT NULL CHECK (length(trim(route_code)) > 0 AND route_code = 'oral'),
    PRIMARY KEY (administration_id),
    FOREIGN KEY (prescription_id, encounter_id, patient_id, medication_code) REFERENCES health_prescription(prescription_id, encounter_id, patient_id, medication_code) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_health_administration_ref1 ON health_administration(prescription_id, encounter_id, patient_id, medication_code);

CREATE TRIGGER trg_health_administration_key_update BEFORE UPDATE ON health_administration
WHEN NEW.administration_id IS NOT OLD.administration_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_lab_order (
    lab_order_id INTEGER NOT NULL CHECK (lab_order_id > 0),
    encounter_id INTEGER NOT NULL CHECK (encounter_id > 0),
    patient_id INTEGER NOT NULL CHECK (patient_id > 0),
    ordered_at TEXT NOT NULL CHECK (length(trim(ordered_at)) > 0 AND ordered_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    specimen_collected_at TEXT NOT NULL CHECK (length(trim(specimen_collected_at)) > 0 AND specimen_collected_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    PRIMARY KEY (lab_order_id),
    UNIQUE (encounter_id),
    FOREIGN KEY (encounter_id, patient_id) REFERENCES health_encounter(encounter_id, patient_id) ON DELETE RESTRICT,
    CHECK (specimen_collected_at >= ordered_at)
) STRICT;

CREATE INDEX ix_health_lab_order_ref1 ON health_lab_order(encounter_id, patient_id);

CREATE TRIGGER trg_health_lab_order_key_update BEFORE UPDATE ON health_lab_order
WHEN NEW.lab_order_id IS NOT OLD.lab_order_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_lab_result (
    lab_result_id INTEGER NOT NULL CHECK (lab_result_id > 0),
    lab_order_id INTEGER NOT NULL CHECK (lab_order_id > 0),
    test_code TEXT NOT NULL CHECK (length(trim(test_code)) > 0),
    resulted_at TEXT NOT NULL CHECK (length(trim(resulted_at)) > 0 AND resulted_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    value_scaled INTEGER NOT NULL CHECK (value_scaled BETWEEN 0 AND 1000000),
    abnormal_flag TEXT NOT NULL CHECK (length(trim(abnormal_flag)) > 0 AND abnormal_flag IN ('low','normal','high')),
    PRIMARY KEY (lab_result_id),
    UNIQUE (lab_order_id, test_code),
    FOREIGN KEY (lab_order_id) REFERENCES health_lab_order(lab_order_id) ON DELETE RESTRICT,
    FOREIGN KEY (test_code) REFERENCES health_lab_test(test_code) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_health_lab_result_ref2 ON health_lab_result(test_code);

CREATE TRIGGER trg_health_lab_result_key_update BEFORE UPDATE ON health_lab_result
WHEN NEW.lab_result_id IS NOT OLD.lab_result_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_measurement (
    measurement_id INTEGER NOT NULL CHECK (measurement_id > 0),
    encounter_id INTEGER NOT NULL CHECK (encounter_id > 0),
    observation_code TEXT NOT NULL CHECK (length(trim(observation_code)) > 0),
    measured_at TEXT NOT NULL CHECK (length(trim(measured_at)) > 0 AND measured_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    value_scaled INTEGER NOT NULL CHECK (value_scaled BETWEEN 0 AND 1000000),
    PRIMARY KEY (measurement_id),
    UNIQUE (encounter_id, observation_code),
    FOREIGN KEY (encounter_id) REFERENCES health_encounter(encounter_id) ON DELETE RESTRICT,
    FOREIGN KEY (observation_code) REFERENCES health_observation_type(observation_code) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_health_measurement_ref2 ON health_measurement(observation_code);

CREATE TRIGGER trg_health_measurement_key_update BEFORE UPDATE ON health_measurement
WHEN NEW.measurement_id IS NOT OLD.measurement_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE health_report (
    report_id INTEGER NOT NULL CHECK (report_id > 0),
    encounter_id INTEGER NOT NULL CHECK (encounter_id > 0),
    author_clinician_id INTEGER NOT NULL CHECK (author_clinician_id > 0),
    signed_at TEXT NOT NULL CHECK (length(trim(signed_at)) > 0 AND signed_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    report_status TEXT NOT NULL CHECK (length(trim(report_status)) > 0 AND report_status = 'final'),
    report_text TEXT NOT NULL CHECK (length(trim(report_text)) > 0),
    PRIMARY KEY (report_id),
    UNIQUE (encounter_id),
    FOREIGN KEY (encounter_id, author_clinician_id) REFERENCES health_encounter(encounter_id, clinician_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_health_report_ref1 ON health_report(encounter_id, author_clinician_id);

CREATE TRIGGER trg_health_report_key_update BEFORE UPDATE ON health_report
WHEN NEW.report_id IS NOT OLD.report_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TRIGGER trg_health_encounter_completed_insert BEFORE INSERT ON health_encounter
WHEN (SELECT appointment_status FROM health_appointment WHERE appointment_id = NEW.appointment_id) IS NOT 'completed'
BEGIN SELECT RAISE(ABORT, 'encounter requires completed appointment'); END;

CREATE TRIGGER trg_health_encounter_completed_update BEFORE UPDATE ON health_encounter
WHEN (SELECT appointment_status FROM health_appointment WHERE appointment_id = NEW.appointment_id) IS NOT 'completed'
BEGIN SELECT RAISE(ABORT, 'encounter requires completed appointment'); END;

CREATE TRIGGER trg_health_appointment_status_update BEFORE UPDATE ON health_appointment
WHEN NEW.appointment_status != 'completed' AND EXISTS (
    SELECT 1 FROM health_encounter WHERE appointment_id = OLD.appointment_id
)
BEGIN SELECT RAISE(ABORT, 'encounter requires completed appointment'); END;

CREATE INDEX ix_health_appointment_clinician_time ON health_appointment(clinician_id, starts_at);
CREATE INDEX ix_health_appointment_patient_time ON health_appointment(patient_id, starts_at);
CREATE INDEX ix_health_encounter_patient ON health_encounter(patient_id, started_at);
CREATE INDEX ix_health_prescription_patient ON health_prescription(patient_id, medication_code, starts_on);

CREATE VIEW vw_health_encounter_summary AS
SELECT e.encounter_id, e.patient_id, p.patient_code, pp.display_name AS patient_name,
       cp.display_name AS clinician_name, e.scenario_code, e.visit_kind, e.started_at,
       (SELECT count(*) FROM health_diagnosis d WHERE d.encounter_id = e.encounter_id) AS diagnosis_count,
       (SELECT count(*) FROM health_lab_order o JOIN health_lab_result r USING (lab_order_id)
        WHERE o.encounter_id = e.encounter_id) AS lab_result_count,
       (SELECT count(*) FROM health_report r WHERE r.encounter_id = e.encounter_id) AS report_count
FROM health_encounter e JOIN health_patient p USING (patient_id)
JOIN core_party pp ON pp.party_id = p.person_party_id
JOIN health_clinician c USING (clinician_id)
JOIN core_party cp ON cp.party_id = c.person_party_id;

CREATE VIEW vw_health_lab_result AS
SELECT o.patient_id, o.encounter_id, r.lab_result_id, t.test_code, t.test_name,
       r.value_scaled, t.decimal_places, t.unit_code,
       r.value_scaled / CASE t.decimal_places WHEN 0 THEN 1.0 WHEN 1 THEN 10.0
           WHEN 2 THEN 100.0 ELSE 1000.0 END AS numeric_value,
       t.reference_low_scaled, t.reference_high_scaled, r.abnormal_flag, r.resulted_at
FROM health_lab_result r JOIN health_lab_order o USING (lab_order_id)
JOIN health_lab_test t USING (test_code);

CREATE VIEW vw_health_active_prescription AS
SELECT r.*, m.generic_name, m.route_code
FROM health_prescription r JOIN health_medication m USING (medication_code)
CROSS JOIN meta_build b
WHERE r.starts_on <= b.as_of_date AND (r.ends_on IS NULL OR b.as_of_date < r.ends_on);
