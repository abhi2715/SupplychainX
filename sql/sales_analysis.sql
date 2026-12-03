-- SALES AND DEMAND ANALYSIS. Cancelled orders are excluded.

-- 1. Totals
SELECT COUNT(DISTINCT o.order_id) AS orders, SUM(oi.quantity) AS units,
       SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled';

-- 2. Monthly revenue, month-over-month change and running total (CTE, LAG, SUM OVER)
WITH monthly AS (
    SELECT date_trunc('month', o.order_date)::date AS month, SUM(oi.quantity * oi.unit_price) AS revenue
    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status <> 'Cancelled'
    GROUP BY 1
)
SELECT month, revenue,
       ROUND(100.0 * (revenue / NULLIF(LAG(revenue) OVER (ORDER BY month), 0) - 1), 2) AS mom_pct,
       SUM(revenue) OVER (ORDER BY month) AS cumulative_revenue
FROM monthly
ORDER BY month;

-- 3. Top products overall and within category (ROW_NUMBER, RANK, DENSE_RANK)
SELECT product_name, category, units_sold,
       ROW_NUMBER() OVER (ORDER BY units_sold DESC, product_id) AS row_num,
       RANK()       OVER (ORDER BY units_sold DESC)             AS overall_rank,
       DENSE_RANK() OVER (PARTITION BY category ORDER BY units_sold DESC) AS category_rank
FROM v_product_sales_summary
ORDER BY units_sold DESC
LIMIT 20;

-- 4. Products with above-average demand (subquery)
SELECT product_name, units_sold
FROM v_product_sales_summary
WHERE units_sold > (SELECT AVG(units_sold) FROM v_product_sales_summary)
ORDER BY units_sold DESC
LIMIT 25;

-- 5. Daily demand with 7-day moving average (AVG OVER with a window frame)
WITH days AS (
    SELECT d::date AS day
    FROM generate_series(app_as_of_date() - 59, app_as_of_date(), INTERVAL '1 day') d
),
sold AS (
    SELECT o.order_date AS day, SUM(oi.quantity) AS units
    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status <> 'Cancelled'
    GROUP BY o.order_date
)
SELECT days.day, COALESCE(sold.units, 0) AS units,
       ROUND(AVG(COALESCE(sold.units, 0)) OVER (ORDER BY days.day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2)
           AS moving_avg_7d
FROM days LEFT JOIN sold USING (day)
ORDER BY days.day;

-- 6. Sales by category
SELECT category, SUM(units_sold) AS units, SUM(revenue) AS revenue
FROM v_product_sales_summary
GROUP BY category
ORDER BY revenue DESC;
