-- SHIPMENT ANALYSIS. Delay = actual - expected. Undelivered shipments are handled separately.

-- 1. Headline metrics
SELECT COUNT(*) AS total,
       COUNT(*) FILTER (WHERE status = 'Delivered') AS delivered,
       COUNT(*) FILTER (WHERE is_late)    AS delivered_late,
       COUNT(*) FILTER (WHERE is_overdue) AS overdue_open,
       ROUND(AVG(delivery_days), 2)                     AS avg_delivery_days,
       ROUND(AVG(delay_days) FILTER (WHERE is_late), 2) AS avg_delay_days
FROM v_shipment_performance;

-- 2. Delayed shipments by warehouse
SELECT warehouse_name,
       COUNT(*) FILTER (WHERE is_late OR is_overdue) AS delayed,
       ROUND(100.0 * COUNT(*) FILTER (WHERE is_late OR is_overdue) / COUNT(*), 2) AS delayed_pct
FROM v_shipment_performance
GROUP BY warehouse_name
ORDER BY delayed_pct DESC;

-- 3. Monthly late rate with previous and next month (LAG / LEAD)
WITH monthly AS (
    SELECT date_trunc('month', expected_delivery)::date AS month,
           ROUND(100.0 * COUNT(*) FILTER (WHERE is_late) / COUNT(*), 2) AS late_pct
    FROM v_shipment_performance
    WHERE status = 'Delivered' AND expected_delivery <= app_as_of_date()
    GROUP BY 1
)
SELECT month, late_pct,
       LAG(late_pct)  OVER (ORDER BY month) AS previous_month,
       LEAD(late_pct) OVER (ORDER BY month) AS next_month
FROM monthly
ORDER BY month;

-- 4. Recurring delay pattern: late rate by weekday of dispatch
SELECT to_char(shipped_date, 'Dy') AS ship_day,
       COUNT(*) AS delivered,
       ROUND(100.0 * COUNT(*) FILTER (WHERE is_late) / COUNT(*), 2) AS late_pct
FROM v_shipment_performance
WHERE status = 'Delivered'
GROUP BY 1, EXTRACT(ISODOW FROM shipped_date)
ORDER BY EXTRACT(ISODOW FROM shipped_date);

-- 5. Open shipments past their expected date (uses the partial index idx_shipments_open)
SELECT shipment_id, order_id, status, expected_delivery,
       app_as_of_date() - expected_delivery AS days_overdue
FROM shipments
WHERE actual_delivery IS NULL AND expected_delivery < app_as_of_date()
ORDER BY expected_delivery
LIMIT 25;
