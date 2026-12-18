"""Backend-independent semantic checks, also applied to loaded SQLite rows."""

import json
import math
import re
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from faker.config import AVAILABLE_LOCALES

from ahatadb.config import CoreConfig
from ahatadb.model.core import TABLES
from ahatadb.model.snapshot import Snapshot, table_specs


class ValidationError(ValueError):
    def __init__(self, errors):
        self.errors = tuple(errors)
        super().__init__("; ".join(self.errors))


# Column tuples allow validation without an engine, including same-organisation FKs.
FOREIGN_KEYS = (
    ("core_country_currency", ("country_code",), "core_country", ("country_code",)),
    ("core_country_currency", ("currency_code",), "core_currency", ("currency_code",)),
    ("core_subdivision", ("country_code",), "core_country", ("country_code",)),
    ("core_person", ("party_id", "party_kind"), "core_party", ("party_id", "party_kind")),
    ("core_organisation", ("party_id", "party_kind"), "core_party", ("party_id", "party_kind")),
    ("core_organisation", ("registered_country_code",), "core_country", ("country_code",)),
    ("core_organisation", ("default_currency_code",), "core_currency", ("currency_code",)),
    ("core_organisation", ("parent_organisation_id",), "core_organisation", ("party_id",)),
    ("core_address", ("country_code",), "core_country", ("country_code",)),
    (
        "core_address",
        ("subdivision_id", "country_code"),
        "core_subdivision",
        ("subdivision_id", "country_code"),
    ),
    ("core_party_address", ("party_id",), "core_party", ("party_id",)),
    ("core_party_address", ("address_id",), "core_address", ("address_id",)),
    ("core_contact_point", ("party_id",), "core_party", ("party_id",)),
    ("core_location", ("organisation_id",), "core_organisation", ("party_id",)),
    ("core_location", ("address_id",), "core_address", ("address_id",)),
    ("core_department", ("organisation_id",), "core_organisation", ("party_id",)),
    (
        "core_department",
        ("parent_department_id", "organisation_id"),
        "core_department",
        ("department_id", "organisation_id"),
    ),
    (
        "core_department",
        ("location_id", "organisation_id"),
        "core_location",
        ("location_id", "organisation_id"),
    ),
    ("core_employee", ("person_party_id",), "core_person", ("party_id",)),
    ("core_employee", ("employer_organisation_id",), "core_organisation", ("party_id",)),
    (
        "core_employee",
        ("department_id", "employer_organisation_id"),
        "core_department",
        ("department_id", "organisation_id"),
    ),
    (
        "core_employee",
        ("manager_employee_id", "employer_organisation_id"),
        "core_employee",
        ("employee_id", "employer_organisation_id"),
    ),
)

UNIQUE_KEYS = {
    "core_subdivision": (("country_code", "subdivision_code"),),
    "core_organisation": (("organisation_code",),),
    "core_contact_point": (("party_id", "contact_type", "contact_value"),),
    "core_location": (("organisation_id", "location_code"),),
    "core_department": (("organisation_id", "department_code"),),
    "core_employee": (
        ("employer_organisation_id", "employee_number"),
        ("person_party_id", "employer_organisation_id"),
    ),
}


def config_from_json(text: str) -> CoreConfig:
    values = json.loads(text)
    if (
        not isinstance(values, dict)
        or set(values) != set(CoreConfig.__dataclass_fields__)
        or not isinstance(values["as_of_date"], str)
        or not isinstance(values["locale_weights"], dict)
    ):
        raise ValidationError(["invalid source configuration structure"])
    values["as_of_date"] = date.fromisoformat(values["as_of_date"])
    values["locale_weights"] = tuple(sorted(values["locale_weights"].items()))
    config = CoreConfig(**values)
    if config.canonical_json() != text:
        raise ValidationError(["configuration JSON is not canonical"])
    return config


def _cycles(rows, key: str, parent: str, errors: list, table: str):
    graph = {row[key]: row[parent] for row in rows}
    done = set()
    for start in graph:
        node, path = start, set()
        while node is not None and node not in done:
            if node in path:
                errors.append(f"{table}: hierarchy cycle at {node}")
                break
            path.add(node)
            node = graph.get(node)
        done.update(path)


