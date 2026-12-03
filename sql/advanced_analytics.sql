-- ADVANCED: demand risk, transactions and query plans.

-- 1. Demand risk: rising demand + under 30 days of cover (chained CTEs)
WITH demand AS (
    SELECT oi.product_id,
           COALESCE(SUM(oi.quantity) FILTER (WHERE o.order_date >  app_as_of_date() - 30), 0) AS recent,
           COALESCE(SUM(oi.quantity) FILTER (WHERE o.order_date <= app_as_of_date() - 30), 0) AS previous
    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status <> 'Cancelled' AND o.order_date > app_as_of_date() - 60
    GROUP BY oi.product_id
),
stock AS (
    SELECT product_id, SUM(quantity) AS on_hand FROM inventory GROUP BY product_id
)
SELECT p.product_name, d.previous, d.recent, s.on_hand,
       ROUND(100.0 * (d.recent - d.previous) / d.previous, 1) AS growth_pct,
       ROUND(s.on_hand / (d.recent / 30.0), 1)                AS days_of_cover
FROM demand d
JOIN stock s    USING (product_id)
JOIN products p USING (product_id)
WHERE d.previous >= 10
  AND d.recent >= d.previous * 1.25
  AND s.on_hand < d.recent
ORDER BY days_of_cover;

-- 2. Transaction: transfer stock between warehouses, then ROLLBACK (demonstration only).
--    The UPDATE fires trg_inventory_movement, and CHECK (quantity >= 0) rejects overdrafts.
BEGIN;
SELECT set_config('supplychainx.reason', 'demo transfer', true);
SELECT inventory_id, quantity FROM inventory WHERE inventory_id IN (1, 2) ORDER BY inventory_id FOR UPDATE;
UPDATE inventory SET quantity = quantity + 5 WHERE inventory_id = 1;
UPDATE inventory SET quantity = quantity + 5 WHERE inventory_id = 2;
SELECT * FROM inventory_movements ORDER BY movement_id DESC LIMIT 2;
ROLLBACK;

-- 3. Query plans. Look for index scans on selective predicates and hash joins on full aggregations.
EXPLAIN ANALYZE
SELECT o.order_date, SUM(oi.quantity * oi.unit_price)
FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.order_date BETWEEN DATE '2026-11-01' AND DATE '2026-11-07'
GROUP BY o.order_date;

EXPLAIN ANALYZE
SELECT shipment_id FROM shipments
WHERE actual_delivery IS NULL AND expected_delivery < DATE '2026-11-30';

EXPLAIN ANALYZE
SELECT * FROM v_supplier_performance WHERE supplier_id = 7;
