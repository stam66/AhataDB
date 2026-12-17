-- Customer and supplier identities share Core parties. No photographs or assets required.
SELECT c.customer_code, p.display_name, p.party_kind
FROM retail_customer c JOIN core_party p ON p.party_id = c.party_id
ORDER BY c.customer_id LIMIT 20;

-- The order summary avoids multiplying quantities by joining invoices or payments.
SELECT order_number, customer_name, order_status, currency_code,
       ordered_quantity, shipped_quantity, total_minor
FROM vw_retail_order_summary ORDER BY order_id LIMIT 20;

-- Positive balances are receivables. Negative balances are paid credits awaiting refund.
SELECT invoice_number, currency_code, total_minor, credited_minor,
       paid_minor, refunded_minor, balance_minor
FROM vw_retail_invoice_balance ORDER BY invoice_id LIMIT 20;

-- Keep currencies separate. Convert minor units using the currency's scale for display only.
SELECT s.currency_code, c.minor_unit_digits, s.billed_minor,
       s.credited_minor, s.net_sales_minor, s.received_cash_minor,
       s.unallocated_cash_minor, s.net_cash_minor, s.net_allocated_cash_minor
FROM vw_retail_sales_by_currency s JOIN core_currency c USING (currency_code)
ORDER BY s.currency_code;

-- Inventory balances are derived entirely from signed stock movements.
SELECT warehouse_code, product_code, quantity_on_hand
FROM vw_retail_inventory_balance ORDER BY warehouse_id, product_id LIMIT 20;

-- Return quantities distinguish restocked goods from damaged/non-restockable goods.
SELECT r.return_number, r.requested_on, r.received_on, i.product_id,
       i.quantity, i.restock_quantity, i.return_reason
FROM retail_return r JOIN retail_return_item i ON i.return_id = r.return_id
ORDER BY r.return_id, i.return_item_id LIMIT 20;
