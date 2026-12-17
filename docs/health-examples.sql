-- Read-only examples for AhataHealth.sqlite. Every clinical record is synthetic.
SELECT patient_code, patient_name, clinician_name, scenario_code, visit_kind, started_at
FROM vw_health_encounter_summary ORDER BY patient_id, started_at LIMIT 12;

-- Scaled integers remain authoritative; numeric_value is a display convenience.
SELECT patient_id, test_name, numeric_value, unit_code, abnormal_flag, resulted_at
FROM vw_health_lab_result ORDER BY patient_id, resulted_at LIMIT 12;

-- As of meta_build.as_of_date, not today's wall-clock date.
SELECT patient_id, generic_name, dose_mg, minimum_interval_hours, maximum_doses_per_day
FROM vw_health_active_prescription ORDER BY patient_id LIMIT 12;

-- Prescribing is distinct from administration.
SELECT e.scenario_code, count(*) AS administration_count
FROM health_administration a JOIN health_encounter e USING (encounter_id)
GROUP BY e.scenario_code;

SELECT report_text FROM health_report WHERE encounter_id = 3;
