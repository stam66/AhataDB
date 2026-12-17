"""Immutable Retail records, independent of database engines."""

from dataclasses import dataclass

from ahatadb.model.core import TableSpec


@dataclass(frozen=True, slots=True)
class Customer:
    customer_id: int
    party_id: int
    customer_code: str
    is_active: int


@dataclass(frozen=True, slots=True)
class Supplier:
    supplier_id: int
    party_id: int
    supplier_code: str
    is_active: int


@dataclass(frozen=True, slots=True)
class Category:
    category_id: int
    category_code: str
    category_name: str
    parent_category_id: int | None


@dataclass(frozen=True, slots=True)
class Product:
    product_id: int
    product_code: str
    product_name: str
    description_text: str
    category_id: int
    unit_of_measure: str
    is_active: int


@dataclass(frozen=True, slots=True)
class ProductSupplier:
    product_id: int
    supplier_id: int
    supplier_sku: str
    is_preferred: int


@dataclass(frozen=True, slots=True)
class ProductPrice:
    product_id: int
    currency_code: str
    unit_price_minor: int


@dataclass(frozen=True, slots=True)
class Warehouse:
    warehouse_id: int
    warehouse_code: str
    warehouse_name: str
    organisation_id: int
    location_id: int


@dataclass(frozen=True, slots=True)
class Discount:
    discount_id: int
    discount_code: str
    discount_name: str
    rate_basis_points: int
    starts_on: str
    ends_on: str


@dataclass(frozen=True, slots=True)
class Order:
    order_id: int
    order_number: str
    customer_id: int
    organisation_id: int
    warehouse_id: int
    currency_code: str
    billing_address_id: int
    shipping_address_id: int
    ordered_on: str
    order_status: str
    subtotal_minor: int
    discount_minor: int
    tax_minor: int
    total_minor: int


@dataclass(frozen=True, slots=True)
class OrderItem:
    order_item_id: int
    order_id: int
    line_number: int
    product_id: int
    quantity: int
    unit_price_minor: int
    tax_rate_basis_points: int
    subtotal_minor: int
    discount_minor: int
    tax_minor: int
    total_minor: int


@dataclass(frozen=True, slots=True)
class OrderItemDiscount:
    order_item_id: int
    discount_id: int
    rate_basis_points: int
    discount_minor: int


@dataclass(frozen=True, slots=True)
class Shipment:
    shipment_id: int
    order_id: int
    warehouse_id: int
    shipped_on: str


@dataclass(frozen=True, slots=True)
class ShipmentItem:
    shipment_item_id: int
    shipment_id: int
    order_id: int
    order_item_id: int
    product_id: int
    quantity: int


@dataclass(frozen=True, slots=True)
class Invoice:
    invoice_id: int
    order_id: int
    customer_id: int
    currency_code: str
    invoice_number: str
    issued_on: str
    due_on: str
    subtotal_minor: int
    discount_minor: int
    tax_minor: int
    total_minor: int


@dataclass(frozen=True, slots=True)
class InvoiceItem:
    invoice_item_id: int
    invoice_id: int
    order_id: int
    order_item_id: int
    product_id: int
    quantity: int
    subtotal_minor: int
    discount_minor: int
    tax_minor: int
    total_minor: int


@dataclass(frozen=True, slots=True)
class Payment:
    payment_id: int
    customer_id: int
    currency_code: str
    received_on: str
    amount_minor: int
    payment_method: str


@dataclass(frozen=True, slots=True)
class PaymentAllocation:
    payment_id: int
    invoice_id: int
    customer_id: int
    currency_code: str
    amount_minor: int


@dataclass(frozen=True, slots=True)
class Return:
    return_id: int
    order_id: int
    customer_id: int
    return_number: str
    requested_on: str
    received_on: str | None


@dataclass(frozen=True, slots=True)
class ReturnItem:
    return_item_id: int
    return_id: int
    order_id: int
    invoice_item_id: int
    product_id: int
    quantity: int
    restock_quantity: int
    return_reason: str


@dataclass(frozen=True, slots=True)
class CreditNote:
    credit_note_id: int
    return_id: int
    invoice_id: int
    order_id: int
    customer_id: int
    currency_code: str
    issued_on: str
    subtotal_minor: int
    discount_minor: int
    tax_minor: int
    total_minor: int


@dataclass(frozen=True, slots=True)
class CreditNoteItem:
    credit_note_item_id: int
    credit_note_id: int
    return_item_id: int
    subtotal_minor: int
    discount_minor: int
    tax_minor: int
    total_minor: int


@dataclass(frozen=True, slots=True)
class Refund:
    refund_id: int
    payment_id: int
    credit_note_id: int
    customer_id: int
    currency_code: str
    refunded_on: str
    amount_minor: int


