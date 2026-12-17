import json
import random
import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from datetime import date

import pytest
from faker import Faker
from hypothesis import given, settings
from hypothesis import strategies as st

from ahatadb.config import ConfigurationError, load_config
from ahatadb.generators.core import generate_core
from ahatadb.model.core import Party
from ahatadb.model.snapshot import TableData, read_snapshot, write_snapshot
from ahatadb.resources import resource_text
from ahatadb.validation import ValidationError, validate_source


@pytest.mark.parametrize(
    "changes",
    [
        {"seed": -1},
        {"seed": True},
        {"people": -1},
        {"people": 1_000_000_000},
        {"organisations": 0},
        {"departments": 7},
        {"locations": 7},
        {"employees": 41},
        {"as_of_date": date(1800, 1, 1)},
        {"locale_weights": ()},
        {"locale_weights": (("not_a_locale", 1),)},
        {"locale_weights": (("en_GB", 0),)},
        {"locale_weights": (("en_GB", True),)},
        {"locale_weights": (("en_GB", 1), ("en_GB", 2))},
    ],
)
def test_infeasible_config_is_rejected(tiny_config, changes):
    with pytest.raises(ConfigurationError):
        replace(tiny_config, **changes)


@pytest.mark.parametrize(
    "old,new,error",
    [
        ('as_of_date = "2026-01-01"', 'as_of_date = "2026-02-30"', "day"),
        ("seed = 20260101", "seed = true", "seed must"),
        ("seed = 20260101", "seed = 20260101\nunrecognised = 123", "unknown"),
        ("seed = 20260101", "[[[broken", "invalid TOML"),
    ],
)
def test_bad_custom_toml_is_rejected(tmp_path, old, new, error):
    path = tmp_path / "bad.toml"
    path.write_text(resource_text("profiles", "tiny.toml").replace(old, new))
    with pytest.raises(ConfigurationError, match=error):
        load_config(path=path)


def test_generation_is_independent_of_global_rng(snapshot, tiny_config):
    random.seed(987)
    Faker.seed(123)
    again = generate_core(tiny_config)
    assert again == snapshot
    assert again.dataset_id == snapshot.dataset_id
    changed = generate_core(replace(tiny_config, seed=tiny_config.seed + 1))
    assert changed.row_maps()["core_person"] != snapshot.row_maps()["core_person"]


def test_international_and_optional_examples(snapshot):
    tables = snapshot.row_maps()
    assert any(any(ord(char) > 127 for char in p["display_name"]) for p in tables["core_party"])
    assert any(p["family_name"] is None for p in tables["core_person"])
    assert any(p["given_name"] is None for p in tables["core_person"])
    assert len({row["address_id"] for row in tables["core_party_address"]}) < len(
        tables["core_party_address"]
    )
    assert {c["contact_type"] for c in tables["core_contact_point"]} == {"email", "url"}
    assert all("example." in c["contact_value"] for c in tables["core_contact_point"])
    assert len({p["name_locale"] for p in tables["core_person"]}) == 5


def test_immutable_records(snapshot):
    with pytest.raises(FrozenInstanceError):
        snapshot.tables[0].rows[0].country_name = "Changed"


def test_locale_weight_order_is_canonical(tiny_config):
    reversed_config = replace(
        tiny_config, locale_weights=tuple(reversed(tiny_config.locale_weights))
    )
    assert generate_core(reversed_config) == generate_core(tiny_config)


@pytest.mark.parametrize(
    "changes",
    [
        {"generator_sha256": "not-a-hash"},
        {"runtime_json": '["python","sqlite","faker"]'},
    ],
)
def test_invalid_source_identity_rejected(snapshot, changes, tmp_path):
    identities = dict(snapshot.identities)
    identities.update(changes)
    invalid = replace(snapshot, identities=tuple(sorted(identities.items())))
    with pytest.raises(ValidationError, match="identit"):
        write_snapshot(invalid, tmp_path / "bad-source")
    assert not (tmp_path / "bad-source").exists()


def test_source_row_order_is_explicit(snapshot):
    first = snapshot.tables[0]
    shuffled = TableData(first.spec, tuple(reversed(first.rows)))
    invalid = replace(snapshot, tables=(shuffled, *snapshot.tables[1:]))
    with pytest.raises(ValidationError, match="primary-key order"):
        validate_source(invalid)


def test_snapshot_roundtrip_and_no_overwrite(snapshot, tmp_path):
    directory = tmp_path / "source"
    write_snapshot(snapshot, directory)
    assert read_snapshot(directory) == snapshot
    with pytest.raises(FileExistsError):
        write_snapshot(snapshot, directory)
    data = directory / "core_party.jsonl"
    data.write_bytes(data.read_bytes().replace(b"Ahata Group", b"Other Group"))
    with pytest.raises(ValueError, match="hashes do not match"):
        read_snapshot(directory)


def test_source_validation_detects_incomplete_subtype(snapshot):
    tables = tuple(
        TableData(t.spec, t.rows + (Party(999, "person", "Synthetic", 1),))
        if t.spec.name == "core_party"
        else t
        for t in snapshot.tables
    )
    with pytest.raises(ValidationError, match="missing or incompatible subtype"):
        validate_source(replace(snapshot, tables=tables))


def test_source_validation_detects_wrong_organisation(snapshot):
    tables = tuple(
        TableData(t.spec, (replace(t.rows[0], location_id=2),) + t.rows[1:])
        if t.spec.name == "core_department"
        else t
        for t in snapshot.tables
    )
    with pytest.raises(ValidationError, match="missing core_location reference"):
        validate_source(replace(snapshot, tables=tables))


@settings(max_examples=15, deadline=None)
@given(
    seed=st.integers(min_value=0, max_value=2**63 - 1),
    people=st.integers(min_value=0, max_value=12),
    organisations=st.integers(min_value=1, max_value=4),
)
def test_boundary_sizes_remain_consistent(seed, people, organisations):
    config = replace(
        load_config(),
        seed=seed,
        people=people,
        employees=people,
        organisations=organisations,
        departments=organisations * 2,
        locations=organisations,
    )
    result = generate_core(config)
    validate_source(result)
    assert len(result.row_maps()["core_person"]) == people


def test_fresh_process_reproducibility_from_other_directory(tmp_path):
    code = """
import socket
def blocked(*a, **kw): raise AssertionError('network forbidden')
socket.socket.connect = blocked
from ahatadb.config import load_config
from ahatadb.generators.core import generate_core
print(generate_core(load_config()).dataset_id)
"""
    results = [
        subprocess.run(
            [sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, check=True
        ).stdout.strip()
        for _ in range(2)
    ]
    assert len(results[0]) == 64
    assert results[0] == results[1]


def test_profile_date_override_and_leap_day():
    config = load_config(as_of_date="2024-02-29", people=5, employees=5)
    result = generate_core(config)
    assert json.loads(result.config_json)["as_of_date"] == "2024-02-29"
