from dataclasses import replace
from pathlib import Path

import pytest

from ahatadb.backends.render import ENGINES, catalogue, checks, expression, render, statements
from ahatadb.backends.server import (
    ServerError,
    Session,
    expected_objects,
    namespace_name,
    native_sql,
)
from ahatadb.build.server import portable_values, project
from ahatadb.cli import main
from ahatadb.model.snapshot import TableData
from ahatadb.validation import ValidationError


@pytest.mark.parametrize("engine", ENGINES)
def test_checked_in_native_schemas_are_current_and_framed(engine):
    root = Path(__file__).resolve().parents[1] / "schema" / engine
    for path, text in render(engine).items():
        assert (root / path).read_text("utf-8") == text
        parsed = list(statements(text))
        assert parsed and all("DELIMITER" not in statement for statement in parsed)
        assert all(not statement.startswith("PRAGMA") for statement in parsed)
    inventory = expected_objects(
        engine,
        ("retail", "media", "health", "integration_retail_media", "integration_health_media"),
    )
    assert len(inventory["tables"]) == 71
    assert len(inventory["views"]) == 20
    assert len(inventory["triggers"]) == 90
    assert len(inventory["functions"]) == (90 if engine == "postgresql" else 0)


def test_native_numeric_and_text_representation_preserves_logical_precision():
    assert "DOUBLE PRECISION" in native_sql("postgresql")
    assert 'TEXT COLLATE "C"' in native_sql("postgresql")
    assert "DOUBLE" in native_sql("mysql")
    assert "utf8mb4_0900_bin" in native_sql("mysql")
    assert "utf8mb4_nopad_bin" in native_sql("mariadb")
    for engine in ("mysql", "mariadb"):
        assert "GENERATED ALWAYS AS" in native_sql(engine)
        assert "LONGTEXT" in native_sql(engine)
        assert "LONGBLOB" in native_sql(engine, "media")
        assert "FOREIGN KEY" in native_sql(engine)
        assert "FOREIGN_KEY_CHECKS=0" not in native_sql(engine).upper()
        assert "b.*" not in native_sql(engine, "integration_health_media")


@pytest.mark.parametrize(
    "bad", ["", "Uppercase", "x;DROP DATABASE x", "x.y", "x-y", "x'", "é", "x" * 49, "1db"]
)
def test_namespace_names_cannot_be_sql_fragments(bad):
    with pytest.raises(ValueError, match="namespace"):
        namespace_name(bad)


@pytest.mark.parametrize("engine", ENGINES)
def test_native_connections_are_explicit_and_credentials_are_not_echoed(
    engine, monkeypatch, capsys
):
    key = "AHATADB_PRIVATE_TEST_CONNECTION"
    monkeypatch.delenv(key, raising=False)
    with pytest.raises(ServerError, match=key):
        Session(engine, connection_env=key)
    monkeypatch.setenv(key, "invalid password=do-not-print-this-secret")
    if engine == "postgresql":
        # No driver call: use an injected failure to test the public CLI boundary.
        def failed(*args, **kwargs):
            raise Exception("password=do-not-print-this-secret")

        monkeypatch.setattr("ahatadb.cli.validate_server", failed)
        assert (
            main(
                [
                    "validate-server",
                    "--engine",
                    engine,
                    "--namespace",
                    "safe_name",
                    "--connection-env",
                    key,
                ]
            )
            == 2
        )
        assert "do-not-print-this-secret" not in capsys.readouterr().err
    else:
        with pytest.raises(ServerError) as caught:
            Session(engine, connection_env=key)
        assert "do-not-print-this-secret" not in str(caught.value)


def test_native_preflight_rejects_unrepresentable_values_before_connection(snapshot):
    country = next(t for t in snapshot.tables if t.spec.name == "core_country")
    nul = TableData(country.spec, (replace(country.rows[0], country_name="bad\x00text"),))
    for engine in ENGINES:
        with pytest.raises(ValueError, match="NUL"):
            portable_values((nul,), engine)
    contact = next(t for t in snapshot.tables if t.spec.name == "core_contact_point")
    oversized = TableData(contact.spec, (replace(contact.rows[0], contact_value="界" * 192),))
    with pytest.raises(ValueError, match="191 characters"):
        portable_values((oversized,), "mysql")
    portable_values((oversized,), "postgresql")


def test_native_source_schema_identity_is_checked(snapshot):
    identities = dict(snapshot.identities)
    identities["schema_sha256"] = "0" * 64
    with pytest.raises(ValidationError, match="different Core schema"):
        project(replace(snapshot, identities=tuple(sorted(identities.items()))), "core")


def test_native_preflight_does_not_open_a_sqlite_database(snapshot, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("native projection must not open SQLite")

    monkeypatch.setattr("ahatadb.backends.sqlite.connect", forbidden)
    for engine in ENGINES:
        portable_values(snapshot.tables, engine)


@pytest.mark.parametrize("engine", ENGINES)
def test_regexp_bounds_do_not_depend_on_backslash_check_reparsing(engine):
    result = expression("country_code GLOB '[A-Z][A-Z]'", engine)
    assert "GLOB" not in result
    assert "(?s)^[A-Z][A-Z]$(?!.)" in result
    assert "\\A" not in result and "\\z" not in result


def test_schema_catalogue_covers_every_authored_check():
    objects, tables, _ = catalogue()
    count = sum(len(checks(t["sql"])) for t in tables.values())
    assert count > 0
    for engine in ENGINES:
        generated = "".join(render(engine).values())
        # Every original CHECK is emitted, plus the native completion singleton.
        assert generated.count(" CHECK (") == count + 1
        assert sum(o["type"] == "trigger" for o in objects) == 90
