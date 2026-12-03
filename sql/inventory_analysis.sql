-- INVENTORY ANALYSIS   (psql "$DATABASE_URL" -f sql/inventory_analysis.sql)

-- 1. Products at or below reorder level, most urgent first (multi-table JOIN)
SELECT p.product_name, w.warehouse_name, i.quantity, i.reorder_level,
       i.reorder_level - i.quantity AS shortfall
FROM inventory i
INNER JOIN products   p ON p.product_id   = i.product_id
INNER JOIN warehouses w ON w.warehouse_id = i.warehouse_id
WHERE i.quantity <= i.reorder_level
ORDER BY i.quantity::numeric / i.reorder_level, shortfall DESC
LIMIT 25;

-- 2. Risk classification per warehouse (conditional aggregation)
SELECT warehouse_name,
       COUNT(*) FILTER (WHERE risk_level = 'HIGH')   AS high_risk,
       COUNT(*) FILTER (WHERE risk_level = 'MEDIUM') AS medium_risk,
       COUNT(*) FILTER (WHERE risk_level = 'LOW')    AS low_risk,
       SUM(stock_value)                              AS stock_value
FROM v_inventory_overview
GROUP BY warehouse_name
ORDER BY high_risk DESC;

-- 3. Overstock: more than 4x the reorder level
SELECT product_name, warehouse_name, quantity, reorder_level, stock_ratio, stock_value
FROM v_inventory_overview
WHERE quantity > reorder_level * 4
ORDER BY stock_value DESC
LIMIT 25;

-- 4. Warehouses holding above-average inventory value (CTE + subquery)
WITH warehouse_value AS (
    SELECT warehouse_id, warehouse_name, SUM(stock_value) AS stock_value
    FROM v_inventory_overview
    GROUP BY warehouse_id, warehouse_name
)
SELECT warehouse_name, stock_value,
       ROUND(stock_value - (SELECT AVG(stock_value) FROM warehouse_value), 2) AS above_average_by
FROM warehouse_value
WHERE stock_value > (SELECT AVG(stock_value) FROM warehouse_value)
ORDER BY stock_value DESC;

-- 5. Category share of inventory value (SUM() OVER)
SELECT category, SUM(stock_value) AS stock_value,
       ROUND(100.0 * SUM(stock_value) / SUM(SUM(stock_value)) OVER (), 2) AS share_pct,
       MIN(quantity) AS min_qty, MAX(quantity) AS max_qty, ROUND(AVG(quantity), 1) AS avg_qty
FROM v_inventory_overview
GROUP BY category
ORDER BY stock_value DESC;

-- 6. Products with no inventory record anywhere (LEFT JOIN anti-join)
SELECT p.product_id, p.product_name
FROM products p
LEFT JOIN inventory i ON i.product_id = p.product_id
WHERE i.inventory_id IS NULL;
