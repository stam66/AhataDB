"""Opt-in local-server conformance. No external host or existing namespace is used."""

import json
import os
import uuid
from contextlib import closing, contextmanager
from dataclasses import replace

import pytest

from ahatadb.backends.server import CONNECTION_ENV, Session
from ahatadb.backends.sqlite import connect, tables_from_connection
from ahatadb.build import server as native
from ahatadb.build.set import build_set
from ahatadb.distributions import DISTRIBUTIONS
from ahatadb.generators.health import generate_health
from ahatadb.generators.integration import generate_integration
from ahatadb.generators.media import generate_media
from ahatadb.generators.retail import generate_retail
from ahatadb.health_config import load_health_config
from ahatadb.media_config import load_media_config
from ahatadb.resources import canonical_json
from ahatadb.retail_config import load_retail_config
from ahatadb.validation import ValidationError

pytestmark = pytest.mark.native


@contextmanager
def constraint_error(session):
    if session.engine == "postgresql":
        import psycopg

        with pytest.raises(psycopg.IntegrityError):
            yield
    else:
        import pymysql

        with pytest.raises((pymysql.IntegrityError, pymysql.OperationalError)) as caught:
            yield
        assert caught.value.args[0] in {1062, 1451, 1452, 1644, 3819, 4025}


@pytest.fixture(scope="module")
def source(snapshot):
    return generate_integration(
        generate_health(
            generate_media(generate_retail(snapshot, load_retail_config()), load_media_config()),
            load_health_config(),
        )
    )


@pytest.fixture(scope="module")
def sqlite_files(source, tmp_path_factory):
    root = tmp_path_factory.mktemp("native-sqlite-reference") / "six"
    build_set(source, root)
    return root


def local_test_connection(engine):
    if os.environ.get("AHATADB_TEST_SERVERS") != "1" or not os.environ.get(CONNECTION_ENV[engine]):
        pytest.skip(
            "native servers are opt-in; set AHATADB_TEST_SERVERS=1 and local connection settings"
        )
    if engine == "postgresql":
        psycopg = pytest.importorskip("psycopg")
        options = psycopg.conninfo.conninfo_to_dict(os.environ[CONNECTION_ENV[engine]])
        host = options.get("host", "")
        assert not options.get("hostaddr") or options["hostaddr"] in {"127.0.0.1", "::1"}
    else:
        pytest.importorskip("pymysql")
        options = json.loads(os.environ[CONNECTION_ENV[engine]])
        host = options.get("unix_socket") or options.get("host", "")
    assert all(
        item.startswith("/") or item in {"127.0.0.1", "::1", "localhost"}
        for item in host.split(",")
    ), "live tests require local endpoints"


@pytest.fixture(scope="module", params=("postgresql", "mysql", "mariadb"))
def server_set(request, source):
    engine = request.param
    local_test_connection(engine)
    prefix = "test_" + uuid.uuid4().hex[:12]
    report = native.build_server_set(source, engine, prefix)
    yield engine, {k: f"{prefix}_{k}" for k in DISTRIBUTIONS}, report
    with closing(Session(engine)) as session:
        for row in reversed(report["distributions"]):
            session.drop_owned(row["namespace"])


@pytest.fixture
def transaction(server_set):
    engine, names, _ = server_set
    with closing(Session(engine)) as session:
        session.use(names["all"])
        if engine != "postgresql":
            session.connection.begin()
        yield session
        session.connection.rollback()


def test_exact_rows_and_source_identity_for_all_six(server_set, source, sqlite_files):
    engine, names, report = server_set
    assert report["dataset_id"] == source.dataset_id
    assert len(report["distributions"]) == 6
    for key, selected in DISTRIBUTIONS.items():
        assert native.validate_server(engine, names[key])["valid"]
        with (
            closing(Session(engine)) as session,
            closing(connect(sqlite_files / selected.filename, read_only=True)) as sqlite,
        ):
            session.use(names[key])
            assert native.table_data(session, selected.modules) == tables_from_connection(
                sqlite, modules=selected.modules
            )