def validate_rows(tables: dict[str, list[dict]], as_of_date: date) -> None:
    errors = []
    if set(tables) != {spec.name for spec in TABLES}:
        raise ValidationError(["Core table inventory does not match the model"])
    for spec in TABLES:
        for row in tables[spec.name]:
            if set(row) != set(spec.columns):
                errors.append(f"{spec.name}: column inventory mismatch")
                continue
            for column in spec.schema()["columns"]:
                key, value = column["name"], row[column["name"]]
                if value is None:
                    if not column["nullable"]:
                        errors.append(f"{spec.name}.{key}: required value is NULL")
                    continue
                expected = {"integer": int, "real": float, "text": str}[column["type"]]
                if type(value) is not expected:
                    errors.append(f"{spec.name}.{key}: wrong logical type")
                    continue
                if isinstance(value, str) and not value.strip():
                    errors.append(f"{spec.name}.{key}: blank text")
                if expected is int and not -(2**63) <= value < 2**63:
                    errors.append(f"{spec.name}.{key}: integer outside signed 64-bit range")
                if expected is int and key.endswith("_id") and value <= 0:
                    errors.append(f"{spec.name}.{key}: ID must be positive")
                if key.startswith("is_") and value not in (0, 1):
                    errors.append(f"{spec.name}.{key}: invalid flag")
                if expected is float and not math.isfinite(value):
                    errors.append(f"{spec.name}.{key}: nonfinite number")
                if key.endswith("_on"):
                    try:
                        if date.fromisoformat(value).isoformat() != value:
                            raise ValueError("noncanonical date")
                    except ValueError:
                        errors.append(f"{spec.name}.{key}: invalid calendar date")
        if errors:
            raise ValidationError(errors)
        for columns in (spec.primary_key, *UNIQUE_KEYS.get(spec.name, ())):
            keys = [tuple(row.get(c) for c in columns) for row in tables[spec.name]]
            if len(set(keys)) != len(keys):
                errors.append(f"{spec.name}: duplicate key {columns}")
    if errors:
        raise ValidationError(errors)

    indexes = {}
    for child, child_cols, parent, parent_cols in FOREIGN_KEYS:
        index_key = (parent, parent_cols)
        if index_key not in indexes:
            indexes[index_key] = {tuple(row[c] for c in parent_cols) for row in tables[parent]}
        for row in tables[child]:
            value = tuple(row[c] for c in child_cols)
            if None not in value and value not in indexes[index_key]:
                errors.append(f"{child}: missing {parent} reference {value}")
    if errors:
        raise ValidationError(errors)

    for table, keys in (
        ("core_party_address", ("party_id", "address_purpose")),
        ("core_contact_point", ("party_id", "contact_type")),
        ("core_country_currency", ("country_code",)),
    ):
        primary = [tuple(row[k] for k in keys) for row in tables[table] if row["is_primary"]]
        if len(set(primary)) != len(primary):
            errors.append(f"{table}: duplicate primary designation")
    for row in tables["core_country"]:
        if re.fullmatch(r"[A-Z]{2}", row["country_code"]) is None:
            errors.append("core_country: invalid country code")
        if not any(
            link["country_code"] == row["country_code"] and link["is_primary"]
            for link in tables["core_country_currency"]
        ):
            errors.append(f"core_country: missing primary currency for {row['country_code']}")
    for row in tables["core_currency"]:
        if re.fullmatch(r"[A-Z]{3}", row["currency_code"]) is None:
            errors.append("core_currency: invalid currency code")
        if not 0 <= row["minor_unit_digits"] <= 4:
            errors.append("core_currency: invalid minor-unit scale")

    people = {row["party_id"]: row for row in tables["core_person"]}
    organisations = {row["party_id"]: row for row in tables["core_organisation"]}
    for party in tables["core_party"]:
        pid = party["party_id"]
        if party["is_synthetic"] != 1:
            errors.append(f"core_party: nonsynthetic party {pid}")
        kind = party["party_kind"]
        if (
            kind == "person"
            and (pid not in people or pid in organisations)
            or kind == "organisation"
            and (pid not in organisations or pid in people)
            or kind not in {"person", "organisation"}
        ):
            errors.append(f"core_party: missing or incompatible subtype for {pid}")
    for row in people.values():
        if row["party_kind"] != "person":
            errors.append("core_person: incompatible subtype kind")
        if row["name_locale"] not in AVAILABLE_LOCALES:
            errors.append(f"core_person: unsupported locale {row['name_locale']}")
        if row["birth_on"] and date.fromisoformat(row["birth_on"]) > as_of_date:
            errors.append("core_person: future birth date")
    for row in organisations.values():
        if row["party_kind"] != "organisation":
            errors.append("core_organisation: incompatible subtype kind")

    for row in tables["core_address"]:
        lat, lon = row["latitude"], row["longitude"]
        if (lat is None) != (lon is None) or (
            lat is not None and not (-90 <= lat <= 90 and -180 <= lon <= 180)
        ):
            errors.append("core_address: invalid coordinate pair")
    for row in tables["core_party_address"]:
        if row["address_purpose"] not in {"home", "work", "billing", "shipping", "registered"}:
            errors.append("core_party_address: invalid purpose")
    for row in tables["core_contact_point"]:
        if row["contact_type"] not in {"email", "phone", "url"}:
            errors.append("core_contact_point: invalid contact type")
    for row in tables["core_location"]:
        try:
            ZoneInfo(row["time_zone_name"])
        except (ZoneInfoNotFoundError, ValueError):
            errors.append(f"core_location: unsupported time zone {row['time_zone_name']}")

    for table, key, parent in (
        ("core_organisation", "party_id", "parent_organisation_id"),
        ("core_department", "department_id", "parent_department_id"),
        ("core_employee", "employee_id", "manager_employee_id"),
    ):
        _cycles(tables[table], key, parent, errors, table)
    employees = {row["employee_id"]: row for row in tables["core_employee"]}

    def active(employee):
        return employee["employment_start_on"] <= as_of_date.isoformat() and (
            employee["employment_end_on"] is None
            or employee["employment_end_on"] > as_of_date.isoformat()
        )

    for employee in employees.values():
        start = date.fromisoformat(employee["employment_start_on"])
        end = employee["employment_end_on"]
        if end and date.fromisoformat(end) <= start:
            errors.append("core_employee: end date does not follow start date")
        birth_text = people[employee["person_party_id"]]["birth_on"]
        if birth_text:
            birth = date.fromisoformat(birth_text)
            age = start.year - birth.year - ((start.month, start.day) < (birth.month, birth.day))
            if age < 18:
                errors.append("core_employee: generator policy requires adult employees at hire")
        manager = employee["manager_employee_id"]
        if manager is not None and active(employee) and not active(employees[manager]):
            errors.append("core_employee: active employee has inactive manager")
    if errors:
        raise ValidationError(errors)


