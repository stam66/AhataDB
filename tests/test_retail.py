import json
import random
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ahatadb.backends.sqlite import connect, validate_database
from ahatadb.build import core as builder
from ahatadb.cli import main
from ahatadb.config import ConfigurationError, load_config
from ahatadb.generators.core import generate_core
from ahatadb.generators.retail import generate_retail
from ahatadb.model.core import TABLES as CORE_TABLES
from ahatadb.model.snapshot import TableData, read_snapshot, write_snapshot
from ahatadb.resources import sha256
from ahatadb.retail_config import RetailConfig, load_retail_config
from ahatadb.validation import ValidationError, validate_source


@pytest.fixture(scope="session")
def retail_source(snapshot):
    return generate_retail(snapshot, load_retail_config())


@pytest.fixture
def retail_db(retail_source, tmp_path):
    path = tmp_path / "AhataRetail.sqlite"
    builder.build_retail(retail_source, path)
    return path


def test_scenario_coverage_and_core_immutability(retail_source, snapshot):
    assert retail_source.tables[: len(CORE_TABLES)] == snapshot.tables
    rows = retail_source.row_maps()
    assert {r["order_status"] for r in rows["retail_order"]} == {
        "pending",
        "cancelled",
        "partially_fulfilled",
        "fulfilled",
    }
    assert {r["rate_basis_points"] for r in rows["retail_order_item_discount"]} == {500, 1000, 2000}
    assert {r["currency_code"] for r in rows["retail_invoice"]} == {"EUR", "GBP", "JPY", "USD"}
    kinds = {r["party_id"]: r["party_kind"] for r in rows["core_party"]}
    assert {kinds[r["party_id"]] for r in rows["retail_customer"]} == {"person", "organisation"}
    assert any(r["received_on"] is None for r in rows["retail_return"])
    assert any(r["restock_quantity"] > 0 for r in rows["retail_return_item"])
    assert any(r["restock_quantity"] == 0 for r in rows["retail_return_item"])
    assert rows["retail_refund"]
    assert any(r["discount_minor"] > 0 and r["tax_minor"] > 0 for r in rows["retail_order_item"])


def test_every_currency_has_unpaid_partial_and_fully_paid_invoices(retail_db):
    with closing(connect(retail_db, read_only=True)) as connection:
        for currency in ("EUR", "GBP", "JPY", "USD"):
            rows = connection.execute(
                "SELECT total_minor, paid_minor FROM vw_retail_invoice_balance "
                "WHERE currency_code = ?",
                (currency,),
            ).fetchall()
            assert any(row["paid_minor"] == 0 for row in rows)
            assert any(0 < row["paid_minor"] < row["total_minor"] for row in rows)
            assert any(row["paid_minor"] == row["total_minor"] for row in rows)


def test_distribution_projection_preserves_global_identity_and_core(
    retail_source, retail_db, tmp_path
):
    core_path = tmp_path / "AhataCore.sqlite"
    report = builder.build_core(retail_source, core_path)
    assert (
        report["dataset_id"]
        == validate_database(retail_db)["dataset_id"]
        == retail_source.dataset_id
    )
    with (
        closing(connect(core_path, read_only=True)) as core,
        closing(connect(retail_db, read_only=True)) as retail,
    ):
        for spec in CORE_TABLES:
            order = ", ".join(spec.primary_key)
            assert list(
                map(tuple, core.execute(f"SELECT * FROM {spec.name} ORDER BY {order}"))
            ) == list(map(tuple, retail.execute(f"SELECT * FROM {spec.name} ORDER BY {order}")))
        assert (
            core.execute(
                "SELECT count(*) FROM sqlite_master WHERE name LIKE '%retail%'"
            ).fetchone()[0]
            == 0
        )
        assert (
            core.execute("SELECT source_manifest_json FROM meta_build").fetchone()[0]
            == retail.execute("SELECT source_manifest_json FROM meta_build").fetchone()[0]
        )
        assert list(
            map(tuple, retail.execute("SELECT * FROM meta_module ORDER BY module_name"))
        ) == [("core", "0.2.0"), ("retail", "0.1.0")]