def test_all_view_columns_and_results_match_sqlite(server_set, sqlite_files):
    engine, names, _ = server_set
    for key, selected in DISTRIBUTIONS.items():
        with (
            closing(Session(engine)) as session,
            closing(connect(sqlite_files / selected.filename, read_only=True)) as sqlite,
        ):
            session.use(names[key])
            for view in session.objects()["views"]:
                query = f"SELECT * FROM {view}"
                cursor = sqlite.execute(query)
                expected_names = [c[0] for c in cursor.description]
                expected = sorted(
                    canonical_json([native.view_value(v) for v in row]) for row in cursor.fetchall()
                )
                actual = session.rows(query)
                if actual:
                    assert list(actual[0]) == expected_names, (engine, key, view)
                assert native.view_rows(session, view) == expected, (engine, key, view)


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE core_party SET party_kind='organisation' WHERE party_kind='person'",
        (
            "UPDATE core_person SET party_id=999999999 WHERE party_id=(SELECT "
            "min(person_party_id) FROM health_patient)"
        ),
        "INSERT INTO core_country VALUES ('aa','invalid lower case')",
        "INSERT INTO core_country VALUES ('ZZ' || chr(10),'invalid suffix')",
        "UPDATE core_address SET latitude=100",
        "UPDATE retail_order_item SET quantity=0",
        "UPDATE health_appointment SET appointment_status='cancelled' WHERE appointment_id=1",
        "UPDATE health_encounter SET patient_id=999999 WHERE encounter_id=1",
        "UPDATE integration_product_asset SET is_primary=1 WHERE product_id=1",
        "UPDATE media_asset SET asset_kind='audio' WHERE asset_id=1",
    ],
)
def test_native_negative_constraints_and_triggers(transaction, sql):
    if "chr(10)" in sql:
        sql = "INSERT INTO core_country VALUES (%s,%s)"
        params = ("ZZ\n", "invalid suffix")
    else:
        params = None
    with constraint_error(transaction):
        transaction.execute(sql, params)


@pytest.mark.parametrize(
    "table,key,parent",
    [
        ("core_organisation", "party_id", "parent_organisation_id"),
        ("core_department", "department_id", "parent_department_id"),
        ("core_employee", "employee_id", "manager_employee_id"),
        ("retail_category", "category_id", "parent_category_id"),
    ],
)
def test_native_hierarchy_cycles_rejected(transaction, table, key, parent):
    child = transaction.rows(
        f"SELECT {key},{parent} FROM {table} WHERE {parent} IS NOT NULL ORDER BY {key}"
    )[0]
    with constraint_error(transaction):
        transaction.execute(
            f"UPDATE {table} SET {parent}=%s WHERE {key}=%s", (child[key], child[parent])
        )


def test_native_derivative_cycle_rejected(transaction):
    children = transaction.rows(
        "SELECT representation_id FROM media_representation WHERE asset_id=1 AND "
        "representation_role!='original' ORDER BY representation_id"
    )
    a, b = [r["representation_id"] for r in children]
    transaction.execute(
        "UPDATE media_representation SET parent_representation_id=%s WHERE representation_id=%s",
        (b, a),
    )
    with constraint_error(transaction):
        transaction.execute(
            (
                "UPDATE media_representation SET parent_representation_id=%s WHERE "
                "representation_id=%s"
            ),
            (a, b),
        )


def test_native_partial_uniqueness_allows_nonprimary_but_one_primary(transaction):
    transaction.execute("INSERT INTO core_country_currency VALUES ('DE','USD',0)")
    transaction.execute("INSERT INTO core_country_currency VALUES ('DE','GBP',0)")
    with constraint_error(transaction):
        transaction.execute(
            "UPDATE core_country_currency SET is_primary=1 WHERE country_code='DE' AND "
            "currency_code='USD'"
        )


def test_unicode_binary_equality_and_64_bit_ids(transaction):
    identity = 2**40 + 123
    text = "É Ω 東京 😀 e\u0301"
    transaction.execute("INSERT INTO core_party VALUES (%s,'person',%s,1)", (identity, text))
    assert (
        transaction.rows("SELECT display_name FROM core_party WHERE party_id=%s", (identity,))[0][
            "display_name"
        ]
        == text
    )
    party = transaction.rows("SELECT party_id FROM core_person ORDER BY party_id")[0]["party_id"]
    for i, value in enumerate(
        (
            "Case@example.test",
            "case@example.test",
            "é@example.test",
            "e\u0301@example.test",
            "case@example.test ",
        )
    ):
        transaction.execute(
            "INSERT INTO core_contact_point VALUES (%s,%s,'email',%s,NULL,0)",
            (identity + i, party, value),
        )
    assert (
        len(
            transaction.rows(
                "SELECT contact_point_id FROM core_contact_point WHERE contact_point_id>=%s",
                (identity,),
            )
        )
        == 5
    )


def test_semantic_checks_continue_after_edits(transaction):
    transaction.execute("UPDATE health_lab_result SET abnormal_flag='normal' WHERE lab_result_id=1")
    with pytest.raises(ValidationError, match="flag/reference"):
        native.validate_session(transaction, check_digests=False)


