# Database design

## ER diagram
```mermaid
erDiagram
    suppliers ||--o{ supplier_products : offers
    products ||--o{ supplier_products : "supplied as"
    products ||--o{ inventory : "stocked as"
    warehouses ||--o{ inventory : holds
    suppliers ||--o{ purchase_orders : receives
    purchase_orders ||--|{ purchase_order_items : contains
    products ||--o{ purchase_order_items : "ordered as"
    customers ||--o{ orders : places
    warehouses ||--o{ orders : fulfils
    orders ||--|{ order_items : contains
    products ||--o{ order_items : "sold as"
    orders ||--o{ shipments : "shipped by"
    inventory ||--o{ inventory_movements : "history of"

    suppliers { int supplier_id PK
        string supplier_name
        string location
        string contact_email
        timestamptz created_at }
    warehouses { int warehouse_id PK
        string warehouse_name
        string location
        int capacity
        timestamptz created_at }
    products { int product_id PK
        string product_name
        string category
        numeric unit_price
        timestamptz created_at }
    customers { int customer_id PK
        string customer_name
        string region
        string email
        timestamptz created_at }
    supplier_products { int supplier_product_id PK
        int supplier_id FK
        int product_id FK
        numeric unit_cost
        int lead_time_days }
    inventory { int inventory_id PK
        int product_id FK
        int warehouse_id FK
        int quantity
        int reorder_level
        timestamptz last_updated }
    purchase_orders { int po_id PK
        int supplier_id FK
        date order_date
        date expected_date
        date received_date
        string status }
    purchase_order_items { int po_item_id PK
        int po_id FK
        int product_id FK
        int quantity
        numeric unit_cost }
    orders { int order_id PK
        int customer_id FK
        int warehouse_id FK
        date order_date
        string status }
    order_items { int order_item_id PK
        int order_id FK
        int product_id FK
        int quantity
        numeric unit_price }
    shipments { int shipment_id PK
        int order_id FK
        date shipped_date
        date expected_delivery
        date actual_delivery
        string status }
    inventory_movements { bigint movement_id PK
        int inventory_id FK
        int old_quantity
        int new_quantity
        string reason
        timestamptz changed_at }
```

## Normalisation
The schema is in third normal form. `order_items.unit_price` and `purchase_order_items.unit_cost` are
deliberate historical copies: a later price change must not rewrite past revenue.

## Integrity rules
- `UNIQUE (product_id, warehouse_id)` on inventory; similar uniqueness on supplier-product and order lines.
- `CHECK`: quantity >= 0, positive prices, costs, capacity and line quantities.
- Status and date consistency: a purchase order is `Received` exactly when it has a `received_date`;
  a shipment is `Delivered` exactly when it has an `actual_delivery`.

## Objects beyond tables
| Object | Purpose |
|---|---|
| `v_inventory_overview` | Stock with value and risk class |
| `v_supplier_performance` | On-time %, delay and reliability score |
| `v_shipment_performance` | Delay, late and overdue flags |
| `v_product_sales_summary` | Units and revenue per product |
| `stock_risk_level`, `supplier_reliability_score`, `app_as_of_date` | Shared business definitions |
| `trg_inventory_movement` | Audit history on stock changes |

Indexes are listed in [`database/indexes.sql`](../database/indexes.sql), including a partial index on
open shipments. Inspect plans with the `EXPLAIN ANALYZE` statements in `sql/advanced_analytics.sql`.
