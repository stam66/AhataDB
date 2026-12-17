"""Exact quantities and factual report rendering for the bounded synthetic scenarios."""

from decimal import ROUND_HALF_UP, Decimal

CONDITIONS = {
    "wellness": "AH-PREVENTIVE",
    "hypertension": "AH-HYPERTENSION",
    "diabetes": "AH-DIABETES-T2",
    "ankle_sprain": "AH-ANKLE-SPRAIN",
}
PROCEDURES = {
    "wellness": {"AH-PREVENTIVE-REVIEW"},
    "hypertension": {"AH-BP-REVIEW"},
    "diabetes": {"AH-DIABETES-REVIEW", "AH-VENEPUNCTURE"},
    "ankle_sprain": {"AH-ANKLE-EXAM"},
}
FOLLOWUP_DAYS = {"wellness": 365, "hypertension": 180, "diabetes": 180, "ankle_sprain": 14}
REGIMENS = {
    "hypertension": (
        "AH-AMLODIPINE-5",
        5,
        24,
        1,
        0,
        "renewal",
        "Take one 5 mg tablet orally once daily; established regimen renewal.",
    ),
    "diabetes": (
        "AH-METFORMIN-500",
        500,
        12,
        2,
        0,
        "renewal",
        "Take one 500 mg immediate-release tablet orally twice daily with meals; "
        "established regimen renewal.",
    ),
    "ankle_sprain": (
        "AH-PARACETAMOL-500",
        500,
        6,
        4,
        1,
        "short_course",
        "One 500 mg tablet orally if needed for pain, at least 6 hours apart; "
        "at most four doses in 24 hours for up to 3 days including any clinic dose. "
        "No other paracetamol products.",
    ),
}


def bmi_scaled(height_scaled: int, weight_scaled: int) -> int:
    """Height in tenths of cm, weight in tenths of kg; BMI in hundredths."""
    return int(
        (Decimal(weight_scaled) * 10_000_000 / (height_scaled * height_scaled)).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )


def decimal_text(value: int, places: int) -> str:
    return format(Decimal(value).scaleb(-places), f".{places}f")


def result_flag(value: int, low: int | None, high: int | None) -> str:
    return (
        "low"
        if low is not None and value < low
        else ("high" if high is not None and value > high else "normal")
    )


def render_report(encounter, diagnosis, measurements, results, prescriptions, administrations):
    """Render only structured facts. No free-form diagnostic invention."""
    scenario = encounter["scenario_code"]
    label = {
        "wellness": "Preventive visit; no acute complaint recorded.",
        "hypertension": "Established hypertension; routine treatment review, no acute symptoms.",
        "diabetes": "Established type 2 diabetes; routine review, no acute symptoms. "
        "Results reviewed after the visit.",
        "ankle_sprain": (
            "Ankle sprain review: pain resolved, walking comfortably, "
            "neurovascular examination intact."
            if encounter["visit_kind"] == "review"
            else "Minor ankle sprain: able to bear weight, no bony tenderness or deformity, "
            "neurovascular examination intact. Supportive care and return precautions discussed."
        ),
    }[scenario]
    lines = [
        "SYNTHETIC EDUCATIONAL RECORD — not clinical guidance.",
        label,
        f"Condition: {diagnosis['condition_code']}; onset {diagnosis['onset_on']}; "
        f"resolved {diagnosis['resolved_on'] or 'not recorded'}; "
        f"side {diagnosis['laterality_code']}.",
        "No known drug allergies. Scenario excludes pregnancy, significant renal/hepatic disease "
        "and interacting medicines.",
    ]
    units = {
        "systolic_bp": (0, "mmHg"),
        "diastolic_bp": (0, "mmHg"),
        "pulse": (0, "/min"),
        "respiratory_rate": (0, "/min"),
        "oxygen_saturation": (0, "%"),
        "temperature": (1, "Cel"),
        "height": (1, "cm"),
        "weight": (1, "kg"),
        "bmi": (2, "kg/m2"),
        "pain": (0, "score/10"),
    }
    for code, value in sorted(measurements.items()):
        places, unit = units[code]
        lines.append(f"{code}: {decimal_text(value, places)} {unit}.")
    for row in sorted(results, key=lambda r: r["test_code"]):
        places, unit = (1, "%") if row["test_code"] == "AH-HBA1C" else (0, "mL/min/1.73m2")
        lines.append(
            f"{row['test_code']}: {decimal_text(row['value_scaled'], places)} {unit}; "
            f"laboratory flag {row['abnormal_flag']}."
        )
    for row in prescriptions:
        lines.append(
            f"Prescription ({row['prescription_intent']}): {row['medication_code']}; "
            f"{row['instructions']}"
        )
    if not prescriptions and scenario in {"hypertension", "diabetes"}:
        lines.append(
            "Continue the previously recorded established regimen; no new prescription issued."
        )
    for row in administrations:
        lines.append(
            f"Administered in clinic: {row['medication_code']} {row['dose_mg']} mg "
            f"{row['route_code']} at {row['administered_at']}."
        )
    if not administrations:
        lines.append("No medication administration recorded for this encounter.")
    return "\n".join(lines)
