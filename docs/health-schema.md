# Ahata Health schema and scenario rules

Health schema **0.1.0** extends Core **0.2.0** with 18 STRICT tables, three views and explicit clinical records. The SQLite format remains 2. No Retail or Media object is required. Every person is synthetic, and all clinical codes beginning `AH-` are original local Ahata codes, with no claim of ICD, SNOMED CT, LOINC or other terminology conformance. Generic medicine names are factual labels; proprietary example datasets and terminology catalogues are not imported.

## Scope and limits

This initial generator represents uncomplicated adult outpatient scenarios. It excludes pregnancy, significant renal/hepatic disease, interacting medicines, known drug allergies, emergencies, paediatrics and complex comorbidities. Those exclusions define this fixture's scope rather than a clinical screening algorithm. Patients and clinicians are disjoint Core person samples; clinicians need not be employees. Names, locale, address and nationality do not determine clinical attributes. Clinician codes are fictional internal identifiers, not professional registration numbers.

The dataset is deliberately balanced between four scenarios and is not representative of population prevalence or treatment outcomes. Internal software checks establish the rules below; no independent clinician review or clinical validation has been performed. This dataset is for software development and education, not diagnosis, prescribing, clinical decisions or model efficacy evaluation.

## Tables

All surrogate IDs are positive integers. Natural codes remain separate; required strings are nonblank. See `schema/health.sql` for the complete columns and constraints and `src/ahatadb/model/health.py` for backend-independent typed records.

| Table | Purpose and principal relationships |
| --- | --- |
| `health_patient` | Unique Core person role, fictional patient code, registration date, scenario assignment and explicit `none_known` drug allergy status |
| `health_clinician` | Unique Core person role, fictional clinician code, `primary_care` specialty and registration date |
| `health_facility` | Unique Core location role; the location supplies organisation, address and IANA time zone |
| `health_condition_type` | Original local reasons/conditions; the preventive-care reason is not a disease |
| `health_procedure_type` | Original examination/review and venepuncture catalogue |
| `health_medication` | Generic medicine, tablet strength in mg and oral route |
| `health_observation_type` | Measurement name, explicit unit, decimal places and supported scaled bounds |
| `health_lab_test` | Test name, unit, decimal places and illustrative laboratory reference bounds |
| `health_appointment` | Patient, clinician, facility, half-open UTC interval and completed/cancelled/no-show/scheduled status |
| `health_encounter` | One completed appointment; composite FK preserves its patient, clinician and facility; initial/review visit and actual start/end |
| `health_diagnosis` | One reason/condition per encounter with onset, optional resolution and laterality |
| `health_procedure` | Procedure performed during an encounter, timestamp and laterality |
| `health_prescription` | Medication order, encounter/patient, renewal or short course, dose, minimum interval, daily limit, PRN flag and instructions |
| `health_administration` | Actual clinic dose; composite FK binds prescription, encounter, patient and medicine; dose, route and timestamp |
| `health_lab_order` | Encounter/patient, order time and specimen collection time |
| `health_lab_result` | One result per order/test, result time, scaled value and computed low/normal/high flag |
| `health_measurement` | One observation per encounter/type with timestamp and scaled value |
| `health_report` | One final synthetic text report per encounter, author bound to its clinician and signature time |

Prescriptions do not imply dispensing, adherence or administration. Only administration rows assert an observed dose. An open prescription end means no end is recorded; it does not describe a lifetime supply. Starts are inclusive and prescription ends exclusive. Diagnosis resolution is the recorded resolution date, inclusive, and may be absent in the earlier visit even when resolution is documented at review. Initial chronic diagnoses describe already-established disease, not a diagnosis inferred from one measurement.

## Scenario rules

Each patient has at most an initial encounter and one review. A source with fewer encounters may contain patients without a visit. The appointment count includes completed encounters plus unattended/future bookings; those bookings have no encounter or clinical child rows.

| Scenario | Initial episode | Review |
| --- | --- | --- |
| Preventive care | Original preventive reason, routine history/examination, stable observations; no medicine or laboratory order | Annual preventive visit, nominally 365 days later |
| Established hypertension | Prior onset, stable illustrative BP, medication review and renewal of established amlodipine 5 mg once daily | Nominally 180 days later; continuing recorded regimen, no duplicate prescription |
| Established type 2 diabetes | Prior onset, treatment review, venepuncture, A1c and reported eGFR; established immediate-release metformin 500 mg twice daily with meals renewed after results are reviewed | Nominally 180 days later; repeat laboratory review and continuing regimen |
| Minor lateral ankle sprain | Side-specific injury, weight-bearing and reassuring examination recorded in authored report, pain 3–5/10; paracetamol 500 mg orally PRN at least six hours apart, maximum four doses/24 h for three days including the single clinic dose | Nominally 14 days later; same injury side/onset, pain 0 and resolution documented; no new medicine or administration |

