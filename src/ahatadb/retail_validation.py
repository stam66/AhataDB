"""Retail relational, money, fulfilment and stock reconciliation independent of SQL."""

import json
import re
from collections import Counter, defaultdict
from datetime import date

from ahatadb.model import retail as m
from ahatadb.money import MAX_MONEY, allocate_minor, rate_amount
from ahatadb.resources import canonical_json
from ahatadb.retail_config import RetailConfig
from ahatadb.validation import ValidationError, _cycles, config_from_json

AMOUNTS = ("subtotal_minor", "discount_minor", "tax_minor", "total_minor")


def _amounts(row):
    return tuple(row[key] for key in AMOUNTS)


def _allocated(row, quantity, total_quantity, offset=0):
    parts = [
        allocate_minor(row[key], quantity, total_quantity, offset=offset) for key in AMOUNTS[:3]
    ]
    return (*parts, parts[0] - parts[1] + parts[2])


def validate_retail_rows(tables: dict[str, list[dict]], as_of_date: date):
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    for spec in m.TABLES:
        rows = tables[spec.name]
        for row in rows:
            require(set(row) == set(spec.columns), f"{spec.name}: column inventory mismatch")
            if errors:
                raise ValidationError(errors)
            for column in spec.schema()["columns"]:
                key, value = column["name"], row[column["name"]]
                if value is None:
                    require(column["nullable"], f"{spec.name}.{key}: required value is NULL")
                    continue
                expected = {"integer": int, "text": str, "real": float}[column["type"]]
                require(type(value) is expected, f"{spec.name}.{key}: wrong logical type")
                if type(value) is not expected:
                    continue
                if expected is int:
                    require(-(2**63) <= value < 2**63, f"{spec.name}.{key}: integer range")
                if key.endswith("_id"):
                    require(value > 0, f"{spec.name}.{key}: ID must be positive")
                if expected is str:
                    require(bool(value.strip()), f"{spec.name}.{key}: blank text")
                if key.startswith("is_"):
                    require(value in (0, 1), f"{spec.name}.{key}: invalid flag")
                if key.endswith("_minor"):
                    require(0 <= value <= MAX_MONEY, f"{spec.name}.{key}: money range")
                if key == "amount_minor":
                    require(value > 0, f"{spec.name}: payment/allocation/refund must be positive")
                if key.endswith("basis_points"):
                    require(0 <= value <= 10000, f"{spec.name}: invalid basis points")
                if key in {"quantity", "line_number"}:
                    require(1 <= value <= 1000, f"{spec.name}: quantity/line number range")
                if key in m.ENUMS:
                    require(value in m.ENUMS[key], f"{spec.name}: invalid {key}")
                if key.endswith("_on"):
                    try:
                        parsed = date.fromisoformat(value)
                        require(parsed.isoformat() == value, f"{spec.name}: noncanonical date")
                        if key not in {"ends_on", "due_on"}:
                            require(parsed <= as_of_date, f"{spec.name}: future event date")
                    except ValueError:
                        errors.append(f"{spec.name}: invalid calendar date")
            if errors:
                raise ValidationError(errors)
            if "subtotal_minor" in row:
                require(
                    row["discount_minor"] <= row["subtotal_minor"]
                    and row["total_minor"]
                    == row["subtotal_minor"] - row["discount_minor"] + row["tax_minor"],
                    f"{spec.name}: amount arithmetic",
                )
        if errors:
            raise ValidationError(errors)
        for key in (spec.primary_key, *m.UNIQUE_KEYS.get(spec.name, ())):
            values = [tuple(row[k] for k in key) for row in rows]
            # SQLite UNIQUE permits several NULL values; primary keys do not contain NULLs.
            values = [value for value in values if None not in value]
            require(len(set(values)) == len(values), f"{spec.name}: duplicate key {key}")
    indexes = {}
    for child, cols, parent, pcols in m.FOREIGN_KEYS:
        index = (parent, pcols)
        if index not in indexes:
            indexes[index] = {tuple(row[c] for c in pcols) for row in tables[parent]}
        for row in tables[child]:
            value = tuple(row[c] for c in cols)
            require(
                None in value or value in indexes[index], f"{child}: missing {parent} reference"
            )
    if errors:
        raise ValidationError(errors)

    by_id = {
        spec.name: {row[spec.primary_key[0]]: row for row in tables[spec.name]}
        for spec in m.TABLES
        if len(spec.primary_key) == 1
    }

    def get(table, key):
        return by_id[f"retail_{table}"][key]

    def group(table, key):
        result = defaultdict(list)
        for row in tables[f"retail_{table}"]:
            result[row[key]].append(row)
        return result

    def reconcile(header_table, line_table, key):
        grouped = group(line_table, key)
        for header in tables[f"retail_{header_table}"]:
            lines = grouped[header[key]]
            require(bool(lines), f"retail_{header_table}: document has no items")
            expected = tuple(sum(row[col] for row in lines) for col in AMOUNTS)
            require(
                _amounts(header) == expected, f"retail_{header_table}: header/line totals mismatch"
            )

    _cycles(
        tables["retail_category"], "category_id", "parent_category_id", errors, "retail_category"
    )
    preferred = Counter(
        row["product_id"] for row in tables["retail_product_supplier"] if row["is_preferred"]
    )
    priced = {row["product_id"] for row in tables["retail_product_price"]}
    for product in tables["retail_product"]:
        require(
            preferred[product["product_id"]] == 1, "retail_product: requires one preferred supplier"
        )
        require(product["product_id"] in priced, "retail_product: requires at least one price")
    available_prices = {
        (r["product_id"], r["currency_code"]) for r in tables["retail_product_price"]
    }
    addresses = {(r["party_id"], r["address_id"]) for r in tables["core_party_address"]}
    for order in tables["retail_order"]:
        party_id = get("customer", order["customer_id"])["party_id"]
        require(
            party_id != order["organisation_id"], "retail_order: seller cannot be its own customer"
        )
        for key in ("billing_address_id", "shipping_address_id"):
            require(
                (party_id, order[key]) in addresses,
                "retail_order: address does not belong to customer",
            )
    discounts = by_id["retail_order_item_discount"]
    for discount in tables["retail_discount"]:
        require(
            discount["starts_on"] < discount["ends_on"], "retail_discount: invalid validity period"
        )
    for line in tables["retail_order_item"]:
        order = get("order", line["order_id"])
        require(
            (line["product_id"], order["currency_code"]) in available_prices,
            "retail_order_item: no catalogue price for currency",
        )
        require(
            line["subtotal_minor"] == line["quantity"] * line["unit_price_minor"],
            "retail_order_item: quantity/price subtotal mismatch",
        )
        applied = discounts.get(line["order_item_id"])
        if applied:
            catalogue = get("discount", applied["discount_id"])
            require(
                catalogue["starts_on"] <= order["ordered_on"] < catalogue["ends_on"],
                "retail_order_item_discount: outside validity period",
            )
            # Snapshot rate is retained separately from mutable catalogue rate.
            require(
                applied["discount_minor"]
                == line["discount_minor"]
                == rate_amount(line["subtotal_minor"], applied["rate_basis_points"]),
                "retail_order_item_discount: amount/rate mismatch",
            )
        else:
            require(line["discount_minor"] == 0, "retail_order_item: missing applied discount")
        require(
            line["tax_minor"]
            == rate_amount(
                line["subtotal_minor"] - line["discount_minor"], line["tax_rate_basis_points"]
            ),
            "retail_order_item: tax rounding mismatch",
        )
    reconcile("order", "order_item", "order_id")
    shipped = group("shipment_item", "order_item_id")
    shipment_lines = group("shipment_item", "shipment_id")
    for shipment in tables["retail_shipment"]:
        require(bool(shipment_lines[shipment["shipment_id"]]), "retail_shipment: empty shipment")
        require(
            shipment["shipped_on"] >= get("order", shipment["order_id"])["ordered_on"],
            "retail_shipment: shipped before order",
        )
    ordered = group("order_item", "order_id")
    for order in tables["retail_order"]:
        quantities = [
            (line["quantity"], sum(r["quantity"] for r in shipped[line["order_item_id"]]))
            for line in ordered[order["order_id"]]
        ]
        require(all(done <= qty for qty, done in quantities), "retail_shipment_item: overshipment")
        complete = bool(quantities) and all(qty == done for qty, done in quantities)
        any_shipped = any(done > 0 for _, done in quantities)
        status = order["order_status"]
        require(
            (status in {"cancelled", "pending"} and not any_shipped)
            or (status == "fulfilled" and complete)
            or (status == "partially_fulfilled" and any_shipped and not complete),
            "retail_order: status does not match fulfilment",
        )

    billed_qty = Counter()
    for line in sorted(
        tables["retail_invoice_item"],
        key=lambda r: (
            get("invoice", r["invoice_id"])["issued_on"],
            r["invoice_id"],
            r["invoice_item_id"],
        ),
    ):
        invoice = get("invoice", line["invoice_id"])
        source = get("order_item", line["order_item_id"])
        key, quantity = line["order_item_id"], line["quantity"]
        offset = billed_qty[key]
        fulfilled = sum(
            r["quantity"]
            for r in shipped[key]
            if get("shipment", r["shipment_id"])["shipped_on"] <= invoice["issued_on"]
        )
        require(
            offset + quantity <= min(source["quantity"], fulfilled),
            "retail_invoice_item: billed quantity exceeds fulfilled quantity at issue",
        )
        if offset + quantity <= source["quantity"]:
            require(
                _amounts(line) == _allocated(source, quantity, source["quantity"], offset),
                "retail_invoice_item: component allocation mismatch",
            )
        billed_qty[key] += quantity
    reconcile("invoice", "invoice_item", "invoice_id")
    for invoice in tables["retail_invoice"]:
        require(
            invoice["due_on"]
            >= invoice["issued_on"]
            >= get("order", invoice["order_id"])["ordered_on"],
            "retail_invoice: chronology",
        )

    paid_by_invoice, allocated_by_payment, paid_pair = Counter(), Counter(), Counter()
    for allocation in tables["retail_payment_allocation"]:
        payment, invoice = (
            get("payment", allocation["payment_id"]),
            get("invoice", allocation["invoice_id"]),
        )
        require(
            payment["received_on"] >= invoice["issued_on"],
            "retail_payment: received before invoice",
        )
        amount = allocation["amount_minor"]
        paid_by_invoice[invoice["invoice_id"]] += amount
        allocated_by_payment[payment["payment_id"]] += amount
        paid_pair[payment["payment_id"], invoice["invoice_id"]] += amount
    for payment in tables["retail_payment"]:
        require(
            allocated_by_payment[payment["payment_id"]] <= payment["amount_minor"],
            "retail_payment_allocation: overallocated payment",
        )
    for invoice in tables["retail_invoice"]:
        require(
            paid_by_invoice[invoice["invoice_id"]] <= invoice["total_minor"],
            "retail_payment_allocation: overpaid invoice",
        )
    returned_qty = Counter()
    for returned in tables["retail_return"]:
        require(
            returned["received_on"] is None or returned["received_on"] >= returned["requested_on"],
            "retail_return: receipt before request",
        )
    returns_by_header = group("return_item", "return_id")
    for returned in tables["retail_return"]:
        require(bool(returns_by_header[returned["return_id"]]), "retail_return: no return items")
    for item in tables["retail_return_item"]:
        returned, invoice_line = (
            get("return", item["return_id"]),
            get("invoice_item", item["invoice_item_id"]),
        )
        require(
            returned["requested_on"] >= get("invoice", invoice_line["invoice_id"])["issued_on"],
            "retail_return: requested before invoiced fulfilment",
        )
        require(
            0 <= item["restock_quantity"] <= item["quantity"],
            "retail_return_item: restock quantity",
        )
        require(
            returned["received_on"] is not None or item["restock_quantity"] == 0,
            "retail_return_item: pending return cannot be restocked",
        )
        returned_qty[item["invoice_item_id"]] += item["quantity"]
    for key, quantity in returned_qty.items():
        require(
            quantity <= get("invoice_item", key)["quantity"],
            "retail_return_item: return quantity exceeds invoiced/fulfilled quantity",
        )

    credited_qty, credited_by_invoice = Counter(), Counter()
    for note in tables["retail_credit_note"]:
        returned = get("return", note["return_id"])
        require(
            returned["received_on"] is not None and note["issued_on"] >= returned["received_on"],
            "retail_credit_note: unreceived return or premature credit",
        )
        credited_by_invoice[note["invoice_id"]] += note["total_minor"]
    for line in sorted(
        tables["retail_credit_note_item"],
        key=lambda r: (
            get("credit_note", r["credit_note_id"])["issued_on"],
            r["credit_note_id"],
            r["credit_note_item_id"],
        ),
    ):
        note = get("credit_note", line["credit_note_id"])
        returned = get("return_item", line["return_item_id"])
        billed = get("invoice_item", returned["invoice_item_id"])
        require(
            note["return_id"] == returned["return_id"]
            and note["invoice_id"] == billed["invoice_id"],
            "retail_credit_note_item: incorrect return/invoice context",
        )
        offset, quantity = credited_qty[billed["invoice_item_id"]], returned["quantity"]
        require(
            offset + quantity <= billed["quantity"],
            "retail_credit_note_item: excessive credit quantity",
        )
        if offset + quantity <= billed["quantity"]:
            require(
                _amounts(line) == _allocated(billed, quantity, billed["quantity"], offset),
                "retail_credit_note_item: component allocation mismatch",
            )
        credited_qty[billed["invoice_item_id"]] += quantity
    reconcile("credit_note", "credit_note_item", "credit_note_id")
    for invoice in tables["retail_invoice"]:
        require(
            credited_by_invoice[invoice["invoice_id"]] <= invoice["total_minor"],
            "retail_credit_note: credit exceeds invoice",
        )
    refund_pair, refund_credit, refund_invoice = Counter(), Counter(), Counter()
    notes_by_invoice = group("credit_note", "invoice_id")
    allocations_by_invoice = group("payment_allocation", "invoice_id")
    for refund in sorted(tables["retail_refund"], key=lambda r: (r["refunded_on"], r["refund_id"])):
        payment, credit = (
            get("payment", refund["payment_id"]),
            get("credit_note", refund["credit_note_id"]),
        )
        invoice_id = credit["invoice_id"]
        require(
            refund["refunded_on"] >= max(payment["received_on"], credit["issued_on"]),
            "retail_refund: premature refund",
        )
        refund_pair[payment["payment_id"], invoice_id] += refund["amount_minor"]
        refund_credit[credit["credit_note_id"]] += refund["amount_minor"]
        refund_invoice[invoice_id] += refund["amount_minor"]
        require(
            refund_pair[payment["payment_id"], invoice_id]
            <= paid_pair[payment["payment_id"], invoice_id],
            "retail_refund: exceeds original invoice payment allocation",
        )
        require(
            refund_credit[credit["credit_note_id"]] <= credit["total_minor"],
            "retail_refund: exceeds credit note",
        )
        credited_to_date = sum(
            n["total_minor"]
            for n in notes_by_invoice[invoice_id]
            if n["issued_on"] <= refund["refunded_on"]
        )
        paid_to_date = sum(
            a["amount_minor"]
            for a in allocations_by_invoice[invoice_id]
            if get("payment", a["payment_id"])["received_on"] <= refund["refunded_on"]
        )
        limit = max(
            0, paid_to_date - (get("invoice", invoice_id)["total_minor"] - credited_to_date)
        )
        require(
            refund_invoice[invoice_id] <= limit, "retail_refund: exceeds refundable paid credit"
        )

    shipment_moves, return_moves = Counter(), Counter()
    balances = Counter()
    first_event = {}
    movements = sorted(
        tables["retail_inventory_movement"], key=lambda r: (r["movement_on"], r["movement_id"])
    )
    for move in movements:
        key = move["warehouse_id"], move["product_id"]
        kind, quantity = move["movement_kind"], move["quantity_delta"]
        if kind == "opening":
            require(
                quantity > 0
                and move["shipment_item_id"] is None
                and move["return_item_id"] is None,
                "retail_inventory_movement: invalid opening stock",
            )
            require(
                key not in first_event, "retail_inventory_movement: opening stock follows activity"
            )
        elif kind == "shipment":
            require(
                move["shipment_item_id"] is not None and move["return_item_id"] is None,
                "retail_inventory_movement: invalid shipment links",
            )
            if move["shipment_item_id"] is not None:
                item = get("shipment_item", move["shipment_item_id"])
                header = get("shipment", item["shipment_id"])
                require(
                    quantity == -item["quantity"]
                    and move["warehouse_id"] == header["warehouse_id"]
                    and move["movement_on"] == header["shipped_on"],
                    "retail_inventory_movement: shipment quantity/warehouse/date mismatch",
                )
                shipment_moves[item["shipment_item_id"]] += 1
            first_event[key] = True
        else:
            require(
                move["return_item_id"] is not None and move["shipment_item_id"] is None,
                "retail_inventory_movement: invalid return links",
            )
            if move["return_item_id"] is not None:
                item = get("return_item", move["return_item_id"])
                header = get("return", item["return_id"])
                order = get("order", item["order_id"])
                require(
                    quantity > 0
                    and quantity == item["restock_quantity"]
                    and move["warehouse_id"] == order["warehouse_id"]
                    and move["movement_on"] == header["received_on"],
                    "retail_inventory_movement: return quantity/warehouse/date mismatch",
                )
                return_moves[item["return_item_id"]] += 1
            first_event[key] = True
        balances[key] += quantity
        require(balances[key] >= 0, "retail_inventory_movement: negative running inventory")
    for item in tables["retail_shipment_item"]:
        require(
            shipment_moves[item["shipment_item_id"]] == 1,
            "retail_inventory_movement: missing shipment movement",
        )
    for item in tables["retail_return_item"]:
        require(
            return_moves[item["return_item_id"]] == (1 if item["restock_quantity"] else 0),
            "retail_inventory_movement: missing/unexpected return restock",
        )
    if errors:
        raise ValidationError(errors)


def validate_retail_source(snapshot):
    modules = json.loads(snapshot.modules_json)
    module = modules["retail"]
    if (
        canonical_json(modules) != snapshot.modules_json
        or set(module) != {"schema_version", "schema_sha256", "fixture_sha256", "config"}
        or module["schema_version"] != "0.1.0"
        or any(
            not isinstance(module[key], str) or re.fullmatch(r"[0-9a-f]{64}", module[key]) is None
            for key in ("schema_sha256", "fixture_sha256")
        )
    ):
        raise ValidationError(["invalid Retail module metadata"])
    config = RetailConfig(**module["config"])
    core = config_from_json(snapshot.config_json)
    config.validate_core(core)
    tables = snapshot.row_maps()
    validate_retail_rows(tables, core.as_of_date)
    for entity in ("customer", "supplier", "category", "product", "warehouse", "order"):
        plural = "categories" if entity == "category" else entity + "s"
        if len(tables[f"retail_{entity}"]) != getattr(config, plural):
            raise ValidationError([f"retail_{entity}: count differs from source configuration"])