def test_blob_hash_integrity_after_edits(transaction):
    digest = transaction.rows("SELECT content_sha256 FROM media_blob ORDER BY content_sha256")[0][
        "content_sha256"
    ]
    transaction.execute(
        "UPDATE media_blob SET content=%s WHERE content_sha256=%s", (b"changed", digest)
    )
    with pytest.raises(ValidationError, match="hash/length"):
        native.validate_session(transaction, check_digests=False)


def test_lite_rejects_even_valid_payload(server_set):
    engine, names, _ = server_set
    with closing(Session(engine)) as session:
        session.use(names["all"])
        blob = session.rows(
            "SELECT content_sha256,content FROM media_blob ORDER BY content_sha256"
        )[0]
        session.use(names["lite"])
        if engine != "postgresql":
            session.connection.begin()
        try:
            session.execute(
                "INSERT INTO media_blob VALUES (%s,%s)",
                (blob["content_sha256"], bytes(blob["content"])),
            )
            with pytest.raises(ValidationError, match="zero BLOB"):
                native.validate_session(session, check_digests=False)
        finally:
            session.connection.rollback()


def test_existing_namespace_is_never_replaced(server_set, source):
    engine, names, _ = server_set
    with pytest.raises(FileExistsError):
        native.build_server(source, engine, names["all"])
    assert native.validate_server(engine, names["all"])["dataset_id"] == source.dataset_id


def test_failed_build_cleans_only_its_new_namespace(server_set, snapshot, monkeypatch):
    engine, names, _ = server_set
    name = "failure_" + uuid.uuid4().hex[:12]

    def failed(*args, **kwargs):
        raise RuntimeError("injected load failure")

    with monkeypatch.context() as patch:
        patch.setattr(Session, "many", failed)
        with pytest.raises(RuntimeError, match="injected load"):
            native.build_server(snapshot, engine, name, "core")
    with closing(Session(engine)) as session:
        assert not session.exists(name)
        assert session.exists(names["all"])


def test_schema_body_changes_detected_with_same_view_name(server_set, snapshot):
    engine, _, _ = server_set
    name = "catalogue_" + uuid.uuid4().hex[:12]
    native.build_server(snapshot, engine, name, "core")
    with closing(Session(engine)) as session:
        try:
            session.use(name)
            session.execute(
                "CREATE OR REPLACE VIEW vw_core_organisation_tree AS WITH RECURSIVE "
                "tree(organisation_id,parent_organisation_id,root_organisation_id,depth) AS "
                "(SELECT party_id,parent_organisation_id,party_id,0 FROM core_organisation "
                "WHERE parent_organisation_id IS NULL UNION ALL SELECT "
                "o.party_id,o.parent_organisation_id,t.root_organisation_id,t.depth+1 FROM "
                "core_organisation o JOIN tree t ON "
                "o.parent_organisation_id=t.organisation_id) SELECT * FROM tree WHERE "
                "depth=0"
            )
            session.connection.commit()
            with pytest.raises(ValidationError, match="catalogue"):
                native.validate_server(engine, name, check_digests=False)
        finally:
            session.drop_owned(name)


def test_no_asset_full_source_remains_relationally_usable(server_set, snapshot):
    engine, _, _ = server_set
    source = generate_integration(
        generate_health(
            generate_media(
                generate_retail(snapshot, load_retail_config()),
                replace(
                    load_media_config(),
                    assets=0,
                    organisation_avatars=0,
                    formal_portraits=0,
                    casual_portraits=0,
                ),
            ),
            load_health_config(),
        )
    )
    name = "empty_media_" + uuid.uuid4().hex[:12]
    report = native.build_server(source, engine, name)
    try:
        assert report["row_counts"]["media_blob"] == 0
        assert report["row_counts"]["integration_product_asset"] == 0
        assert native.validate_server(engine, name)["valid"]
    finally:
        with closing(Session(engine)) as session:
            session.drop_owned(name)


def test_disabled_mysql_check_enforcement_is_detected(server_set, snapshot):
    engine, _, _ = server_set
    if engine != "mysql":
        pytest.skip("per-constraint NOT ENFORCED is a MySQL capability")
    name = "check_state_" + uuid.uuid4().hex[:12]
    native.build_server(snapshot, engine, name, "core")
    with closing(Session(engine)) as session:
        try:
            session.use(name)
            session.execute("ALTER TABLE core_address ALTER CHECK ck_core_address_5 NOT ENFORCED")
            with pytest.raises(ValidationError, match="enforcement"):
                native.validate_server(engine, name, check_digests=False)
        finally:
            session.drop_owned(name)