Clinic availability can move reviews forward by up to 30 days; DST can change UTC elapsed hours. Visits occupy six 30-minute weekday slots starting at 09:00 through 11:30 in the facility's local time. Patient and clinician bookings cannot overlap. Cancelled slots are retained and not reused by this initial generator. Registration precedes care; patients are adults at registration and condition onset, and clinicians are at least 25 at registration. Generation uses a stronger patient age buffer at history start to accommodate established conditions.

Encounters and physical measurements occur within their completed appointment. Diabetes orders and specimens occur during the visit; results arrive the following day, and the final report is signed after review. The initial metformin renewal follows those results. Other reports may be signed after the encounter closes. All clinical events occur on or before the explicit simulated date. Future scheduled appointments are allowed. No event uses the host clock.

## Exact quantities and reports

`value_scaled / 10**decimal_places` gives a measurement's value in its catalogue unit. Height is tenths of cm; weight tenths of kg; BMI hundredths of kg/m²; temperature tenths of Celsius. BP uses mmHg; pulse/respiration `/min`; saturation `%`; pain `score/10`. BMI is derived with Decimal and round-half-up, never generated independently. Stable scenario bounds and BP component ordering are validated. Weight is at least 50 kg within this fixture.

A1c uses tenths of a percent. Its illustrative lab interval is 4.0–5.6%; these established-diabetes scenarios include above-reference results, without equating a flag to a diagnostic decision or universal treatment target. Reported eGFR uses integer mL/min/1.73m² with a lower reference of 90 and no upper bound. Generated values 95–115 represent preserved renal function within the scenario; eGFR is not calculated from invented creatinine, sex or ancestry. These limited tests do not establish or exclude kidney disease generally. Lab intervals are explicit project fixtures, not universal or age-adjusted normal ranges.

Each report is rendered from structured facts with a synthetic notice. Units, measurements, condition, onset, side, resolution, results, flags, prescriptions and actual administrations must agree with its rows. Unchanged generic report text cannot hide a contradictory row edit. The supported validator rejects unsupported catalogue extensions; adding scenarios or terminology requires a versioned rule/catalogue change, not arbitrary SQL edits.

## Enforcement boundaries

SQLite enforces STRICT types, required values, local ranges/enums, uniqueness, references, composite patient/clinician/medicine relationships, immutable primary keys and direct interval ordering. Insert/update triggers prevent an encounter referencing an unattended appointment and prevent demoting an appointment with an encounter. All child FKs have a usable leading index or declared unique key; scheduling and patient-history indexes support typical queries.

The source validator and database validator check real calendar dates, UTC canonical form, age, registration, local scheduling, overlaps, completeness/status, onset/recovery, laterality, units/scales, BMI, lab sequencing/flags, medication indications/regimens/coverage and factual report agreement. These are cross-row checks, not guarantees supplied by SQLite alone. `validate --no-digest-check` continues these semantic checks after deliberate edits; default validation also binds counts and logical hashes to the source.

The views are `vw_health_encounter_summary` (one row per encounter), `vw_health_lab_result` (units/scales/reference bounds and a display numeric value) and `vw_health_active_prescription` (as of `meta_build.as_of_date`). Scaled integers remain authoritative; the display value may be floating-point. Example queries are in `health-examples.sql`.

## Clinical reference review

References were read on 17 December 2026 to bound the authored fixtures. No source patient records, complete label text or proprietary terminology lists were copied. Exact examples are project choices, not recommended treatment plans.

- [NIDDK: A1c test](https://www.niddk.nih.gov/health-information/diagnostic-tests/a1c-test/) supports distinguishing laboratory A1c results from diagnosis, including the below-5.7% normal threshold and need for diagnostic confirmation. Established disease is part of the scenario history.
- [DailyMed: amlodipine label](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=5a0b3dd4-91f5-4173-a992-e91b1cac6a18) gives an adult 5 mg once-daily starting regimen. The fixture represents renewal, not a dosing engine. [NHS amlodipine](https://www.nhs.uk/medicines/amlodipine/) supports once-daily, often long-term use for hypertension.
- [DailyMed: immediate-release metformin label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=902d1bc4-3f1f-4a1a-86d7-cf98c56a3684) supports the 500 mg twice-daily meal-linked example and renal-function precautions. The fixture excludes impairment and uses an established regimen. [NHS metformin](https://www.nhs.uk/medicines/metformin/) supports treatment context and administration with food.
- [NHS paracetamol](https://www.nhs.uk/medicines/paracetamol-for-adults/) supports adult 500 mg tablets, spacing doses and bounded short use. The fixture's six-hour interval and maximum 2 g/day are conservative authored choices and include the recorded clinic dose.
- [National Kidney Foundation: eGFR](https://www.kidney.org/kidney-topics/estimated-glomerular-filtration-rate-egfr) supports the illustrative preserved-function range while explaining age and interpretation limits. A result alone is not a complete kidney assessment.
- [NHS sprains and strains](https://www.nhs.uk/conditions/sprains-and-strains/) supports a mild injury/recovery example; the authored two-week recovery is specific to these scenarios, not a prediction for every sprain.
