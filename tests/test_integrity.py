import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from ahatadb.backends.sqlite import connect, validate_database
from ahatadb.validation import ValidationError


@pytest.mark.parametrize(
    "sql,params",
    [
        ("UPDATE core_employee SET department_id = ? WHERE employee_id = 1", (2,)),
        ("UPDATE core_employee SET manager_employee_id = ? WHERE employee_id = 1", (2,)),
        ("UPDATE core_department SET parent_department_id = ? WHERE department_id = 1", (2,)),
        ("UPDATE core_department SET location_id = ? WHERE department_id = 1", (2,)),
        ("UPDATE core_address SET subdivision_id = ? WHERE address_id = 1000000001", (2,)),
        ("UPDATE core_party SET is_synthetic = 0 WHERE party_id = 1", ()),
        ("UPDATE core_location SET is_active = 2 WHERE location_id = 1", ()),
        ("UPDATE core_location SET is_active = 'true' WHERE location_id = 1", ()),
        ("UPDATE core_currency SET minor_unit_digits = 5 WHERE currency_code = 'JPY'", ()),
        ("UPDATE core_address SET latitude = 12 WHERE address_id = 1", ()),
        ("UPDATE core_address SET latitude = 99, longitude = 20 WHERE address_id = 1", ()),
        ("UPDATE core_party SET display_name = '   ' WHERE party_id = 1", ()),
        ("UPDATE core_party SET display_name = NULL WHERE party_id = 1", ()),
        ("INSERT INTO core_country VALUES ('zz', 'Invalid')", ()),
        ("INSERT INTO core_person VALUES (1000000001, 'person', NULL, NULL, NULL, 'en_GB')", ()),
        (
            "INSERT INTO core_contact_point VALUES (999, 1, 'email', 'other@example.org', NULL, 1)",
            (),
        ),
        ("INSERT INTO core_party_address VALUES (1, 2, 'home', 1)", ()),
        ("INSERT INTO core_country_currency VALUES ('GB', 'EUR', 1)", ()),
        ("DELETE FROM core_country WHERE country_code = 'GB'", ()),
        ("DELETE FROM core_person WHERE party_id = 1", ()),
    ],
)
def test_invalid_writes_rejected(database, sql, params):
    with closing(connect(database)) as connection, pytest.raises(sqlite3.IntegrityError):
        connection.execute(sql, params)


@pytest.mark.parametrize(
    "table,key,value",
    [
        ("core_country", "country_code", "ZZ"),
        ("core_party", "party_id", 999999),
        ("core_employee", "employee_id", 999999),
        ("core_party_address", "address_purpose", "shipping"),
    ],
)
def test_primary_keys_are_immutable(database, table, key, value):
    with closing(connect(database)) as connection:
        with pytest.raises(sqlite3.IntegrityError, match="primary key is immutable"):
            connection.execute(f"UPDATE {table} SET {key} = ?", (value,))


def test_party_kind_immutable(database):
    with closing(connect(database)) as connection:
        with pytest.raises(sqlite3.IntegrityError, match="party kind is immutable"):
            connection.execute(
                "UPDATE core_party SET party_kind = 'organisation' WHERE party_id = 1"
            )


@pytest.mark.parametrize(
    "setup,cycle",
    [
        (
            None,
            "UPDATE core_organisation SET parent_organisation_id = 1000000006 "
            "WHERE party_id = 1000000001",
        ),
        (
            "INSERT INTO core_department VALUES (999, 1000000001, 'EXTRA', 'Extra', 9, 1)",
            "UPDATE core_department SET parent_department_id = 999 WHERE department_id = 1",
        ),
        (
            "UPDATE core_employee SET manager_employee_id = 9 WHERE employee_id = 17",
            "UPDATE core_employee SET manager_employee_id = 17 WHERE employee_id = 1",
        ),
    ],
)
def test_three_node_cycles_rejected_on_update(database, setup, cycle):
    with closing(connect(database)) as connection:
        if setup:
            connection.execute(setup)
        with pytest.raises(sqlite3.IntegrityError, match="hierarchy cycle"):
            connection.execute(cycle)