def test_retail_snapshot_roundtrip_and_tampering(retail_source, tmp_path):
    directory = tmp_path / "source"
    write_snapshot(retail_source, directory)
    assert read_snapshot(directory) == retail_source
    data = directory / "retail_product.jsonl"
    data.write_bytes(data.read_bytes().replace(b"fictional product", b"altered product"))
    with pytest.raises(ValueError, match="hashes do not match"):
        read_snapshot(directory)


@pytest.mark.parametrize(
    "changes",
    [
        {"orders": -1},
        {"orders": True},
        {"orders": 1_000_000_000},
        {"order_window_days": 0},
        {"order_window_days": 3651},
        {"customers": 0},
        {"products": 0},
        {"categories": 0},
        {"suppliers": 0},
        {"warehouses": 0},
    ],
)
def test_invalid_retail_config(changes):
    with pytest.raises(ConfigurationError):
        replace(load_retail_config(), **changes)


@pytest.mark.parametrize("changes", [{"customers": 48}, {"suppliers": 48}, {"warehouses": 9}])
def test_retail_capacity_is_checked_before_generation(snapshot, changes):
    with pytest.raises(ConfigurationError, match="exceed"):
        generate_retail(snapshot, replace(load_retail_config(), **changes))


@settings(max_examples=10, deadline=None)
@given(
    seed=st.integers(min_value=0, max_value=10000),
    orders=st.integers(0, 15),
    product_count=st.integers(0, 5),
)
def test_small_random_sources_remain_consistent(seed, orders, product_count):
    core = generate_core(
        replace(
            load_config(),
            seed=seed,
            people=5,
            employees=2,
            organisations=2,
            departments=2,
            locations=2,
        )
    )
    products = max(1, product_count) if orders else product_count
    config = RetailConfig(
        3 if orders else 0,
        1 if products else 0,
        1 if products else 0,
        products,
        1 if products else 0,
        orders,
        60,
    )
    result = generate_retail(core, config)
    validate_source(result)
    assert len(result.row_maps()["retail_order"]) == orders


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE retail_order_item SET quantity = 0 WHERE order_item_id = 1",
        "UPDATE retail_order_item SET tax_rate_basis_points = 10001 WHERE order_item_id = 1",
        "UPDATE retail_order SET total_minor = total_minor + 1 WHERE order_id = 1",
        "UPDATE retail_invoice SET currency_code = 'JPY' WHERE currency_code != 'JPY'",
        "UPDATE retail_payment_allocation SET currency_code = 'JPY' WHERE currency_code != 'JPY'",
        "UPDATE retail_shipment SET warehouse_id = 2 WHERE shipment_id = 1",
        "UPDATE retail_warehouse SET location_id = 3 WHERE warehouse_id = 1",
        "INSERT INTO retail_product_supplier VALUES (1, 3, 'OTHER', 1)",
        "UPDATE retail_category SET parent_category_id = 3 WHERE category_id = 1",
        "UPDATE retail_inventory_movement SET quantity_delta = 1 WHERE movement_kind = 'shipment'",
        "UPDATE retail_return_item SET invoice_item_id = 79 WHERE return_item_id = 1",
        "UPDATE retail_order_item SET order_item_id = 99999 WHERE order_item_id = 1",
        "DELETE FROM retail_order WHERE order_id = 1",
    ],
)
def test_retail_sql_constraints_reject_invalid_writes(retail_db, sql):
    with closing(connect(retail_db)) as connection, pytest.raises(sqlite3.IntegrityError):
        connection.execute(sql)


