"""Demand and sales analytics. SQL aggregates; Pandas/NumPy do the time-series statistics."""
from datetime import timedelta

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.database import fetch_all, fetch_one
from app.utils import filters as f

WINDOW = 7


def sales_summary(db: Session, flt: f.Filters) -> dict:
    return fetch_one(db, f"""
        SELECT COUNT(DISTINCT o.order_id)                  AS total_orders,
               COALESCE(SUM(oi.quantity), 0)               AS units_sold,
               COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS revenue
        {f.SALES_FROM}
    """, flt.params())


def monthly_sales(db: Session, flt: f.Filters) -> list[dict]:
    # CTE + LAG (month-over-month change) + LEAD + running total with SUM() OVER.
    return fetch_all(db, f"""
        WITH monthly AS (
            SELECT to_char(date_trunc('month', o.order_date), 'YYYY-MM') AS month,
                   COUNT(DISTINCT o.order_id)       AS orders,
                   SUM(oi.quantity)                 AS units,
                   SUM(oi.quantity * oi.unit_price) AS revenue
            {f.SALES_FROM}
            GROUP BY 1
        )
        SELECT month, orders, units, revenue,
               ROUND(100.0 * (revenue - LAG(revenue) OVER w) / NULLIF(LAG(revenue) OVER w, 0), 2) AS mom_change_pct,
               LEAD(revenue) OVER w AS next_month_revenue,
               SUM(revenue) OVER w  AS cumulative_revenue
        FROM monthly
        WINDOW w AS (ORDER BY month)
        ORDER BY month
    """, flt.params())


def sales_by_category(db: Session, flt: f.Filters) -> list[dict]:
    return fetch_all(db, f"""
        SELECT p.category, SUM(oi.quantity) AS units, SUM(oi.quantity * oi.unit_price) AS revenue
        {f.SALES_FROM}
        GROUP BY p.category
        ORDER BY revenue DESC
    """, flt.params())


def top_products(db: Session, flt: f.Filters, limit: int = 10) -> list[dict]:
    # RANK / DENSE_RANK / ROW_NUMBER, plus an above-average-demand flag from a subquery.
    return fetch_all(db, f"""
        WITH sales AS (
            SELECT p.product_id, p.product_name, p.category,
                   SUM(oi.quantity) AS units, SUM(oi.quantity * oi.unit_price) AS revenue
            {f.SALES_FROM}
            GROUP BY p.product_id, p.product_name, p.category
        )
        SELECT sales.*,
               ROW_NUMBER() OVER (ORDER BY units DESC, product_id)          AS position,
               RANK()       OVER (ORDER BY units DESC)                      AS units_rank,
               DENSE_RANK() OVER (PARTITION BY category ORDER BY units DESC) AS category_rank,
               units > (SELECT AVG(units) FROM sales)                       AS above_average_demand
        FROM sales
        ORDER BY units DESC, product_id
        LIMIT :limit
    """, {**flt.params(), "limit": limit})


def daily_demand(db: Session, flt: f.Filters, product_id: int | None) -> list[dict]:
    """One row per calendar day (zero-filled) with a trailing 7-day average computed by a window function.

    The first filtered-in day onward is returned; days without orders count as zero demand.
    """
    return fetch_all(db, f"""
        WITH bounds AS (
            SELECT COALESCE(CAST(:start_date AS date), MIN(order_date)) AS first_day,
                   LEAST(COALESCE(CAST(:end_date AS date), app_as_of_date()), app_as_of_date()) AS last_day
            FROM orders
        ),
        days AS (
            SELECT CAST(d AS date) AS day
            FROM bounds, generate_series(first_day, last_day, INTERVAL '1 day') AS d
        ),
        sold AS (
            SELECT o.order_date AS day, SUM(oi.quantity) AS units
            {f.SALES_FROM}
              AND (CAST(:product_id AS int) IS NULL OR p.product_id = CAST(:product_id AS int))
            GROUP BY o.order_date
        )
        SELECT days.day AS date,
               COALESCE(sold.units, 0) AS units,
               CASE WHEN COUNT(*) OVER w = {WINDOW}
                    THEN ROUND(AVG(COALESCE(sold.units, 0)) OVER w, 2) END AS moving_avg
        FROM days LEFT JOIN sold ON sold.day = days.day
        WINDOW w AS (ORDER BY days.day ROWS BETWEEN {WINDOW - 1} PRECEDING AND CURRENT ROW)
        ORDER BY days.day
    """, {**flt.params(), "product_id": product_id})