@dataclass(frozen=True, slots=True)
class InventoryMovement:
    movement_id: int
    warehouse_id: int
    product_id: int
    movement_on: str
    movement_kind: str
    quantity_delta: int
    shipment_item_id: int | None
    return_item_id: int | None


TABLES = (
    TableSpec("retail_customer", Customer, ("customer_id",)),
    TableSpec("retail_supplier", Supplier, ("supplier_id",)),
    TableSpec("retail_category", Category, ("category_id",)),
    TableSpec("retail_product", Product, ("product_id",)),
    TableSpec("retail_product_supplier", ProductSupplier, ("product_id", "supplier_id")),
    TableSpec("retail_product_price", ProductPrice, ("product_id", "currency_code")),
    TableSpec("retail_warehouse", Warehouse, ("warehouse_id",)),
    TableSpec("retail_discount", Discount, ("discount_id",)),
    TableSpec("retail_order", Order, ("order_id",)),
    TableSpec("retail_order_item", OrderItem, ("order_item_id",)),
    TableSpec("retail_order_item_discount", OrderItemDiscount, ("order_item_id",)),
    TableSpec("retail_shipment", Shipment, ("shipment_id",)),
    TableSpec("retail_shipment_item", ShipmentItem, ("shipment_item_id",)),
    TableSpec("retail_invoice", Invoice, ("invoice_id",)),
    TableSpec("retail_invoice_item", InvoiceItem, ("invoice_item_id",)),
    TableSpec("retail_payment", Payment, ("payment_id",)),
    TableSpec("retail_payment_allocation", PaymentAllocation, ("payment_id", "invoice_id")),
    TableSpec("retail_return", Return, ("return_id",)),
    TableSpec("retail_return_item", ReturnItem, ("return_item_id",)),
    TableSpec("retail_credit_note", CreditNote, ("credit_note_id",)),
    TableSpec("retail_credit_note_item", CreditNoteItem, ("credit_note_item_id",)),
    TableSpec("retail_refund", Refund, ("refund_id",)),
    TableSpec("retail_inventory_movement", InventoryMovement, ("movement_id",)),
)

# Relational keys are shared by source validation and the schema audit tests.
UNIQUE_KEYS = {
    "retail_customer": (("party_id",), ("customer_code",)),
    "retail_supplier": (("party_id",), ("supplier_code",)),
    "retail_category": (("category_code",),),
    "retail_product": (("product_code",),),
    "retail_warehouse": (
        ("warehouse_code",),
        ("location_id",),
        ("warehouse_id", "organisation_id"),
    ),
    "retail_discount": (("discount_code",),),
    "retail_order": (
        ("order_number",),
        ("order_id", "customer_id", "currency_code"),
        ("order_id", "warehouse_id"),
        ("order_id", "customer_id"),
    ),
    "retail_order_item": (("order_id", "line_number"), ("order_item_id", "order_id", "product_id")),
    "retail_shipment": (("shipment_id", "order_id"),),
    "retail_shipment_item": (("shipment_id", "order_item_id"), ("shipment_item_id", "product_id")),
    "retail_invoice": (
        ("invoice_number",),
        ("invoice_id", "order_id"),
        ("invoice_id", "customer_id", "currency_code"),
        ("invoice_id", "order_id", "customer_id", "currency_code"),
    ),
    "retail_invoice_item": (
        ("invoice_id", "order_item_id"),
        ("invoice_item_id", "order_id", "product_id"),
    ),
    "retail_payment": (("payment_id", "customer_id", "currency_code"),),
    "retail_return": (
        ("return_number",),
        ("return_id", "order_id"),
        ("return_id", "order_id", "customer_id"),
    ),
    "retail_return_item": (("return_id", "invoice_item_id"), ("return_item_id", "product_id")),
    "retail_credit_note": (
        ("return_id", "invoice_id"),
        ("credit_note_id", "customer_id", "currency_code"),
    ),
    "retail_credit_note_item": (("return_item_id",),),
    "retail_inventory_movement": (("shipment_item_id",), ("return_item_id",)),
}