@pytest.mark.parametrize(
    "sql,error",
    [
        (
            "UPDATE retail_shipment_item SET quantity = quantity + 10 WHERE shipment_item_id = 1",
            "overshipment",
        ),
        (
            "UPDATE retail_invoice_item SET quantity = quantity + 1 WHERE invoice_item_id = 1",
            "billed quantity",
        ),
        (
            "UPDATE retail_payment SET amount_minor = 1 WHERE payment_id = 1",
            "overallocated payment",
        ),
        (
            "UPDATE retail_payment_allocation SET amount_minor = amount_minor + 1 "
            "WHERE payment_id = 1",
            "overallocated|overpaid",
        ),
        (
            "UPDATE retail_return_item SET quantity = quantity + 10 WHERE return_item_id = 1",
            "return quantity",
        ),
        (
            "UPDATE retail_return_item SET restock_quantity = 1 WHERE return_item_id = 1",
            "pending return",
        ),
        (
            "UPDATE retail_credit_note_item SET subtotal_minor = subtotal_minor + 1, "
            "total_minor = total_minor + 1 "
            "WHERE credit_note_item_id = 1",
            "component allocation|header/line",
        ),
        ("UPDATE retail_refund SET amount_minor = 999999 WHERE refund_id = 1", "exceeds"),
        (
            "UPDATE retail_refund SET refunded_on = '1900-01-01' WHERE refund_id = 1",
            "premature refund",
        ),
        (
            "DELETE FROM retail_inventory_movement WHERE shipment_item_id = 1",
            "missing shipment movement",
        ),
        (
            "UPDATE retail_inventory_movement SET warehouse_id = 2 WHERE shipment_item_id = 1",
            "shipment quantity/warehouse",
        ),
        (
            "UPDATE retail_order SET billing_address_id = 1000000001 WHERE order_id = 1",
            "address does not belong",
        ),
        ("UPDATE retail_order SET ordered_on = '2025-02-30' WHERE order_id = 1", "calendar date"),
        (
            "UPDATE retail_discount SET starts_on = '2010-01-01', ends_on = '2011-01-01'",
            "outside validity",
        ),
        (
            "DELETE FROM retail_product_price WHERE product_id = 1",
            "requires at least one price|no catalogue price",
        ),
        (
            "UPDATE retail_credit_note_item SET return_item_id = 1 WHERE credit_note_item_id = 1",
            "incorrect return/invoice",
        ),
    ],
)
def test_retail_validator_catches_cross_row_inconsistency(retail_db, sql, error):
    with closing(connect(retail_db)) as connection:
        connection.execute(sql)
    with pytest.raises(ValidationError, match=error):
        validate_database(retail_db, check_digests=False)


def test_negative_running_stock_is_detected(retail_db):
    with closing(connect(retail_db)) as connection:
        pair = connection.execute(
            "SELECT warehouse_id, product_id FROM retail_inventory_movement "
            "WHERE movement_kind = 'shipment' GROUP BY warehouse_id, product_id "
            "HAVING sum(quantity_delta) < -1 LIMIT 1"
        ).fetchone()
        connection.execute(
            "UPDATE retail_inventory_movement SET quantity_delta = 1 "
            "WHERE movement_kind = 'opening' AND warehouse_id = ? AND product_id = ?",
            tuple(pair),
        )
    with pytest.raises(ValidationError, match="negative running inventory"):
        validate_database(retail_db, check_digests=False)


def test_refund_cannot_draw_on_unallocated_cash_even_for_same_customer_currency(retail_db):
    with closing(connect(retail_db)) as connection:
        refund = connection.execute("SELECT * FROM retail_refund WHERE refund_id = 1").fetchone()
        connection.execute(
            "INSERT INTO retail_payment VALUES (999, ?, ?, '1900-01-01', 999999, 'cash')",
            (refund["customer_id"], refund["currency_code"]),
        )
        connection.execute("UPDATE retail_refund SET payment_id = 999 WHERE refund_id = 1")
    with pytest.raises(ValidationError, match="original invoice payment allocation"):
        validate_database(retail_db, check_digests=False)


