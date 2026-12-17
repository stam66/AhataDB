-- Ahata Retail schema 0.1.0. Core 0.2.0 is a prerequisite.
-- Original synthetic trading examples; tax rates are illustrative, not legal rules.

CREATE TABLE retail_customer (
    customer_id INTEGER NOT NULL CHECK (customer_id > 0),
    party_id INTEGER NOT NULL CHECK (party_id > 0),
    customer_code TEXT NOT NULL CHECK (length(trim(customer_code)) > 0),
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    PRIMARY KEY (customer_id),
    UNIQUE (party_id),
    UNIQUE (customer_code),
    FOREIGN KEY (party_id) REFERENCES core_party(party_id) ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER trg_retail_customer_key_update BEFORE UPDATE ON retail_customer
WHEN NEW.customer_id IS NOT OLD.customer_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_supplier (
    supplier_id INTEGER NOT NULL CHECK (supplier_id > 0),
    party_id INTEGER NOT NULL CHECK (party_id > 0),
    supplier_code TEXT NOT NULL CHECK (length(trim(supplier_code)) > 0),
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    PRIMARY KEY (supplier_id),
    UNIQUE (party_id),
    UNIQUE (supplier_code),
    FOREIGN KEY (party_id) REFERENCES core_party(party_id) ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER trg_retail_supplier_key_update BEFORE UPDATE ON retail_supplier
WHEN NEW.supplier_id IS NOT OLD.supplier_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_category (
    category_id INTEGER NOT NULL CHECK (category_id > 0),
    category_code TEXT NOT NULL CHECK (length(trim(category_code)) > 0),
    category_name TEXT NOT NULL CHECK (length(trim(category_name)) > 0),
    parent_category_id INTEGER CHECK (parent_category_id > 0),
    PRIMARY KEY (category_id),
    UNIQUE (category_code),
    FOREIGN KEY (parent_category_id) REFERENCES retail_category(category_id) ON DELETE RESTRICT,
    CHECK (parent_category_id IS NOT category_id)
) STRICT;

CREATE INDEX ix_retail_category_parent_category_id ON retail_category(parent_category_id);
CREATE TRIGGER trg_retail_category_key_update BEFORE UPDATE ON retail_category
WHEN NEW.category_id IS NOT OLD.category_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_product (
    product_id INTEGER NOT NULL CHECK (product_id > 0),
    product_code TEXT NOT NULL CHECK (length(trim(product_code)) > 0),
    product_name TEXT NOT NULL CHECK (length(trim(product_name)) > 0),
    description_text TEXT NOT NULL CHECK (length(trim(description_text)) > 0),
    category_id INTEGER NOT NULL CHECK (category_id > 0),
    unit_of_measure TEXT NOT NULL CHECK (length(trim(unit_of_measure)) > 0 AND unit_of_measure IN ('each')),
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    PRIMARY KEY (product_id),
    UNIQUE (product_code),
    FOREIGN KEY (category_id) REFERENCES retail_category(category_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_product_category_id ON retail_product(category_id);
CREATE TRIGGER trg_retail_product_key_update BEFORE UPDATE ON retail_product
WHEN NEW.product_id IS NOT OLD.product_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_product_supplier (
    product_id INTEGER NOT NULL CHECK (product_id > 0),
    supplier_id INTEGER NOT NULL CHECK (supplier_id > 0),
    supplier_sku TEXT NOT NULL CHECK (length(trim(supplier_sku)) > 0),
    is_preferred INTEGER NOT NULL CHECK (is_preferred IN (0, 1)),
    PRIMARY KEY (product_id, supplier_id),
    FOREIGN KEY (product_id) REFERENCES retail_product(product_id) ON DELETE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES retail_supplier(supplier_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_product_supplier_supplier_id ON retail_product_supplier(supplier_id);
CREATE TRIGGER trg_retail_product_supplier_key_update BEFORE UPDATE ON retail_product_supplier
WHEN NEW.product_id IS NOT OLD.product_id OR NEW.supplier_id IS NOT OLD.supplier_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_product_price (
    product_id INTEGER NOT NULL CHECK (product_id > 0),
    currency_code TEXT NOT NULL CHECK (length(trim(currency_code)) > 0),
    unit_price_minor INTEGER NOT NULL CHECK (unit_price_minor BETWEEN 0 AND 1000000000000000),
    PRIMARY KEY (product_id, currency_code),
    FOREIGN KEY (product_id) REFERENCES retail_product(product_id) ON DELETE RESTRICT,
    FOREIGN KEY (currency_code) REFERENCES core_currency(currency_code) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_product_price_currency_code ON retail_product_price(currency_code);
CREATE TRIGGER trg_retail_product_price_key_update BEFORE UPDATE ON retail_product_price
WHEN NEW.product_id IS NOT OLD.product_id OR NEW.currency_code IS NOT OLD.currency_code
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_warehouse (
    warehouse_id INTEGER NOT NULL CHECK (warehouse_id > 0),
    warehouse_code TEXT NOT NULL CHECK (length(trim(warehouse_code)) > 0),
    warehouse_name TEXT NOT NULL CHECK (length(trim(warehouse_name)) > 0),
    organisation_id INTEGER NOT NULL CHECK (organisation_id > 0),
    location_id INTEGER NOT NULL CHECK (location_id > 0),
    PRIMARY KEY (warehouse_id),
    UNIQUE (warehouse_code),
    UNIQUE (location_id),
    UNIQUE (warehouse_id, organisation_id),
    FOREIGN KEY (organisation_id) REFERENCES core_organisation(party_id) ON DELETE RESTRICT,
    FOREIGN KEY (location_id, organisation_id) REFERENCES core_location(location_id, organisation_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_warehouse_organisation_id ON retail_warehouse(organisation_id);
CREATE INDEX ix_retail_warehouse_location_id_organisation_id ON retail_warehouse(location_id, organisation_id);
CREATE TRIGGER trg_retail_warehouse_key_update BEFORE UPDATE ON retail_warehouse
WHEN NEW.warehouse_id IS NOT OLD.warehouse_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_discount (
    discount_id INTEGER NOT NULL CHECK (discount_id > 0),
    discount_code TEXT NOT NULL CHECK (length(trim(discount_code)) > 0),
    discount_name TEXT NOT NULL CHECK (length(trim(discount_name)) > 0),
    rate_basis_points INTEGER NOT NULL CHECK (rate_basis_points BETWEEN 0 AND 10000),
    starts_on TEXT NOT NULL CHECK (length(trim(starts_on)) > 0 AND starts_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    ends_on TEXT NOT NULL CHECK (length(trim(ends_on)) > 0 AND ends_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    PRIMARY KEY (discount_id),
    UNIQUE (discount_code),
    CHECK (ends_on > starts_on)
) STRICT;

CREATE TRIGGER trg_retail_discount_key_update BEFORE UPDATE ON retail_discount
WHEN NEW.discount_id IS NOT OLD.discount_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_order (
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    order_number TEXT NOT NULL CHECK (length(trim(order_number)) > 0),
    customer_id INTEGER NOT NULL CHECK (customer_id > 0),
    organisation_id INTEGER NOT NULL CHECK (organisation_id > 0),
    warehouse_id INTEGER NOT NULL CHECK (warehouse_id > 0),
    currency_code TEXT NOT NULL CHECK (length(trim(currency_code)) > 0),
    billing_address_id INTEGER NOT NULL CHECK (billing_address_id > 0),
    shipping_address_id INTEGER NOT NULL CHECK (shipping_address_id > 0),
    ordered_on TEXT NOT NULL CHECK (length(trim(ordered_on)) > 0 AND ordered_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    order_status TEXT NOT NULL CHECK (length(trim(order_status)) > 0 AND order_status IN ('pending', 'cancelled', 'partially_fulfilled', 'fulfilled')),
    subtotal_minor INTEGER NOT NULL CHECK (subtotal_minor BETWEEN 0 AND 1000000000000000),
    discount_minor INTEGER NOT NULL CHECK (discount_minor BETWEEN 0 AND 1000000000000000),
    tax_minor INTEGER NOT NULL CHECK (tax_minor BETWEEN 0 AND 1000000000000000),
    total_minor INTEGER NOT NULL CHECK (total_minor BETWEEN 0 AND 1000000000000000),
    PRIMARY KEY (order_id),
    UNIQUE (order_number),
    UNIQUE (order_id, customer_id, currency_code),
    UNIQUE (order_id, warehouse_id),
    UNIQUE (order_id, customer_id),
    FOREIGN KEY (customer_id) REFERENCES retail_customer(customer_id) ON DELETE RESTRICT,
    FOREIGN KEY (warehouse_id, organisation_id) REFERENCES retail_warehouse(warehouse_id, organisation_id) ON DELETE RESTRICT,
    FOREIGN KEY (currency_code) REFERENCES core_currency(currency_code) ON DELETE RESTRICT,
    FOREIGN KEY (billing_address_id) REFERENCES core_address(address_id) ON DELETE RESTRICT,
    FOREIGN KEY (shipping_address_id) REFERENCES core_address(address_id) ON DELETE RESTRICT,
    CHECK (discount_minor <= subtotal_minor),
    CHECK (total_minor = subtotal_minor - discount_minor + tax_minor)
) STRICT;

CREATE INDEX ix_retail_order_customer_id ON retail_order(customer_id);
CREATE INDEX ix_retail_order_warehouse_id_organisation_id ON retail_order(warehouse_id, organisation_id);
CREATE INDEX ix_retail_order_currency_code ON retail_order(currency_code);
CREATE INDEX ix_retail_order_billing_address_id ON retail_order(billing_address_id);
CREATE INDEX ix_retail_order_shipping_address_id ON retail_order(shipping_address_id);
CREATE TRIGGER trg_retail_order_key_update BEFORE UPDATE ON retail_order
WHEN NEW.order_id IS NOT OLD.order_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_order_item (
    order_item_id INTEGER NOT NULL CHECK (order_item_id > 0),
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    line_number INTEGER NOT NULL CHECK (line_number BETWEEN 1 AND 1000),
    product_id INTEGER NOT NULL CHECK (product_id > 0),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
    unit_price_minor INTEGER NOT NULL CHECK (unit_price_minor BETWEEN 0 AND 1000000000000000),
    tax_rate_basis_points INTEGER NOT NULL CHECK (tax_rate_basis_points BETWEEN 0 AND 10000),
    subtotal_minor INTEGER NOT NULL CHECK (subtotal_minor BETWEEN 0 AND 1000000000000000),
    discount_minor INTEGER NOT NULL CHECK (discount_minor BETWEEN 0 AND 1000000000000000),
    tax_minor INTEGER NOT NULL CHECK (tax_minor BETWEEN 0 AND 1000000000000000),
    total_minor INTEGER NOT NULL CHECK (total_minor BETWEEN 0 AND 1000000000000000),
    PRIMARY KEY (order_item_id),
    UNIQUE (order_id, line_number),
    UNIQUE (order_item_id, order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES retail_order(order_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id) REFERENCES retail_product(product_id) ON DELETE RESTRICT,
    CHECK (discount_minor <= subtotal_minor),
    CHECK (total_minor = subtotal_minor - discount_minor + tax_minor),
    CHECK (subtotal_minor = quantity * unit_price_minor)
) STRICT;

CREATE INDEX ix_retail_order_item_product_id ON retail_order_item(product_id);
CREATE TRIGGER trg_retail_order_item_key_update BEFORE UPDATE ON retail_order_item
WHEN NEW.order_item_id IS NOT OLD.order_item_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_order_item_discount (
    order_item_id INTEGER NOT NULL CHECK (order_item_id > 0),
    discount_id INTEGER NOT NULL CHECK (discount_id > 0),
    rate_basis_points INTEGER NOT NULL CHECK (rate_basis_points BETWEEN 0 AND 10000),
    discount_minor INTEGER NOT NULL CHECK (discount_minor BETWEEN 0 AND 1000000000000000),
    PRIMARY KEY (order_item_id),
    FOREIGN KEY (order_item_id) REFERENCES retail_order_item(order_item_id) ON DELETE RESTRICT,
    FOREIGN KEY (discount_id) REFERENCES retail_discount(discount_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_order_item_discount_discount_id ON retail_order_item_discount(discount_id);
CREATE TRIGGER trg_retail_order_item_discount_key_update BEFORE UPDATE ON retail_order_item_discount
WHEN NEW.order_item_id IS NOT OLD.order_item_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_shipment (
    shipment_id INTEGER NOT NULL CHECK (shipment_id > 0),
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    warehouse_id INTEGER NOT NULL CHECK (warehouse_id > 0),
    shipped_on TEXT NOT NULL CHECK (length(trim(shipped_on)) > 0 AND shipped_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    PRIMARY KEY (shipment_id),
    UNIQUE (shipment_id, order_id),
    FOREIGN KEY (order_id, warehouse_id) REFERENCES retail_order(order_id, warehouse_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_shipment_order_id_warehouse_id ON retail_shipment(order_id, warehouse_id);
CREATE TRIGGER trg_retail_shipment_key_update BEFORE UPDATE ON retail_shipment
WHEN NEW.shipment_id IS NOT OLD.shipment_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_shipment_item (
    shipment_item_id INTEGER NOT NULL CHECK (shipment_item_id > 0),
    shipment_id INTEGER NOT NULL CHECK (shipment_id > 0),
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    order_item_id INTEGER NOT NULL CHECK (order_item_id > 0),
    product_id INTEGER NOT NULL CHECK (product_id > 0),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
    PRIMARY KEY (shipment_item_id),
    UNIQUE (shipment_id, order_item_id),
    UNIQUE (shipment_item_id, product_id),
    FOREIGN KEY (shipment_id, order_id) REFERENCES retail_shipment(shipment_id, order_id) ON DELETE RESTRICT,
    FOREIGN KEY (order_item_id, order_id, product_id) REFERENCES retail_order_item(order_item_id, order_id, product_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_shipment_item_shipment_id_order_id ON retail_shipment_item(shipment_id, order_id);
CREATE INDEX ix_retail_shipment_item_order_item_id_order_id_product_id ON retail_shipment_item(order_item_id, order_id, product_id);
CREATE TRIGGER trg_retail_shipment_item_key_update BEFORE UPDATE ON retail_shipment_item
WHEN NEW.shipment_item_id IS NOT OLD.shipment_item_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_invoice (
    invoice_id INTEGER NOT NULL CHECK (invoice_id > 0),
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    customer_id INTEGER NOT NULL CHECK (customer_id > 0),
    currency_code TEXT NOT NULL CHECK (length(trim(currency_code)) > 0),
    invoice_number TEXT NOT NULL CHECK (length(trim(invoice_number)) > 0),
    issued_on TEXT NOT NULL CHECK (length(trim(issued_on)) > 0 AND issued_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    due_on TEXT NOT NULL CHECK (length(trim(due_on)) > 0 AND due_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    subtotal_minor INTEGER NOT NULL CHECK (subtotal_minor BETWEEN 0 AND 1000000000000000),
    discount_minor INTEGER NOT NULL CHECK (discount_minor BETWEEN 0 AND 1000000000000000),
    tax_minor INTEGER NOT NULL CHECK (tax_minor BETWEEN 0 AND 1000000000000000),
    total_minor INTEGER NOT NULL CHECK (total_minor BETWEEN 0 AND 1000000000000000),
    PRIMARY KEY (invoice_id),
    UNIQUE (invoice_number),
    UNIQUE (invoice_id, order_id),
    UNIQUE (invoice_id, customer_id, currency_code),
    UNIQUE (invoice_id, order_id, customer_id, currency_code),
    FOREIGN KEY (order_id, customer_id, currency_code) REFERENCES retail_order(order_id, customer_id, currency_code) ON DELETE RESTRICT,
    CHECK (discount_minor <= subtotal_minor),
    CHECK (total_minor = subtotal_minor - discount_minor + tax_minor),
    CHECK (due_on >= issued_on)
) STRICT;

CREATE INDEX ix_retail_invoice_order_id_customer_id_currency_code ON retail_invoice(order_id, customer_id, currency_code);
CREATE TRIGGER trg_retail_invoice_key_update BEFORE UPDATE ON retail_invoice
WHEN NEW.invoice_id IS NOT OLD.invoice_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_invoice_item (
    invoice_item_id INTEGER NOT NULL CHECK (invoice_item_id > 0),
    invoice_id INTEGER NOT NULL CHECK (invoice_id > 0),
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    order_item_id INTEGER NOT NULL CHECK (order_item_id > 0),
    product_id INTEGER NOT NULL CHECK (product_id > 0),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
    subtotal_minor INTEGER NOT NULL CHECK (subtotal_minor BETWEEN 0 AND 1000000000000000),
    discount_minor INTEGER NOT NULL CHECK (discount_minor BETWEEN 0 AND 1000000000000000),
    tax_minor INTEGER NOT NULL CHECK (tax_minor BETWEEN 0 AND 1000000000000000),
    total_minor INTEGER NOT NULL CHECK (total_minor BETWEEN 0 AND 1000000000000000),
    PRIMARY KEY (invoice_item_id),
    UNIQUE (invoice_id, order_item_id),
    UNIQUE (invoice_item_id, order_id, product_id),
    FOREIGN KEY (invoice_id, order_id) REFERENCES retail_invoice(invoice_id, order_id) ON DELETE RESTRICT,
    FOREIGN KEY (order_item_id, order_id, product_id) REFERENCES retail_order_item(order_item_id, order_id, product_id) ON DELETE RESTRICT,
    CHECK (discount_minor <= subtotal_minor),
    CHECK (total_minor = subtotal_minor - discount_minor + tax_minor)
) STRICT;

CREATE INDEX ix_retail_invoice_item_invoice_id_order_id ON retail_invoice_item(invoice_id, order_id);
CREATE INDEX ix_retail_invoice_item_order_item_id_order_id_product_id ON retail_invoice_item(order_item_id, order_id, product_id);
CREATE TRIGGER trg_retail_invoice_item_key_update BEFORE UPDATE ON retail_invoice_item
WHEN NEW.invoice_item_id IS NOT OLD.invoice_item_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_payment (
    payment_id INTEGER NOT NULL CHECK (payment_id > 0),
    customer_id INTEGER NOT NULL CHECK (customer_id > 0),
    currency_code TEXT NOT NULL CHECK (length(trim(currency_code)) > 0),
    received_on TEXT NOT NULL CHECK (length(trim(received_on)) > 0 AND received_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    amount_minor INTEGER NOT NULL CHECK (amount_minor BETWEEN 0 AND 1000000000000000 AND amount_minor > 0),
    payment_method TEXT NOT NULL CHECK (length(trim(payment_method)) > 0 AND payment_method IN ('card', 'bank_transfer', 'cash')),
    PRIMARY KEY (payment_id),
    UNIQUE (payment_id, customer_id, currency_code),
    FOREIGN KEY (customer_id) REFERENCES retail_customer(customer_id) ON DELETE RESTRICT,
    FOREIGN KEY (currency_code) REFERENCES core_currency(currency_code) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_payment_customer_id ON retail_payment(customer_id);
CREATE INDEX ix_retail_payment_currency_code ON retail_payment(currency_code);
CREATE TRIGGER trg_retail_payment_key_update BEFORE UPDATE ON retail_payment
WHEN NEW.payment_id IS NOT OLD.payment_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_payment_allocation (
    payment_id INTEGER NOT NULL CHECK (payment_id > 0),
    invoice_id INTEGER NOT NULL CHECK (invoice_id > 0),
    customer_id INTEGER NOT NULL CHECK (customer_id > 0),
    currency_code TEXT NOT NULL CHECK (length(trim(currency_code)) > 0),
    amount_minor INTEGER NOT NULL CHECK (amount_minor BETWEEN 0 AND 1000000000000000 AND amount_minor > 0),
    PRIMARY KEY (payment_id, invoice_id),
    FOREIGN KEY (payment_id, customer_id, currency_code) REFERENCES retail_payment(payment_id, customer_id, currency_code) ON DELETE RESTRICT,
    FOREIGN KEY (invoice_id, customer_id, currency_code) REFERENCES retail_invoice(invoice_id, customer_id, currency_code) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_payment_allocation_payment_id_customer_id_cu_1dc44c84 ON retail_payment_allocation(payment_id, customer_id, currency_code);
CREATE INDEX ix_retail_payment_allocation_invoice_id_customer_id_cu_4cf799ba ON retail_payment_allocation(invoice_id, customer_id, currency_code);
CREATE TRIGGER trg_retail_payment_allocation_key_update BEFORE UPDATE ON retail_payment_allocation
WHEN NEW.payment_id IS NOT OLD.payment_id OR NEW.invoice_id IS NOT OLD.invoice_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_return (
    return_id INTEGER NOT NULL CHECK (return_id > 0),
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    customer_id INTEGER NOT NULL CHECK (customer_id > 0),
    return_number TEXT NOT NULL CHECK (length(trim(return_number)) > 0),
    requested_on TEXT NOT NULL CHECK (length(trim(requested_on)) > 0 AND requested_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    received_on TEXT CHECK (length(trim(received_on)) > 0 AND received_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    PRIMARY KEY (return_id),
    UNIQUE (return_number),
    UNIQUE (return_id, order_id),
    UNIQUE (return_id, order_id, customer_id),
    FOREIGN KEY (order_id, customer_id) REFERENCES retail_order(order_id, customer_id) ON DELETE RESTRICT,
    CHECK (received_on IS NULL OR received_on >= requested_on)
) STRICT;

CREATE INDEX ix_retail_return_order_id_customer_id ON retail_return(order_id, customer_id);
CREATE TRIGGER trg_retail_return_key_update BEFORE UPDATE ON retail_return
WHEN NEW.return_id IS NOT OLD.return_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_return_item (
    return_item_id INTEGER NOT NULL CHECK (return_item_id > 0),
    return_id INTEGER NOT NULL CHECK (return_id > 0),
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    invoice_item_id INTEGER NOT NULL CHECK (invoice_item_id > 0),
    product_id INTEGER NOT NULL CHECK (product_id > 0),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
    restock_quantity INTEGER NOT NULL CHECK (restock_quantity BETWEEN 0 AND quantity),
    return_reason TEXT NOT NULL CHECK (length(trim(return_reason)) > 0 AND return_reason IN ('damaged', 'change_of_mind', 'wrong_item')),
    PRIMARY KEY (return_item_id),
    UNIQUE (return_id, invoice_item_id),
    UNIQUE (return_item_id, product_id),
    FOREIGN KEY (return_id, order_id) REFERENCES retail_return(return_id, order_id) ON DELETE RESTRICT,
    FOREIGN KEY (invoice_item_id, order_id, product_id) REFERENCES retail_invoice_item(invoice_item_id, order_id, product_id) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_return_item_return_id_order_id ON retail_return_item(return_id, order_id);
CREATE INDEX ix_retail_return_item_invoice_item_id_order_id_product_id ON retail_return_item(invoice_item_id, order_id, product_id);
CREATE TRIGGER trg_retail_return_item_key_update BEFORE UPDATE ON retail_return_item
WHEN NEW.return_item_id IS NOT OLD.return_item_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_credit_note (
    credit_note_id INTEGER NOT NULL CHECK (credit_note_id > 0),
    return_id INTEGER NOT NULL CHECK (return_id > 0),
    invoice_id INTEGER NOT NULL CHECK (invoice_id > 0),
    order_id INTEGER NOT NULL CHECK (order_id > 0),
    customer_id INTEGER NOT NULL CHECK (customer_id > 0),
    currency_code TEXT NOT NULL CHECK (length(trim(currency_code)) > 0),
    issued_on TEXT NOT NULL CHECK (length(trim(issued_on)) > 0 AND issued_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    subtotal_minor INTEGER NOT NULL CHECK (subtotal_minor BETWEEN 0 AND 1000000000000000),
    discount_minor INTEGER NOT NULL CHECK (discount_minor BETWEEN 0 AND 1000000000000000),
    tax_minor INTEGER NOT NULL CHECK (tax_minor BETWEEN 0 AND 1000000000000000),
    total_minor INTEGER NOT NULL CHECK (total_minor BETWEEN 0 AND 1000000000000000),
    PRIMARY KEY (credit_note_id),
    UNIQUE (return_id, invoice_id),
    UNIQUE (credit_note_id, customer_id, currency_code),
    FOREIGN KEY (return_id, order_id, customer_id) REFERENCES retail_return(return_id, order_id, customer_id) ON DELETE RESTRICT,
    FOREIGN KEY (invoice_id, order_id, customer_id, currency_code) REFERENCES retail_invoice(invoice_id, order_id, customer_id, currency_code) ON DELETE RESTRICT,
    CHECK (discount_minor <= subtotal_minor),
    CHECK (total_minor = subtotal_minor - discount_minor + tax_minor)
) STRICT;

CREATE INDEX ix_retail_credit_note_return_id_order_id_customer_id ON retail_credit_note(return_id, order_id, customer_id);
CREATE INDEX ix_retail_credit_note_invoice_id_order_id_customer_id__e978b3c2 ON retail_credit_note(invoice_id, order_id, customer_id, currency_code);
CREATE TRIGGER trg_retail_credit_note_key_update BEFORE UPDATE ON retail_credit_note
WHEN NEW.credit_note_id IS NOT OLD.credit_note_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_credit_note_item (
    credit_note_item_id INTEGER NOT NULL CHECK (credit_note_item_id > 0),
    credit_note_id INTEGER NOT NULL CHECK (credit_note_id > 0),
    return_item_id INTEGER NOT NULL CHECK (return_item_id > 0),
    subtotal_minor INTEGER NOT NULL CHECK (subtotal_minor BETWEEN 0 AND 1000000000000000),
    discount_minor INTEGER NOT NULL CHECK (discount_minor BETWEEN 0 AND 1000000000000000),
    tax_minor INTEGER NOT NULL CHECK (tax_minor BETWEEN 0 AND 1000000000000000),
    total_minor INTEGER NOT NULL CHECK (total_minor BETWEEN 0 AND 1000000000000000),
    PRIMARY KEY (credit_note_item_id),
    UNIQUE (return_item_id),
    FOREIGN KEY (credit_note_id) REFERENCES retail_credit_note(credit_note_id) ON DELETE RESTRICT,
    FOREIGN KEY (return_item_id) REFERENCES retail_return_item(return_item_id) ON DELETE RESTRICT,
    CHECK (discount_minor <= subtotal_minor),
    CHECK (total_minor = subtotal_minor - discount_minor + tax_minor)
) STRICT;

CREATE INDEX ix_retail_credit_note_item_credit_note_id ON retail_credit_note_item(credit_note_id);
CREATE TRIGGER trg_retail_credit_note_item_key_update BEFORE UPDATE ON retail_credit_note_item
WHEN NEW.credit_note_item_id IS NOT OLD.credit_note_item_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_refund (
    refund_id INTEGER NOT NULL CHECK (refund_id > 0),
    payment_id INTEGER NOT NULL CHECK (payment_id > 0),
    credit_note_id INTEGER NOT NULL CHECK (credit_note_id > 0),
    customer_id INTEGER NOT NULL CHECK (customer_id > 0),
    currency_code TEXT NOT NULL CHECK (length(trim(currency_code)) > 0),
    refunded_on TEXT NOT NULL CHECK (length(trim(refunded_on)) > 0 AND refunded_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    amount_minor INTEGER NOT NULL CHECK (amount_minor BETWEEN 0 AND 1000000000000000 AND amount_minor > 0),
    PRIMARY KEY (refund_id),
    FOREIGN KEY (payment_id, customer_id, currency_code) REFERENCES retail_payment(payment_id, customer_id, currency_code) ON DELETE RESTRICT,
    FOREIGN KEY (credit_note_id, customer_id, currency_code) REFERENCES retail_credit_note(credit_note_id, customer_id, currency_code) ON DELETE RESTRICT
) STRICT;

CREATE INDEX ix_retail_refund_payment_id_customer_id_currency_code ON retail_refund(payment_id, customer_id, currency_code);
CREATE INDEX ix_retail_refund_credit_note_id_customer_id_currency_code ON retail_refund(credit_note_id, customer_id, currency_code);
CREATE TRIGGER trg_retail_refund_key_update BEFORE UPDATE ON retail_refund
WHEN NEW.refund_id IS NOT OLD.refund_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE TABLE retail_inventory_movement (
    movement_id INTEGER NOT NULL CHECK (movement_id > 0),
    warehouse_id INTEGER NOT NULL CHECK (warehouse_id > 0),
    product_id INTEGER NOT NULL CHECK (product_id > 0),
    movement_on TEXT NOT NULL CHECK (length(trim(movement_on)) > 0 AND movement_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    movement_kind TEXT NOT NULL CHECK (length(trim(movement_kind)) > 0 AND movement_kind IN ('opening', 'shipment', 'return')),
    quantity_delta INTEGER NOT NULL,
    shipment_item_id INTEGER CHECK (shipment_item_id > 0),
    return_item_id INTEGER CHECK (return_item_id > 0),
    PRIMARY KEY (movement_id),
    UNIQUE (shipment_item_id),
    UNIQUE (return_item_id),
    FOREIGN KEY (warehouse_id) REFERENCES retail_warehouse(warehouse_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id) REFERENCES retail_product(product_id) ON DELETE RESTRICT,
    FOREIGN KEY (shipment_item_id, product_id) REFERENCES retail_shipment_item(shipment_item_id, product_id) ON DELETE RESTRICT,
    FOREIGN KEY (return_item_id, product_id) REFERENCES retail_return_item(return_item_id, product_id) ON DELETE RESTRICT,
    CHECK ((movement_kind = 'opening' AND quantity_delta > 0 AND shipment_item_id IS NULL AND return_item_id IS NULL) OR (movement_kind = 'shipment' AND quantity_delta < 0 AND shipment_item_id IS NOT NULL AND return_item_id IS NULL) OR (movement_kind = 'return' AND quantity_delta > 0 AND shipment_item_id IS NULL AND return_item_id IS NOT NULL))
) STRICT;

CREATE INDEX ix_retail_inventory_movement_warehouse_id ON retail_inventory_movement(warehouse_id);
CREATE INDEX ix_retail_inventory_movement_product_id ON retail_inventory_movement(product_id);
CREATE INDEX ix_retail_inventory_movement_shipment_item_id_product_id ON retail_inventory_movement(shipment_item_id, product_id);
CREATE INDEX ix_retail_inventory_movement_return_item_id_product_id ON retail_inventory_movement(return_item_id, product_id);
CREATE TRIGGER trg_retail_inventory_movement_key_update BEFORE UPDATE ON retail_inventory_movement
WHEN NEW.movement_id IS NOT OLD.movement_id
BEGIN SELECT RAISE(ABORT, 'primary key is immutable'); END;

CREATE UNIQUE INDEX uq_retail_product_supplier_preferred ON retail_product_supplier(product_id) WHERE is_preferred = 1;
CREATE TRIGGER trg_retail_category_cycle_insert BEFORE INSERT ON retail_category
WHEN NEW.parent_category_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'retail_category hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(category_id) AS (
            SELECT NEW.parent_category_id
            UNION
            SELECT c.parent_category_id FROM retail_category c
            JOIN ancestors a ON c.category_id = a.category_id
            WHERE c.parent_category_id IS NOT NULL
        ) SELECT 1 FROM ancestors WHERE category_id = NEW.category_id
    );
END;

CREATE VIEW vw_retail_inventory_balance AS
SELECT w.warehouse_id, w.warehouse_code, p.product_id, p.product_code,
       COALESCE(SUM(m.quantity_delta), 0) AS quantity_on_hand
FROM retail_warehouse w CROSS JOIN retail_product p
LEFT JOIN retail_inventory_movement m
    ON m.warehouse_id = w.warehouse_id AND m.product_id = p.product_id
GROUP BY w.warehouse_id, w.warehouse_code, p.product_id, p.product_code;

CREATE VIEW vw_retail_invoice_balance AS
WITH paid AS (
    SELECT invoice_id, SUM(amount_minor) AS paid_minor
    FROM retail_payment_allocation GROUP BY invoice_id
), credited AS (
    SELECT invoice_id, SUM(total_minor) AS credited_minor
    FROM retail_credit_note GROUP BY invoice_id
), refunded AS (
    SELECT c.invoice_id, SUM(r.amount_minor) AS refunded_minor
    FROM retail_refund r JOIN retail_credit_note c ON c.credit_note_id = r.credit_note_id
    GROUP BY c.invoice_id
)
SELECT i.invoice_id, i.invoice_number, i.order_id, i.customer_id, i.currency_code,
       i.issued_on, i.due_on, i.total_minor,
       COALESCE(c.credited_minor, 0) AS credited_minor,
       COALESCE(p.paid_minor, 0) AS paid_minor,
       COALESCE(r.refunded_minor, 0) AS refunded_minor,
       i.total_minor - COALESCE(c.credited_minor, 0) - COALESCE(p.paid_minor, 0)
           + COALESCE(r.refunded_minor, 0) AS balance_minor
FROM retail_invoice i LEFT JOIN paid p ON p.invoice_id = i.invoice_id
LEFT JOIN credited c ON c.invoice_id = i.invoice_id
LEFT JOIN refunded r ON r.invoice_id = i.invoice_id;

CREATE VIEW vw_retail_customer_balance AS
SELECT customer_id, currency_code, SUM(total_minor) AS invoiced_minor,
       SUM(credited_minor) AS credited_minor, SUM(paid_minor) AS paid_minor,
       SUM(refunded_minor) AS refunded_minor, SUM(balance_minor) AS balance_minor
FROM vw_retail_invoice_balance GROUP BY customer_id, currency_code;

CREATE VIEW vw_retail_sales_by_currency AS
WITH sales AS (
    SELECT currency_code, SUM(total_minor) AS billed_minor,
           SUM(credited_minor) AS credited_minor, SUM(paid_minor) AS allocated_minor
    FROM vw_retail_invoice_balance GROUP BY currency_code
), cash AS (
    SELECT currency_code, SUM(amount_minor) AS received_minor
    FROM retail_payment GROUP BY currency_code
), refunds AS (
    SELECT currency_code, SUM(amount_minor) AS refunded_minor
    FROM retail_refund GROUP BY currency_code
), currencies AS (
    SELECT currency_code FROM sales UNION SELECT currency_code FROM cash
)
SELECT c.currency_code, COALESCE(s.billed_minor, 0) AS billed_minor,
       COALESCE(s.credited_minor, 0) AS credited_minor,
       COALESCE(s.billed_minor, 0) - COALESCE(s.credited_minor, 0) AS net_sales_minor,
       COALESCE(p.received_minor, 0) AS received_cash_minor,
       COALESCE(p.received_minor, 0) - COALESCE(s.allocated_minor, 0) AS unallocated_cash_minor,
       COALESCE(p.received_minor, 0) - COALESCE(r.refunded_minor, 0) AS net_cash_minor,
       COALESCE(s.allocated_minor, 0) - COALESCE(r.refunded_minor, 0) AS net_allocated_cash_minor
FROM currencies c LEFT JOIN sales s ON s.currency_code = c.currency_code
LEFT JOIN cash p ON p.currency_code = c.currency_code
LEFT JOIN refunds r ON r.currency_code = c.currency_code;

CREATE VIEW vw_retail_order_summary AS
WITH quantities AS (
    SELECT order_id, SUM(quantity) AS ordered_quantity FROM retail_order_item GROUP BY order_id
), shipped AS (
    SELECT order_id, SUM(quantity) AS shipped_quantity FROM retail_shipment_item GROUP BY order_id
)
SELECT o.order_id, o.order_number, o.customer_id, p.display_name AS customer_name,
       o.order_status, o.currency_code, o.total_minor,
       q.ordered_quantity, COALESCE(s.shipped_quantity, 0) AS shipped_quantity
FROM retail_order o JOIN retail_customer c ON c.customer_id = o.customer_id
JOIN core_party p ON p.party_id = c.party_id
JOIN quantities q ON q.order_id = o.order_id LEFT JOIN shipped s ON s.order_id = o.order_id;
CREATE TRIGGER trg_retail_category_cycle_update BEFORE UPDATE ON retail_category
WHEN NEW.parent_category_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'retail_category hierarchy cycle') WHERE EXISTS (
        WITH RECURSIVE ancestors(category_id) AS (
            SELECT NEW.parent_category_id
            UNION
            SELECT c.parent_category_id FROM retail_category c
            JOIN ancestors a ON c.category_id = a.category_id
            WHERE c.parent_category_id IS NOT NULL
        ) SELECT 1 FROM ancestors WHERE category_id = NEW.category_id
    );
END;
