"""Synthetic Core source generation. All randomness is local and explicitly seeded."""

import json
import random
from datetime import date, timedelta

from faker import Faker

from ahatadb.config import CoreConfig
from ahatadb.model import core as m
from ahatadb.model.snapshot import Snapshot, make_snapshot
from ahatadb.resources import canonical_json, resource_text, sha256, source_identities

ORGANISATION_ID_BASE = 1_000_000_000


def stream_seed(root: int, entity: str, purpose: str) -> int:
    payload = canonical_json(["ahatadb-seed-v1", root, "core", entity, purpose]).encode()
    return int(sha256(payload), 16)


def years_before(day: date, years: int) -> date:
    return day.replace(year=day.year - years, day=min(day.day, 28) if day.month == 2 else day.day)


def generate_core(config: CoreConfig) -> Snapshot:
    records = {spec.record_type: [] for spec in m.TABLES}

    def add(row):
        records[type(row)].append(row)

    fixture = json.loads(resource_text("reference", "core.json"))
    countries = fixture["countries"]
    currencies = set()
    for i, country in enumerate(countries, 1):
        code = country["country_code"]
        currency = country["currency_code"]
        add(m.Country(code, country["country_name"]))
        if currency not in currencies:
            add(m.Currency(currency, country["currency_name"], country["minor_unit_digits"]))
            currencies.add(currency)
        add(m.CountryCurrency(code, currency, 1))
        add(m.Subdivision(i, code, country["subdivision_code"], country["subdivision_name"]))

    locales, weights = zip(*config.locale_weights, strict=True)
    fake_by_locale = {}
    for locale in locales:
        fake = Faker(locale)
        fake.seed_instance(stream_seed(config.seed, "person", locale))
        fake_by_locale[locale] = fake
    locale_rng = random.Random(stream_seed(config.seed, "person", "locale"))
    birth_rng = random.Random(stream_seed(config.seed, "person", "birth"))
    address_rng = random.Random(stream_seed(config.seed, "address", "country"))

    def address(address_id: int, country_index: int):
        country = countries[country_index]
        add(
            m.Address(
                address_id,
                country["country_code"],
                country_index + 1,
                country["street_template"].format(number=address_id % 999 + 1),
                None,
                country["locality_name"],
                country["postal_code"],
                None,
                None,
            )
        )

    for person_id in range(1, config.people + 1):
        # Cover all configured locales in the initial rows, then apply requested weights.
        locale = (
            locales[person_id - 1]
            if person_id <= len(locales)
            else locale_rng.choices(locales, weights=weights, k=1)[0]
        )
        fake = fake_by_locale[locale]
        given, family = fake.first_name(), fake.last_name()
        if person_id % 17 == 0:
            family = None  # Explicit mononym examples, with no Western naming requirement.
        if person_id % 31 == 0 and family:
            given = None
        parts = (family, given) if locale.startswith(("ja", "zh", "ko")) else (given, family)
        display = " ".join(part for part in parts if part)
        birth = config.as_of_date - timedelta(days=birth_rng.randint(21 * 366, 75 * 365))
        add(m.Party(person_id, "person", display, 1))
        add(m.Person(person_id, "person", given, family, birth.isoformat(), locale))
        # Every tenth person shares the preceding person's home; omit some optional contacts.
        if person_id % 10 == 0:
            address_id = person_id - 1
        else:
            address_id = person_id
            address(address_id, address_rng.randrange(len(countries)))
        add(m.PartyAddress(person_id, address_id, "home", 1))
        if person_id % 7 != 0:
            add(
                m.ContactPoint(
                    person_id,
                    person_id,
                    "email",
                    f"person{person_id}@example.com",
                    "Synthetic example",
                    1,
                )
            )

    for i in range(config.organisations):
        org_id = ORGANISATION_ID_BASE + i + 1
        country = countries[i % len(countries)]
        display = "Ahata Group" if i == 0 else f"Ahata {country['country_name']} {i:03d}"
        parent = None if i == 0 else ORGANISATION_ID_BASE + (i - 1) // 4 + 1
        add(m.Party(org_id, "organisation", display, 1))
        add(
            m.Organisation(
                org_id,
                "organisation",
                f"AHATA-{i + 1:05d}",
                country["country_code"],
                country["currency_code"],
                parent,
            )
        )
        address(org_id, i % len(countries))
        add(m.PartyAddress(org_id, org_id, "registered", 1))
        add(m.ContactPoint(org_id, org_id, "email", f"organisation{i + 1}@example.org", None, 1))
        add(
            m.ContactPoint(
                2_000_000_000 + i, org_id, "url", f"https://example.org/ahata/{i + 1}", None, 1
            )
        )

    location_ids = {i: [] for i in range(config.organisations)}
    for i in range(config.locations):
        org_index = i % config.organisations
        org_id = ORGANISATION_ID_BASE + org_index + 1
        country = countries[org_index % len(countries)]
        # Each site gets a distinct address; the first site shares its registered address.
        address_id = org_id if i < config.organisations else 3_000_000_000 + i
        if i >= config.organisations:
            address(address_id, org_index % len(countries))
        add(
            m.Location(
                i + 1,
                org_id,
                f"SITE-{i + 1:05d}",
                f"Ahata Site {i + 1}",
                address_id,
                country["time_zone_name"],
                1,
            )
        )
        location_ids[org_index].append(i + 1)

    department_ids = {i: [] for i in range(config.organisations)}
    for i in range(config.departments):
        org_index = i % config.organisations
        org_id = ORGANISATION_ID_BASE + org_index + 1
        existing = department_ids[org_index]
        parent = existing[(len(existing) - 1) // 3] if existing else None
        location_id = location_ids[org_index][len(existing) % len(location_ids[org_index])]
        name = (
            "General Management"
            if not existing
            else ("Operations", "Finance", "People")[(len(existing) - 1) % 3]
        )
        add(m.Department(i + 1, org_id, f"DEPT-{i + 1:05d}", name, parent, location_id))
        existing.append(i + 1)

    employment_rng = random.Random(stream_seed(config.seed, "employee", "dates"))
    people = records[m.Person]
    managers = {}
    for i in range(config.employees):
        org_index = i % config.organisations
        org_id = ORGANISATION_ID_BASE + org_index + 1
        employee_id = i + 1
        manager = managers.get(org_index)
        person = people[i]
        birth = date.fromisoformat(person.birth_on)
        eighteenth_birthday = birth.replace(
            year=birth.year + 18, day=min(birth.day, 28) if birth.month == 2 else birth.day
        )
        earliest = max(eighteenth_birthday, years_before(config.as_of_date, 10))
        latest = config.as_of_date - timedelta(days=365)
        start = earliest + timedelta(days=employment_rng.randint(0, (latest - earliest).days))
        end = (
            config.as_of_date - timedelta(days=30 + i % 60)
            if manager is not None and employee_id % 11 == 0
            else None
        )
        department = department_ids[org_index][
            (i // config.organisations) % len(department_ids[org_index])
        ]
        add(
            m.Employee(
                employee_id,
                person.party_id,
                org_id,
                f"EMP-{employee_id:06d}",
                department,
                manager,
                "Director" if manager is None else "Specialist",
                start.isoformat(),
                end.isoformat() if end else None,
            )
        )
        managers.setdefault(org_index, employee_id)

    snapshot = make_snapshot(config, source_identities(), records)
    # Validate the backend-independent source before it can be projected or exported.
    from ahatadb.validation import validate_source

    validate_source(snapshot)
    return snapshot
