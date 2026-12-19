"""Deterministic trading scenarios extending an existing, unchanged Core source."""

import json
import random
from collections import Counter
from dataclasses import asdict, replace
from datetime import timedelta

from ahatadb.model import retail as m
from ahatadb.model.snapshot import Snapshot, TableData
from ahatadb.money import allocate_minor, rate_amount
from ahatadb.resources import canonical_json, resource_text, sha256
from ahatadb.retail_config import RetailConfig
from ahatadb.validation import config_from_json, validate_source


def _rng(seed, entity):
    return random.Random(
        int(sha256(canonical_json(["ahatadb-seed-v1", seed, "retail", entity]).encode()), 16)
    )


def components(row, quantity, total_quantity, offset=0):
    amounts = [
        allocate_minor(getattr(row, name), quantity, total_quantity, offset=offset)
        for name in ("subtotal_minor", "discount_minor", "tax_minor")
    ]
    return (*amounts, amounts[0] - amounts[1] + amounts[2])


def generate_retail(core: Snapshot, config: RetailConfig) -> Snapshot:
    validate_source(core)
    if core.modules_json != "{}":
        raise ValueError("Retail generation requires an unextended Core snapshot")
    core_config = config_from_json(core.config_json)
    config.validate_core(core_config)
    day = core_config.as_of_date
    tables = core.row_maps()
    fixture = json.loads(resource_text("reference", "retail.json"))
    records = {spec.record_type: [] for spec in m.TABLES}

    def add(row):
        records[type(row)].append(row)
        return row

    def next_id(record_type):
        return len(records[record_type]) + 1

    party_ids = [r["party_id"] for r in tables["core_party"]]
    organisation_ids = [r["party_id"] for r in tables["core_organisation"]]
    root_id = organisation_ids[0]
    pool = [pid for pid in party_ids if pid != root_id]
    customer_rng = _rng(core_config.seed, "customers")
    selected = []
    if config.customers:
        people = tables["core_person"]
        selected.append(people[0]["party_id"] if people else pool[0])
        if config.customers >= 2 and people and len(organisation_ids) >= 2:
            selected.append(organisation_ids[1])
        selected += customer_rng.sample(
            [pid for pid in pool if pid not in selected], config.customers - len(selected)
        )
    for i, pid in enumerate(selected, 1):
        add(m.Customer(i, pid, f"CUS-{i:06d}", 1))
    for i, pid in enumerate(_rng(core_config.seed, "suppliers").sample(pool, config.suppliers), 1):
        add(m.Supplier(i, pid, f"SUP-{i:05d}", 1))
    for i in range(config.categories):
        add(
            m.Category(
                i + 1,
                f"CAT-{i + 1:04d}",
                fixture["categories"][i % len(fixture["categories"])] + f" {i + 1}",
                None if i == 0 else (i - 1) // 4 + 1,
            )
        )
    price_rng = _rng(core_config.seed, "prices")
    currencies = tables["core_currency"]
    prices = {}
    price_multipliers = fixture.get("price_multipliers", {})
    for i in range(config.products):
        pid = i + 1
        add(
            m.Product(
                pid,
                f"AHATA-{pid:06d}",
                fixture["products"][i % len(fixture["products"])] + f" {pid:04d}",
                "Original fictional product for software examples.",
                i % config.categories + 1,
                "each",
                1,
            )
        )
        preferred = i % config.suppliers + 1
        add(m.ProductSupplier(pid, preferred, f"S{preferred}-P{pid}", 1))
        if config.suppliers > 1 and i % 7 == 0:
            other = preferred % config.suppliers + 1
            add(m.ProductSupplier(pid, other, f"S{other}-P{pid}", 0))
        for currency in currencies:
            scale = 10 ** currency["minor_unit_digits"]
            price = price_rng.randint(5, 150) * scale + price_rng.randrange(scale)
            price *= price_multipliers.get(currency["currency_code"], 1)
            prices[pid, currency["currency_code"]] = price
            add(m.ProductPrice(pid, currency["currency_code"], price))
    for i, location in enumerate(tables["core_location"][: config.warehouses], 1):
        add(
            m.Warehouse(
                i,
                f"WH-{i:04d}",
                f"Ahata Warehouse {i}",
                location["organisation_id"],
                location["location_id"],
            )
        )
    for i, rate in enumerate((500, 1000, 2000), 1):
        add(
            m.Discount(
                i,
                f"EXAMPLE-{rate // 100}",
                f"Illustrative {rate // 100}% reduction",
                rate,
                (day - timedelta(days=config.order_window_days + 31)).isoformat(),
                (day + timedelta(days=1)).isoformat(),
            )
        )

    addresses = {}
    for link in tables["core_party_address"]:
        addresses.setdefault(link["party_id"], link["address_id"])
    rng = _rng(core_config.seed, "orders")
    customers = records[m.Customer]
    warehouses = records[m.Warehouse]
    eligible = {
        w.warehouse_id: [c for c in customers if c.party_id != w.organisation_id]
        for w in warehouses
    }
    usable_warehouses = [w for w in warehouses if eligible[w.warehouse_id]]
    for i in range(config.orders):
        oid = i + 1
        warehouse = usable_warehouses[i % len(usable_warehouses)]
        customer = rng.choice(eligible[warehouse.warehouse_id])
        currency = currencies[i % len(currencies)]["currency_code"]
        ordered = day - timedelta(days=30 + rng.randrange(config.order_window_days))
        status = {0: "cancelled", 1: "pending", 2: "partially_fulfilled"}.get(i % 10, "fulfilled")
        lines = []
        for line_number, product_id in enumerate(
            rng.sample(range(1, config.products + 1), rng.randint(1, min(3, config.products))), 1
        ):
            quantity = rng.randint(1, 5)
            if status == "partially_fulfilled" and line_number == 1:
                quantity = max(quantity, 2)
            price = prices[product_id, currency]
            subtotal = quantity * price
            discount = (
                records[m.Discount][((i + line_number) // 3) % 3]
                if (i + line_number) % 3 == 0
                else None
            )
            reduced = rate_amount(subtotal, discount.rate_basis_points) if discount else 0
            tax_rate = (0, 500, 2000)[(i + 2 * line_number) % 3]
            tax = rate_amount(subtotal - reduced, tax_rate)
            line = add(
                m.OrderItem(
                    next_id(m.OrderItem),
                    oid,
                    line_number,
                    product_id,
                    quantity,
                    price,
                    tax_rate,
                    subtotal,
                    reduced,
                    tax,
                    subtotal - reduced + tax,
                )
            )
            lines.append(line)
            if discount:
                add(
                    m.OrderItemDiscount(
                        line.order_item_id,
                        discount.discount_id,
                        discount.rate_basis_points,
                        reduced,
                    )
                )
        sums = tuple(
            sum(getattr(line, col) for line in lines)
            for col in ("subtotal_minor", "discount_minor", "tax_minor", "total_minor")
        )
        address = addresses[customer.party_id]
        add(
            m.Order(
                oid,
                f"ORD-{oid:08d}",
                customer.customer_id,
                warehouse.organisation_id,
                warehouse.warehouse_id,
                currency,
                address,
                address,
                ordered.isoformat(),
                status,
                *sums,
            )
        )
        if status in {"cancelled", "pending"}:
            continue
        shipment = add(
            m.Shipment(
                next_id(m.Shipment),
                oid,
                warehouse.warehouse_id,
                (ordered + timedelta(days=2)).isoformat(),
            )
        )
        invoice_id = next_id(m.Invoice)
        invoice_lines = []
        for line in lines:
            quantity = (
                max(1, line.quantity // 2) if status == "partially_fulfilled" else line.quantity
            )
            add(
                m.ShipmentItem(
                    next_id(m.ShipmentItem),
                    shipment.shipment_id,
                    oid,
                    line.order_item_id,
                    line.product_id,
                    quantity,
                )
            )
            invoice_lines.append(
                add(
                    m.InvoiceItem(
                        next_id(m.InvoiceItem),
                        invoice_id,
                        oid,
                        line.order_item_id,
                        line.product_id,
                        quantity,
                        *components(line, quantity, line.quantity),
                    )
                )
            )
        amounts = tuple(
            sum(getattr(line, col) for line in invoice_lines)
            for col in ("subtotal_minor", "discount_minor", "tax_minor", "total_minor")
        )
        invoice = add(
            m.Invoice(
                invoice_id,
                oid,
                customer.customer_id,
                currency,
                f"INV-{invoice_id:08d}",
                (ordered + timedelta(days=3)).isoformat(),
                (ordered + timedelta(days=33)).isoformat(),
                *amounts,
            )
        )
        mode = (i // len(currencies)) % 4
        payment_amounts = (
            []
            if mode == 0
            else [invoice.total_minor // 2]
            if mode == 1
            else [invoice.total_minor // 2, invoice.total_minor - invoice.total_minor // 2]
            if mode == 2
            else [invoice.total_minor]
        )
        allocated_payments = []
        for j, amount in enumerate(payment_amounts):
            if not amount:
                continue
            payment = add(
                m.Payment(
                    next_id(m.Payment),
                    customer.customer_id,
                    currency,
                    (ordered + timedelta(days=4 + j)).isoformat(),
                    amount + (10 if i % 13 == 0 else 0),
                    ("card", "bank_transfer", "cash")[(i + j) % 3],
                )
            )
            add(
                m.PaymentAllocation(
                    payment.payment_id, invoice_id, customer.customer_id, currency, amount
                )
            )
            allocated_payments.append((payment, amount))
        if i % 5 != 3:
            continue
        billed = invoice_lines[0]
        return_quantities = (
            [1, 1]
            if billed.quantity >= 2 and i % 7 == 3
            else [billed.quantity if i % 10 == 8 else 1]
        )
        notes, credited_quantity = [], 0
        for j, quantity in enumerate(return_quantities):
            received = None if i % 17 == 3 else (ordered + timedelta(days=12 + j)).isoformat()
            returned = add(
                m.Return(
                    next_id(m.Return),
                    oid,
                    customer.customer_id,
                    f"RMA-{next_id(m.Return):07d}",
                    (ordered + timedelta(days=10 + j)).isoformat(),
                    received,
                )
            )
            restock = quantity if received and (i + j) % 2 == 0 else 0
            item = add(
                m.ReturnItem(
                    next_id(m.ReturnItem),
                    returned.return_id,
                    oid,
                    billed.invoice_item_id,
                    billed.product_id,
                    quantity,
                    restock,
                    "change_of_mind" if restock else "damaged",
                )
            )
            if received is None:
                continue
            amounts = components(billed, quantity, billed.quantity, credited_quantity)
            credited_quantity += quantity
            note = add(
                m.CreditNote(
                    next_id(m.CreditNote),
                    returned.return_id,
                    invoice_id,
                    oid,
                    customer.customer_id,
                    currency,
                    (ordered + timedelta(days=13 + j)).isoformat(),
                    *amounts,
                )
            )
            add(
                m.CreditNoteItem(
                    next_id(m.CreditNoteItem), note.credit_note_id, item.return_item_id, *amounts
                )
            )
            notes.append(note)
        refundable = max(
            0,
            sum(a for _, a in allocated_payments)
            - (invoice.total_minor - sum(note.total_minor for note in notes)),
        )
        remaining = refundable if i % 2 == 0 else refundable // 2
        payment_remaining = {payment.payment_id: amount for payment, amount in allocated_payments}
        for note in notes:
            credit_remaining = note.total_minor
            for payment, _amount in allocated_payments:
                amount = min(remaining, credit_remaining, payment_remaining[payment.payment_id])
                if amount:
                    add(
                        m.Refund(
                            next_id(m.Refund),
                            payment.payment_id,
                            note.credit_note_id,
                            customer.customer_id,
                            currency,
                            (ordered + timedelta(days=18)).isoformat(),
                            amount,
                        )
                    )
                    remaining -= amount
                    credit_remaining -= amount
                    payment_remaining[payment.payment_id] -= amount

    shipment_headers = {row.shipment_id: row for row in records[m.Shipment]}
    order_headers = {row.order_id: row for row in records[m.Order]}
    return_headers = {row.return_id: row for row in records[m.Return]}
    outbound = Counter()
    for item in records[m.ShipmentItem]:
        outbound[shipment_headers[item.shipment_id].warehouse_id, item.product_id] += item.quantity
    stock_rng = _rng(core_config.seed, "opening_inventory")
    for warehouse in warehouses:
        for product in records[m.Product]:
            key = warehouse.warehouse_id, product.product_id
            add(
                m.InventoryMovement(
                    next_id(m.InventoryMovement),
                    *key,
                    (day - timedelta(days=config.order_window_days + 31)).isoformat(),
                    "opening",
                    outbound[key] + stock_rng.randint(5, 50),
                    None,
                    None,
                )
            )
    for item in records[m.ShipmentItem]:
        shipment = shipment_headers[item.shipment_id]
        add(
            m.InventoryMovement(
                next_id(m.InventoryMovement),
                shipment.warehouse_id,
                item.product_id,
                shipment.shipped_on,
                "shipment",
                -item.quantity,
                item.shipment_item_id,
                None,
            )
        )
    for item in records[m.ReturnItem]:
        returned = return_headers[item.return_id]
        if returned.received_on and item.restock_quantity:
            add(
                m.InventoryMovement(
                    next_id(m.InventoryMovement),
                    order_headers[item.order_id].warehouse_id,
                    item.product_id,
                    returned.received_on,
                    "return",
                    item.restock_quantity,
                    None,
                    item.return_item_id,
                )
            )
    module = {
        "retail": {
            "schema_version": "0.1.0",
            "config": asdict(config),
            "schema_sha256": sha256(resource_text("schema", "retail.sql").encode()),
            "fixture_sha256": sha256(resource_text("reference", "retail.json").encode()),
        }
    }
    retail_tables = tuple(
        TableData(
            spec,
            tuple(
                sorted(
                    records[spec.record_type],
                    key=lambda row: tuple(getattr(row, key) for key in spec.primary_key),
                )
            ),
        )
        for spec in m.TABLES
    )
    snapshot = replace(
        core, tables=core.tables + retail_tables, modules_json=canonical_json(module)
    )
    validate_source(snapshot)
    return snapshot
