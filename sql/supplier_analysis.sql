-- SUPPLIER ANALYSIS. Delivery metrics use RECEIVED purchase orders only.

-- 1. On-time delivery % = on-time received / total received * 100
SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE received_date <= expected_date) / NULLIF(COUNT(*), 0), 2) AS on_time_pct,
       ROUND(AVG(received_date - expected_date) FILTER (WHERE received_date > expected_date), 2) AS avg_delay_days
FROM purchase_orders
WHERE status = 'Received';

-- 2. Reliability ranking (view + RANK)
SELECT RANK() OVER (ORDER BY reliability_score DESC) AS rank,
       supplier_name, location, received_orders, on_time_pct, avg_delay_days, reliability_score
FROM v_supplier_performance
WHERE reliability_score IS NOT NULL
ORDER BY rank
LIMIT 20;

-- 3. Suppliers with repeated late deliveries (JOIN + GROUP BY + HAVING)
SELECT s.supplier_name,
       COUNT(*) AS late_orders,
       MAX(po.received_date - po.expected_date) AS worst_delay_days
FROM suppliers s
INNER JOIN purchase_orders po ON po.supplier_id = s.supplier_id
WHERE po.received_date > po.expected_date
GROUP BY s.supplier_id, s.supplier_name
HAVING COUNT(*) >= 3
ORDER BY late_orders DESC;

-- 4. Suppliers below average reliability (subquery)
SELECT supplier_name, reliability_score
FROM v_supplier_performance
WHERE reliability_score < (SELECT AVG(reliability_score) FROM v_supplier_performance)
ORDER BY reliability_score;

-- 5. Performance by location
SELECT location,
       COUNT(*) AS suppliers,
       ROUND(100.0 * SUM(on_time_orders) / NULLIF(SUM(received_orders), 0), 2) AS on_time_pct
FROM v_supplier_performance
GROUP BY location
ORDER BY on_time_pct DESC;

-- 6. Best three suppliers per location (ROW_NUMBER with PARTITION BY)
WITH ranked AS (
    SELECT location, supplier_name, reliability_score,
           ROW_NUMBER() OVER (PARTITION BY location ORDER BY reliability_score DESC NULLS LAST) AS rn
    FROM v_supplier_performance
)
SELECT * FROM ranked WHERE rn <= 3 ORDER BY location, rn;
