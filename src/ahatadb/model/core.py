"""Immutable Core records: no SQL adapter or Faker dependency."""

from dataclasses import dataclass, fields
from typing import get_args


@dataclass(frozen=True, slots=True)
class Country:
    country_code: str
    country_name: str


@dataclass(frozen=True, slots=True)
class Currency:
    currency_code: str
    currency_name: str
    minor_unit_digits: int


@dataclass(frozen=True, slots=True)
class CountryCurrency:
    country_code: str
    currency_code: str
    is_primary: int


@dataclass(frozen=True, slots=True)
class Subdivision:
    subdivision_id: int
    country_code: str
    subdivision_code: str
    subdivision_name: str


@dataclass(frozen=True, slots=True)
class Party:
    party_id: int
    party_kind: str
    display_name: str
    is_synthetic: int


@dataclass(frozen=True, slots=True)
class Person:
    party_id: int
    party_kind: str
    given_name: str | None
    family_name: str | None
    birth_on: str | None
    name_locale: str


@dataclass(frozen=True, slots=True)
class Organisation:
    party_id: int
    party_kind: str
    organisation_code: str
    registered_country_code: str
    default_currency_code: str
    parent_organisation_id: int | None


@dataclass(frozen=True, slots=True)
class Address:
    address_id: int
    country_code: str
    subdivision_id: int | None
    address_line_1: str
    address_line_2: str | None
    locality_name: str | None
    postal_code: str | None
    latitude: float | None
    longitude: float | None


@dataclass(frozen=True, slots=True)
class PartyAddress:
    party_id: int
    address_id: int
    address_purpose: str
    is_primary: int


@dataclass(frozen=True, slots=True)
class ContactPoint:
    contact_point_id: int
    party_id: int
    contact_type: str
    contact_value: str
    contact_label: str | None
    is_primary: int


@dataclass(frozen=True, slots=True)
class Location:
    location_id: int
    organisation_id: int
    location_code: str
    location_name: str
    address_id: int
    time_zone_name: str
    is_active: int


@dataclass(frozen=True, slots=True)
class Department:
    department_id: int
    organisation_id: int
    department_code: str
    department_name: str
    parent_department_id: int | None
    location_id: int | None


@dataclass(frozen=True, slots=True)
class Employee:
    employee_id: int
    person_party_id: int
    employer_organisation_id: int
    employee_number: str
    department_id: int
    manager_employee_id: int | None
    job_title: str
    employment_start_on: str
    employment_end_on: str | None


@dataclass(frozen=True, slots=True)
class TableSpec:
    name: str
    record_type: type
    primary_key: tuple[str, ...]

    @property
    def columns(self) -> tuple[str, ...]:
        return tuple(f.name for f in fields(self.record_type))

    def schema(self) -> dict:
        columns = []
        for field in fields(self.record_type):
            types = get_args(field.type) or (field.type,)
            base = next(t for t in types if t is not type(None))
            columns.append(
                {
                    "name": field.name,
                    "type": {int: "integer", str: "text", float: "real", bytes: "blob"}[base],
                    "nullable": type(None) in types,
                }
            )
        return {"name": self.name, "columns": columns, "primary_key": list(self.primary_key)}


TABLES = (
    TableSpec("core_country", Country, ("country_code",)),
    TableSpec("core_currency", Currency, ("currency_code",)),
    TableSpec("core_country_currency", CountryCurrency, ("country_code", "currency_code")),
    TableSpec("core_subdivision", Subdivision, ("subdivision_id",)),
    TableSpec("core_party", Party, ("party_id",)),
    TableSpec("core_person", Person, ("party_id",)),
    TableSpec("core_organisation", Organisation, ("party_id",)),
    TableSpec("core_address", Address, ("address_id",)),
    TableSpec("core_party_address", PartyAddress, ("party_id", "address_id", "address_purpose")),
    TableSpec("core_contact_point", ContactPoint, ("contact_point_id",)),
    TableSpec("core_location", Location, ("location_id",)),
    TableSpec("core_department", Department, ("department_id",)),
    TableSpec("core_employee", Employee, ("employee_id",)),
)