def test_cycle_insert_guard_with_deferred_foreign_keys(database):
    with closing(connect(database)) as connection:
        connection.execute("BEGIN")
        connection.execute("PRAGMA defer_foreign_keys = ON")
        for pid in (2000000100, 2000000101):
            connection.execute(
                "INSERT INTO core_party VALUES (?, 'organisation', 'Synthetic', 1)", (pid,)
            )
        connection.execute(
            "INSERT INTO core_organisation VALUES "
            "(2000000100, 'organisation', 'A', 'GB', 'GBP', 2000000101)"
        )
        with pytest.raises(sqlite3.IntegrityError, match="hierarchy cycle"):
            connection.execute(
                "INSERT INTO core_organisation VALUES "
                "(2000000101, 'organisation', 'B', 'GB', 'GBP', 2000000100)"
            )
        connection.rollback()


@pytest.mark.parametrize(
    "sql,error",
    [
        ("INSERT INTO core_party VALUES (999, 'person', 'Missing subtype', 1)", "subtype"),
        ("UPDATE core_person SET birth_on = '2025-02-30' WHERE party_id = 1", "calendar date"),
        (
            "UPDATE core_employee SET employment_end_on = '2025-12-31' WHERE employee_id = 1",
            "inactive manager",
        ),
        ("UPDATE core_person SET birth_on = '2025-01-01' WHERE party_id = 1", "adult employees"),
        ("DELETE FROM core_country_currency WHERE country_code = 'GB'", "primary currency"),
        (
            "UPDATE core_location SET time_zone_name = 'Nowhere/Unknown' WHERE location_id = 1",
            "unsupported time zone",
        ),
    ],
)
def test_validator_catches_rules_beyond_sql_constraints(database, sql, error):
    with closing(connect(database)) as connection:
        connection.execute(sql)
    with pytest.raises(ValidationError, match=error):
        validate_database(database, check_digests=False)


def test_validator_detects_corrupt_hierarchy_after_trigger_restored(database):
    with closing(connect(database)) as connection:
        name = "trg_core_organisation_cycle_update"
        trigger_sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE name = ?", (name,)
        ).fetchone()[0]
        connection.execute(f"DROP TRIGGER {name}")
        connection.execute(
            "UPDATE core_organisation SET parent_organisation_id = 1000000002 "
            "WHERE party_id = 1000000001"
        )
        connection.execute(trigger_sql)
    with pytest.raises(ValidationError, match="hierarchy cycle"):
        validate_database(database, check_digests=False)


def test_forged_foreign_key_and_missing_index_detected(database):
    with closing(connect(database)) as connection:
        connection.execute("PRAGMA foreign_keys = OFF")  # Simulate external corruption only.
        connection.execute("UPDATE core_employee SET department_id = 999 WHERE employee_id = 1")
    with pytest.raises(ValidationError, match="foreign_key_check"):
        validate_database(database, check_digests=False)


def test_schema_tampering_detected(database):
    with closing(connect(database)) as connection:
        connection.execute("DROP INDEX ix_core_employee_manager")
    with pytest.raises(ValidationError, match="schema inventory"):
        validate_database(database)


def test_valid_edits_can_check_semantics_without_original_digests(database):
    with closing(connect(database)) as connection:
        connection.execute("UPDATE core_person SET family_name = NULL WHERE party_id = 1")
        connection.execute("UPDATE core_party SET display_name = 'Αχάτα 東京' WHERE party_id = 1")
    assert validate_database(database, check_digests=False)["valid"]
    with pytest.raises(ValidationError, match="digest"):
        validate_database(database)


def test_strict_inventory_views_and_indexes(database):
    with closing(connect(database)) as connection:
        strict = {r["name"]: r["strict"] for r in connection.execute("PRAGMA table_list")}
        assert sum(v for k, v in strict.items() if k.startswith(("core_", "meta_"))) == 16
        assert (
            connection.execute("SELECT count(*) FROM vw_core_employee_directory").fetchone()[0]
            == 20
        )
        assert (
            connection.execute("SELECT count(*) FROM vw_core_organisation_tree").fetchone()[0] == 8
        )
        plan = connection.execute(
            "EXPLAIN QUERY PLAN SELECT employee_id FROM core_employee "
            "WHERE manager_employee_id = 1 AND employer_organisation_id = "
            "1000000001"
        ).fetchall()
        assert any("ix_core_employee_manager" in row["detail"] for row in plan)


def test_capability_guard(monkeypatch):
    monkeypatch.setattr(sqlite3, "sqlite_version_info", (3, 36, 0))
    with pytest.raises(RuntimeError, match="3.37"):
        connect()


def test_documented_examples_execute(database):
    examples = Path(__file__).resolve().parents[1] / "docs/examples.sql"
    with closing(connect(database, read_only=True)) as connection:
        statement = ""
        for line in examples.read_text().splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                assert connection.execute(statement).fetchall()
                statement = ""