def moving_average_forecast(history: list[dict], horizon: int = 14) -> dict:
    """Seven-day simple moving average forecast.

    Every future day is forecast as the mean of the last 7 actual days (a flat line: the method
    has no trend or seasonality). `mae` back-tests the same rule one day ahead over the history.
    """
    if len(history) < WINDOW:
        return {"forecast": [], "daily_forecast": None, "mae": None, "method": "7-day moving average"}
    series = pd.Series([row["units"] for row in history], dtype="float64",
                       index=pd.to_datetime([row["date"] for row in history]))
    level = float(np.mean(series.to_numpy()[-WINDOW:]))
    predicted = series.rolling(WINDOW).mean().shift(1)  # uses only days before the one predicted
    errors = (series - predicted).dropna().to_numpy()
    last = series.index[-1].date()
    return {
        "method": "7-day moving average",
        "daily_forecast": round(level, 2),
        "mae": round(float(np.mean(np.abs(errors))), 2) if errors.size else None,
        "forecast": [{"date": last + timedelta(days=i), "units": round(level, 2)} for i in range(1, horizon + 1)],
    }


def demand_growth(db: Session, flt: f.Filters) -> list[dict]:
    """Units in the latest 30 days vs the 30 days before, with current stock (CTEs + LEFT JOIN)."""
    return fetch_all(db, f"""
        WITH ref AS (
            SELECT LEAST(COALESCE(CAST(:end_date AS date), app_as_of_date()), app_as_of_date()) AS as_of
        ),
        demand AS (
            SELECT oi.product_id,
                   COALESCE(SUM(oi.quantity) FILTER (WHERE o.order_date >  ref.as_of - 30), 0) AS recent_units,
                   COALESCE(SUM(oi.quantity) FILTER (WHERE o.order_date <= ref.as_of - 30), 0) AS previous_units
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.order_id
            CROSS JOIN ref
            WHERE o.status <> 'Cancelled'
              AND o.order_date > ref.as_of - 60 AND o.order_date <= ref.as_of
              AND {f.warehouse('o.warehouse_id')}
            GROUP BY oi.product_id
        ),
        stock AS (
            SELECT product_id, SUM(quantity) AS on_hand
            FROM inventory i
            WHERE {f.warehouse('i.warehouse_id')}
            GROUP BY product_id
        )
        SELECT p.product_id, p.product_name, p.category, d.recent_units, d.previous_units,
               COALESCE(s.on_hand, 0) AS on_hand,
               ROUND(100.0 * (d.recent_units - d.previous_units) / NULLIF(d.previous_units, 0), 1) AS growth_pct,
               ROUND(COALESCE(s.on_hand, 0) / NULLIF(d.recent_units / 30.0, 0), 1) AS days_of_cover
        FROM demand d
        JOIN products p ON p.product_id = d.product_id
        LEFT JOIN stock s ON s.product_id = d.product_id
        WHERE {f.product('p')}
          AND d.previous_units >= 10          -- ignore tiny bases that produce meaningless percentages
        ORDER BY growth_pct DESC, p.product_id
    """, flt.params())


def compare_products(db: Session, flt: f.Filters, product_ids: list[int]) -> list[dict]:
    if not product_ids:
        return []
    return fetch_all(db, f"""
        SELECT to_char(date_trunc('month', o.order_date), 'YYYY-MM') AS month,
               p.product_id, p.product_name, SUM(oi.quantity) AS units
        {f.SALES_FROM}
          AND p.product_id = ANY(:product_ids)
        GROUP BY 1, p.product_id, p.product_name
        ORDER BY 1, p.product_id
    """, {**flt.params(), "product_ids": product_ids})
