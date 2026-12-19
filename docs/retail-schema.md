# Ahata Retail schema and accounting rules

Phase 2 adds 23 Retail domain tables to the 13 Core domain tables. The DDL is [`schema/retail.sql`](../schema/retail.sql), with Core 0.2.0 as its only database dependency. No Media or Health tables, network client, downloaded assets or BLOBs are required.

```mermaid
flowchart LR
  Party[Core party] --> Customer[Customer / supplier roles]
  Product[Product + category + prices] --> Item[Order item + discount]
  Customer --> Order[Order]
  Order --> Item
  Item --> Ship[Shipment item]
  Ship --> Invoice[Invoice item]
  Invoice --> Return[Return item]
  Return --> Credit[Credit note item]
  Payment[Payment + allocation] --> Invoice
  Credit --> Refund[Refund against original allocated payment]
  Payment --> Refund
  Ship --> Ledger[Signed inventory movements]
  Return --> Ledger
```

## Tables

| Tables | Purpose and important keys |
| --- | --- |
| `retail_customer`, `retail_supplier` | Synthetic Core party roles; each role has a unique party and business code. Both people and organisations are supported. |
| `retail_category` | Single-parent category tree; immutable IDs and insert/update cycle guards. |
| `retail_product` | Unique SKU/code, original Unicode name/description, primary category, `each` unit and active flag. No stock or current price is duplicated here. |
| `retail_product_supplier` | Many-to-many product sourcing, supplier SKU and at most one preferred supplier. Validation requires exactly one preferred supplier per product. |
| `retail_product_price` | Explicit integer minor-unit price per product/currency. These are independent synthetic prices, not exchange rates. Each is 5–150 major units, multiplied per currency by the fixture's `price_multipliers` (JPY × 100) so amounts are plausible in that currency. |
| `retail_warehouse` | Unique warehouse code and Core location. A composite FK keeps the location in the operating organisation. |
| `retail_discount` | Percentage promotion catalogue, basis-point rate and half-open validity interval. |
| `retail_order` | Customer, selling organisation, matching warehouse, currency, customer-owned billing/shipping addresses, date, fulfilment status and component totals. |
| `retail_order_item` | Unique line number within order, product, quantity, captured unit price, illustrative tax rate, subtotal/discount/tax/total. |
| `retail_order_item_discount` | At most one applied percentage discount per line, retaining the applied rate and amount separately from the catalogue. |
| `retail_shipment`, `retail_shipment_item` | Dated fulfilment from the order's warehouse; composite FKs preserve shipment/order/item/product context. Multiple shipments are supported. |
| `retail_invoice`, `retail_invoice_item` | Dated issued invoices and due dates; quantities reference order items and must already be fulfilled. Multiple invoices are supported by the schema and validator. |
| `retail_payment`, `retail_payment_allocation` | Positive received cash and many-to-many invoice allocations. Composite FKs require the same customer and currency throughout. Unallocated cash is allowed. No real bank/card details are included. |
| `retail_return`, `retail_return_item` | RMA requests with optional receipt date, referring to billed/fulfilled items. Returned quantity and actual restock quantity are distinct. |
| `retail_credit_note`, `retail_credit_note_item` | Credits for received returns, tied to the correct invoice. One credit line per return item, and one note per return/invoice pair. |
| `retail_refund` | Positive cash refund against both a credit note and the original payment. Same-customer/currency FKs apply, and validation verifies that the payment was allocated to that invoice. |
| `retail_inventory_movement` | Signed opening, shipment and restock movements. Exactly one negative movement is required per shipment item, and one positive movement per restocked return item. |

All tables are STRICT. Required fields, flags, scalar ranges, local amount arithmetic and document identities are constrained in SQL. Master deletion is restricted. Primary keys are immutable. Foreign keys have supporting indexes unless an existing primary/unique key already covers their leading columns.

## Money and quantities

Amounts are integers in the currency's minor units, with currency scale held in Core. JPY examples use zero decimal places. A stored amount of `123` represents 123 yen or 1.23 pounds according to its currency. Never sum amounts across currencies. Supported amounts are 0 through `10^15` minor units; cash payments, allocations and refunds must be positive. Item quantities are integral units from 1 through 1,000. Weighted goods, foreign-exchange settlement and procurement accounting are outside this phase.

For an order item, subtotal is quantity × captured unit price. A percentage discount uses `Decimal` and `ROUND_HALF_UP` to the nearest minor unit, with a local precision context. Illustrative tax is rounded the same way on subtotal less discount. Total is subtotal − discount + tax. There is no binary floating-point money. Discount and tax examples do not represent jurisdictional tax rules.

Partial invoicing and return credits allocate **each component separately** using cumulative integer floors. For component amount `A`, total quantity `Q`, previously allocated quantity `o` and new quantity `q`, the allocation is `floor(A × (o+q)/Q) − floor(A × o/Q)`. Thus five minor units across three units allocate as 1, 2 and 2, conserving every minor unit on completion. Total is then reconstructed from the allocated components. Invoice lines are sequenced by issue date, invoice ID and line ID. Credit lines use issue date, note ID and line ID. Changing finalized history may require reallocating later lines; this is a static example dataset, not a posting API.

The schema supports multiple shipments/invoices/returns. The initial generator emits one shipment and one invoice per fulfilled or partially fulfilled order, with up to two payments and repeated partial returns on selected invoice items. Pending and cancelled orders have no shipments or invoices. Invoice due dates may be after the simulation date; event dates may not.

## Cross-row validation

The source validator and read-only database validator enforce these rules before a generated file replaces output:

- Document headers reconcile exactly to their lines. A customer's billing/shipping addresses must belong to its Core party, and the selling organisation cannot buy from itself.
- Fulfilled quantities never exceed ordered quantities, and order status agrees with fulfilment. Invoiced quantities cannot exceed quantities shipped by the invoice issue date.
- Payment allocations cannot exceed a payment's received amount or an invoice's original total. Received payments cannot predate the invoice they settle.
- Pending and received return quantities together cannot exceed the billed quantity. Pending returns cannot be restocked or credited. Credits allocate the original invoice components and cannot exceed them.
- Refunds cannot exceed their credit note, the original invoice-specific payment allocation, or the paid credit available at the refund date. Credits first reduce receivables; only resulting paid credit can be refunded. Unallocated cash cannot finance these return refunds.
- Shipment and restock movements match the original product, warehouse, quantity and event date. Opening stock precedes activity, and running quantity is never negative when ordered by movement date and ID. Damaged goods generate no restock.

These aggregate and temporal rules are validator checks, not a claim that every arbitrary SQL edit is prevented by triggers. SQL itself enforces composite identity/currency FKs, scalar/local arithmetic, uniqueness and category cycles. Use `ahatadb validate ... --no-digest-check` after intentional edits to check semantics without requiring original source values/counts.

## Views

- `vw_retail_inventory_balance`: one warehouse/product balance from the movement ledger, including zero balances.
- `vw_retail_invoice_balance`: one row per invoice, with original total, credits, allocated payments, refunds and balance = total − credits − payments + refunds. Positive is receivable, negative is paid credit awaiting refund.
- `vw_retail_customer_balance`: aggregates invoice balances by customer **and currency**.
- `vw_retail_sales_by_currency`: billed/credited/net invoiced sales, received cash, unallocated cash, net cash after refunds, and net allocated cash, kept separate by currency. Actual cash includes unallocated receipts; invoice balances use allocations.
- `vw_retail_order_summary`: customer display name, status and ordered/shipped quantities without joins that multiply detail rows.

[`retail-examples.sql`](retail-examples.sql) provides executable teaching queries.