def test_category_insert_and_three_node_update_cycles_rejected(retail_db):
    with closing(connect(retail_db)) as connection:
        connection.execute(
            "UPDATE retail_category SET parent_category_id = 2 WHERE category_id = 3"
        )
        with pytest.raises(sqlite3.IntegrityError, match="hierarchy cycle"):
            connection.execute(
                "UPDATE retail_category SET parent_category_id = 3 WHERE category_id = 1"
            )
        with pytest.raises(sqlite3.IntegrityError, match="hierarchy cycle"):
            connection.execute("INSERT INTO retail_category VALUES (999, 'SELF', 'Self', 999)")


def test_documented_views_reconcile_and_do_not_multiply_rows(retail_db):
    with closing(connect(retail_db, read_only=True)) as connection:
        assert (
            connection.execute("SELECT count(*) FROM vw_retail_order_summary").fetchone()[0] == 50
        )
        assert (
            connection.execute("SELECT count(*) FROM vw_retail_invoice_balance").fetchone()[0] == 40
        )
        assert (
            connection.execute("SELECT count(*) FROM vw_retail_inventory_balance").fetchone()[0]
            == 60
        )
        assert (
            connection.execute(
                "SELECT min(quantity_on_hand) FROM vw_retail_inventory_balance"
            ).fetchone()[0]
            >= 0
        )
        balances = connection.execute(
            "SELECT balance_minor FROM vw_retail_invoice_balance"
        ).fetchall()
        assert any(row[0] > 0 for row in balances)  # Unpaid/partially paid.
        assert any(row[0] == 0 for row in balances)
        assert any(row[0] < 0 for row in balances)  # A credit awaiting its remaining refund.
        plan = connection.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM retail_order_item WHERE order_id=3"
        ).fetchall()
        assert any("SEARCH" in row["detail"] for row in plan)


def test_cash_view_counts_unallocated_receipts_without_multiplication(retail_db):
    with closing(connect(retail_db, read_only=True)) as connection:
        had_unallocated = False
        for row in connection.execute("SELECT * FROM vw_retail_sales_by_currency"):
            code = row["currency_code"]
            received = (
                connection.execute(
                    "SELECT sum(amount_minor) FROM retail_payment WHERE currency_code = ?", (code,)
                ).fetchone()[0]
                or 0
            )
            allocated = (
                connection.execute(
                    "SELECT sum(amount_minor) FROM retail_payment_allocation "
                    "WHERE currency_code = ?",
                    (code,),
                ).fetchone()[0]
                or 0
            )
            refunded = (
                connection.execute(
                    "SELECT sum(amount_minor) FROM retail_refund WHERE currency_code = ?", (code,)
                ).fetchone()[0]
                or 0
            )
            assert row["received_cash_minor"] == received
            assert row["unallocated_cash_minor"] == received - allocated
            assert row["net_cash_minor"] == received - refunded
            assert row["net_allocated_cash_minor"] == allocated - refunded
            had_unallocated |= received > allocated
        assert had_unallocated


def test_failed_retail_build_preserves_existing_file(retail_source, retail_db, monkeypatch):
    before = retail_db.read_bytes()

    def fail(_connection):
        raise ValidationError(["deliberate Retail failure"])

    monkeypatch.setattr(builder, "validate_connection", fail)
    with pytest.raises(ValidationError, match="deliberate"):
        builder.build_retail(retail_source, retail_db, overwrite=True)
    assert retail_db.read_bytes() == before
    assert not list(retail_db.parent.glob(".ahatadb-*"))