FOREIGN_KEYS = (
    ("retail_customer", ("party_id",), "core_party", ("party_id",)),
    ("retail_supplier", ("party_id",), "core_party", ("party_id",)),
    ("retail_category", ("parent_category_id",), "retail_category", ("category_id",)),
    ("retail_product", ("category_id",), "retail_category", ("category_id",)),
    ("retail_product_supplier", ("product_id",), "retail_product", ("product_id",)),
    ("retail_product_supplier", ("supplier_id",), "retail_supplier", ("supplier_id",)),
    ("retail_product_price", ("product_id",), "retail_product", ("product_id",)),
    ("retail_product_price", ("currency_code",), "core_currency", ("currency_code",)),
    ("retail_warehouse", ("organisation_id",), "core_organisation", ("party_id",)),
    (
        "retail_warehouse",
        ("location_id", "organisation_id"),
        "core_location",
        ("location_id", "organisation_id"),
    ),
    ("retail_order", ("customer_id",), "retail_customer", ("customer_id",)),
    (
        "retail_order",
        ("warehouse_id", "organisation_id"),
        "retail_warehouse",
        ("warehouse_id", "organisation_id"),
    ),
    ("retail_order", ("currency_code",), "core_currency", ("currency_code",)),
    ("retail_order", ("billing_address_id",), "core_address", ("address_id",)),
    ("retail_order", ("shipping_address_id",), "core_address", ("address_id",)),
    ("retail_order_item", ("order_id",), "retail_order", ("order_id",)),
    ("retail_order_item", ("product_id",), "retail_product", ("product_id",)),
    ("retail_order_item_discount", ("order_item_id",), "retail_order_item", ("order_item_id",)),
    ("retail_order_item_discount", ("discount_id",), "retail_discount", ("discount_id",)),
    ("retail_shipment", ("order_id", "warehouse_id"), "retail_order", ("order_id", "warehouse_id")),
    (
        "retail_shipment_item",
        ("shipment_id", "order_id"),
        "retail_shipment",
        ("shipment_id", "order_id"),
    ),
    (
        "retail_shipment_item",
        ("order_item_id", "order_id", "product_id"),
        "retail_order_item",
        ("order_item_id", "order_id", "product_id"),
    ),
    (
        "retail_invoice",
        ("order_id", "customer_id", "currency_code"),
        "retail_order",
        ("order_id", "customer_id", "currency_code"),
    ),
    (
        "retail_invoice_item",
        ("invoice_id", "order_id"),
        "retail_invoice",
        ("invoice_id", "order_id"),
    ),
    (
        "retail_invoice_item",
        ("order_item_id", "order_id", "product_id"),
        "retail_order_item",
        ("order_item_id", "order_id", "product_id"),
    ),
    ("retail_payment", ("customer_id",), "retail_customer", ("customer_id",)),
    ("retail_payment", ("currency_code",), "core_currency", ("currency_code",)),
    (
        "retail_payment_allocation",
        ("payment_id", "customer_id", "currency_code"),
        "retail_payment",
        ("payment_id", "customer_id", "currency_code"),
    ),
    (
        "retail_payment_allocation",
        ("invoice_id", "customer_id", "currency_code"),
        "retail_invoice",
        ("invoice_id", "customer_id", "currency_code"),
    ),
    ("retail_return", ("order_id", "customer_id"), "retail_order", ("order_id", "customer_id")),
    ("retail_return_item", ("return_id", "order_id"), "retail_return", ("return_id", "order_id")),
    (
        "retail_return_item",
        ("invoice_item_id", "order_id", "product_id"),
        "retail_invoice_item",
        ("invoice_item_id", "order_id", "product_id"),
    ),
    (
        "retail_credit_note",
        ("return_id", "order_id", "customer_id"),
        "retail_return",
        ("return_id", "order_id", "customer_id"),
    ),
    (
        "retail_credit_note",
        ("invoice_id", "order_id", "customer_id", "currency_code"),
        "retail_invoice",
        ("invoice_id", "order_id", "customer_id", "currency_code"),
    ),
    ("retail_credit_note_item", ("credit_note_id",), "retail_credit_note", ("credit_note_id",)),
    ("retail_credit_note_item", ("return_item_id",), "retail_return_item", ("return_item_id",)),
    (
        "retail_refund",
        ("payment_id", "customer_id", "currency_code"),
        "retail_payment",
        ("payment_id", "customer_id", "currency_code"),
    ),
    (
        "retail_refund",
        ("credit_note_id", "customer_id", "currency_code"),
        "retail_credit_note",
        ("credit_note_id", "customer_id", "currency_code"),
    ),
    ("retail_inventory_movement", ("warehouse_id",), "retail_warehouse", ("warehouse_id",)),
    ("retail_inventory_movement", ("product_id",), "retail_product", ("product_id",)),
    (
        "retail_inventory_movement",
        ("shipment_item_id", "product_id"),
        "retail_shipment_item",
        ("shipment_item_id", "product_id"),
    ),
    (
        "retail_inventory_movement",
        ("return_item_id", "product_id"),
        "retail_return_item",
        ("return_item_id", "product_id"),
    ),
)

ENUMS = {
    "order_status": ("pending", "cancelled", "partially_fulfilled", "fulfilled"),
    "unit_of_measure": ("each",),
    "payment_method": ("card", "bank_transfer", "cash"),
    "return_reason": ("damaged", "change_of_mind", "wrong_item"),
    "movement_kind": ("opening", "shipment", "return"),
}