def validate_source(snapshot: Snapshot) -> None:
    if tuple(table.spec for table in snapshot.tables) != table_specs(snapshot.modules_json):
        raise ValidationError(["source table order/specifications do not match Core"])
    identities = dict(snapshot.identities)
    hashes = {"generator_sha256", "fixture_sha256", "schema_sha256", "lock_sha256"}
    if (
        set(identities) != hashes | {"runtime_json"}
        or len(identities) != len(snapshot.identities)
        or any(
            not isinstance(identities.get(k), str)
            or re.fullmatch(r"[0-9a-f]{64}", identities[k]) is None
            for k in hashes
        )
    ):
        raise ValidationError(["invalid source identities"])
    try:
        runtime = json.loads(identities["runtime_json"])
        if (
            not isinstance(runtime, dict)
            or set(runtime) != {"python", "sqlite", "faker"}
            or any(not isinstance(v, str) or not v for v in runtime.values())
        ):
            raise ValueError("missing runtime versions")
    except (TypeError, ValueError) as exc:
        raise ValidationError(["invalid source runtime identity"]) from exc
    config = config_from_json(snapshot.config_json)
    tables = snapshot.row_maps()
    validate_rows({spec.name: tables[spec.name] for spec in TABLES}, config.as_of_date)
    for table in snapshot.tables:
        keys = [tuple(getattr(row, k) for k in table.spec.primary_key) for row in table.rows]
        if keys != sorted(keys):
            raise ValidationError([f"{table.spec.name}: source rows are not in primary-key order"])
    for table, count in (
        ("core_person", config.people),
        ("core_organisation", config.organisations),
        ("core_employee", config.employees),
        ("core_department", config.departments),
        ("core_location", config.locations),
    ):
        if len(tables[table]) != count:
            raise ValidationError([f"{table}: row count does not match source configuration"])
    if "retail" in json.loads(snapshot.modules_json):
        from ahatadb.retail_validation import validate_retail_source

        validate_retail_source(snapshot)
    if "media" in json.loads(snapshot.modules_json):
        from ahatadb.media_validation import validate_media_source

        validate_media_source(snapshot)
    if "health" in json.loads(snapshot.modules_json):
        from ahatadb.health_validation import validate_health_source

        validate_health_source(snapshot)
    if any(name.startswith("integration_") for name in json.loads(snapshot.modules_json)):
        from ahatadb.integration_validation import validate_integration_source

        validate_integration_source(snapshot)