def test_retail_cli_export_both_projections_and_invalid_combinations(tmp_path, capsys):
    source = tmp_path / "source"
    assert main(["snapshot", "--module", "retail", "--output", str(source)]) == 0
    dataset_id = json.loads(capsys.readouterr().out)["dataset_id"]
    for module in ("core", "retail"):
        path = tmp_path / f"{module}.sqlite"
        assert (
            main(
                ["build", "--module", module, "--from-snapshot", str(source), "--output", str(path)]
            )
            == 0
        )
        assert json.loads(capsys.readouterr().out)["dataset_id"] == dataset_id
        assert main(["validate", str(path)]) == 0
        assert json.loads(capsys.readouterr().out)["valid"]
    with pytest.raises(SystemExit):
        main(["build", "--orders", "5"])
    with pytest.raises(SystemExit):
        main(["build", "--from-snapshot", str(source), "--products", "5"])


def test_retail_empty_orders_default_filename_and_custom_profile(tmp_path, monkeypatch, capsys):
    config = tmp_path / "retail.toml"
    config.write_text(
        "customers=0\nsuppliers=0\ncategories=0\nproducts=0\nwarehouses=0\norders=0\norder_window_days=1\n"
    )
    monkeypatch.chdir(tmp_path)
    assert main(["build", "--module", "retail", "--retail-config", str(config)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["distribution"] == "AhataRetail"
    assert report["row_counts"]["retail_order"] == 0
    assert Path("databases/AhataRetail.sqlite").exists()


def test_core_source_cannot_be_mislabelled_as_retail(snapshot, tmp_path):
    with pytest.raises(ValueError, match="Retail source"):
        builder.build_retail(snapshot, tmp_path / "bad.sqlite")


def test_legacy_snapshot_requires_explicit_regeneration(tmp_path):
    (tmp_path / "manifest.json").write_text('{"snapshot_version":1,"core_schema_version":"0.1.0"}')
    with pytest.raises(ValueError, match="regenerate"):
        read_snapshot(tmp_path)


def test_retail_is_independent_of_global_random_state(retail_source, snapshot):
    random.seed(998877)
    assert generate_retail(snapshot, load_retail_config()) == retail_source


def test_retail_documented_queries_execute(retail_db):
    examples = Path(__file__).resolve().parents[1] / "docs/retail-examples.sql"
    with closing(connect(retail_db, read_only=True)) as connection:
        statement = ""
        for line in examples.read_text().splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                assert connection.execute(statement).fetchall()
                statement = ""


def test_legacy_database_reports_regeneration_instruction(database):
    with closing(connect(database)) as connection:
        connection.execute("PRAGMA user_version=1")
    with pytest.raises(ValidationError, match="regenerate"):
        validate_database(database)


def test_invalid_source_money_type_fails_before_output(retail_source, tmp_path):
    tables = tuple(
        TableData(t.spec, (replace(t.rows[0], subtotal_minor="bad"), *t.rows[1:]))
        if t.spec.name == "retail_order_item"
        else t
        for t in retail_source.tables
    )
    invalid = replace(retail_source, tables=tables)
    with pytest.raises(ValidationError, match="wrong logical type"):
        builder.build_retail(invalid, tmp_path / "bad.sqlite")
    assert not (tmp_path / "bad.sqlite").exists()


def test_invalid_manifest_object_is_a_validation_error(retail_db):
    with closing(connect(retail_db)) as connection:
        connection.execute(
            "UPDATE meta_build SET source_manifest_json = 'null', dataset_id = ?",
            (sha256(b"null"),),
        )
    with pytest.raises(ValidationError, match="manifest object"):
        validate_database(retail_db)


def test_prices_are_plausible_in_each_currency(retail_source):
    rows = retail_source.row_maps()
    digits = {r["currency_code"]: r["minor_unit_digits"] for r in rows["core_currency"]}
    assert "JPY" in digits and digits["JPY"] == 0
    for price in rows["retail_product_price"]:
        major = price["unit_price_minor"] / 10 ** digits[price["currency_code"]]
        low, high = (500, 15100) if price["currency_code"] == "JPY" else (5, 151)
        assert low <= major < high
