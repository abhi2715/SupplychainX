-- Functions and views shared by the API and the ad-hoc SQL in sql/.

-- "Today" for analytics. The demo data is historical, so using CURRENT_DATE would make
-- every open shipment look overdue as time passes. We use the latest order date instead.
CREATE OR REPLACE FUNCTION app_as_of_date() RETURNS date AS $$
    SELECT COALESCE((SELECT MAX(order_date) FROM orders), CURRENT_DATE);
$$ LANGUAGE sql STABLE;

-- Stock risk rule:  HIGH: qty <= reorder level;  MEDIUM: qty <= 1.5 x reorder level;  else LOW.
CREATE OR REPLACE FUNCTION stock_risk_level(qty integer, reorder integer) RETURNS text AS $$
    SELECT CASE WHEN qty <= reorder       THEN 'HIGH'
                WHEN qty <= reorder * 1.5 THEN 'MEDIUM'
                ELSE 'LOW' END;
$$ LANGUAGE sql IMMUTABLE;

-- Supplier reliability score (0-100), the single definition used everywhere:
--     score = 0.7 * on_time_pct  +  0.3 * MAX(0, 100 - 10 * avg_days_late)
-- avg_days_late averages over ALL received POs (early / on-time count as 0 days).
-- NULL when the supplier has no received purchase orders.
CREATE OR REPLACE FUNCTION supplier_reliability_score(on_time_pct numeric, avg_days_late numeric)
RETURNS numeric AS $$
    SELECT CASE WHEN on_time_pct IS NULL THEN NULL
           ELSE ROUND(0.7 * on_time_pct + 0.3 * GREATEST(0, 100 - 10 * COALESCE(avg_days_late, 0)), 2) END;
$$ LANGUAGE sql IMMUTABLE;

CREATE OR REPLACE VIEW v_inventory_overview AS
SELECT i.inventory_id, i.product_id, p.product_name, p.category, p.unit_price,
       i.warehouse_id, w.warehouse_name, w.location AS warehouse_location,
       i.quantity, i.reorder_level,
       (i.quantity * p.unit_price)::numeric(16,2)    AS stock_value,   -- valued at list price
       stock_risk_level(i.quantity, i.reorder_level) AS risk_level,
       ROUND(i.quantity::numeric / i.reorder_level, 2) AS stock_ratio,
       i.last_updated
FROM inventory i
JOIN products   p ON p.product_id   = i.product_id
JOIN warehouses w ON w.warehouse_id = i.warehouse_id;

-- LEFT JOIN keeps suppliers that have no purchase orders yet.
CREATE OR REPLACE VIEW v_supplier_performance AS
WITH stats AS (
    SELECT s.supplier_id, s.supplier_name, s.location,
           COUNT(po.po_id)                                           AS total_orders,
           COUNT(*) FILTER (WHERE po.status = 'Received')            AS received_orders,
           COUNT(*) FILTER (WHERE po.status = 'Received'
                              AND po.received_date <= po.expected_date) AS on_time_orders,
           COUNT(*) FILTER (WHERE po.received_date > po.expected_date)  AS late_orders,
           AVG(po.received_date - po.expected_date)
               FILTER (WHERE po.received_date > po.expected_date)    AS avg_delay_when_late,
           AVG(GREATEST(po.received_date - po.expected_date, 0))
               FILTER (WHERE po.status = 'Received')                 AS avg_days_late
    FROM suppliers s
    LEFT JOIN purchase_orders po ON po.supplier_id = s.supplier_id
    GROUP BY s.supplier_id, s.supplier_name, s.location
)
SELECT supplier_id, supplier_name, location, total_orders, received_orders, on_time_orders, late_orders,
       ROUND(100.0 * on_time_orders / NULLIF(received_orders, 0), 2) AS on_time_pct,
       ROUND(avg_delay_when_late, 2) AS avg_delay_days,
       supplier_reliability_score(100.0 * on_time_orders / NULLIF(received_orders, 0), avg_days_late)
           AS reliability_score
FROM stats;

-- is_late    : delivered after the expected date (completed, historical)
-- is_overdue : still undelivered and the expected date has passed (open)
CREATE OR REPLACE VIEW v_shipment_performance AS
SELECT s.shipment_id, s.order_id, o.order_date, o.warehouse_id, w.warehouse_name,
       c.customer_name, c.region,
       s.shipped_date, s.expected_delivery, s.actual_delivery, s.status,
       s.actual_delivery - s.expected_delivery AS delay_days,          -- NULL while undelivered
       s.actual_delivery - s.shipped_date      AS delivery_days,
       COALESCE(s.actual_delivery > s.expected_delivery, FALSE)                  AS is_late,
       (s.actual_delivery IS NULL AND s.expected_delivery < app_as_of_date())    AS is_overdue,
       CASE WHEN s.actual_delivery IS NULL
            THEN GREATEST(app_as_of_date() - s.expected_delivery, 0) END         AS days_overdue
FROM shipments s
JOIN orders     o ON o.order_id     = s.order_id
JOIN warehouses w ON w.warehouse_id = o.warehouse_id
JOIN customers  c ON c.customer_id  = o.customer_id;

-- Cancelled orders are not sales.
CREATE OR REPLACE VIEW v_product_sales_summary AS
SELECT p.product_id, p.product_name, p.category, p.unit_price,
       COALESCE(SUM(s.quantity), 0)                                     AS units_sold,
       COALESCE(SUM(s.quantity * s.unit_price), 0)::numeric(16,2)       AS revenue,
       COUNT(DISTINCT s.order_id)                                       AS order_count,
       MAX(s.order_date)                                                AS last_sold_date
FROM products p
LEFT JOIN (SELECT oi.product_id, oi.quantity, oi.unit_price, o.order_id, o.order_date
           FROM order_items oi
           JOIN orders o ON o.order_id = oi.order_id
           WHERE o.status <> 'Cancelled') s ON s.product_id = p.product_id
GROUP BY p.product_id, p.product_name, p.category, p.unit_price;
