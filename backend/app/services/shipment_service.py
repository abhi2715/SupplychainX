"""Shipment analytics.

delay_days = actual_delivery - expected_delivery, only for delivered shipments.
"Delivered late" (completed) and "overdue" (still open past its expected date) are kept apart.
"""
from sqlalchemy.orm import Session

from app.database import fetch_all, fetch_one, fetch_page
from app.utils import filters as f

WHERE = f.SHIPMENT_WHERE


def summary(db: Session, flt: f.Filters) -> dict:
    return fetch_one(db, f"""
        SELECT COUNT(*)                                            AS total_shipments,
               COUNT(*) FILTER (WHERE status = 'Delivered')        AS delivered,
               COUNT(*) FILTER (WHERE status = 'In Transit')       AS in_transit,
               COUNT(*) FILTER (WHERE status = 'Pending')          AS pending,
               COUNT(*) FILTER (WHERE is_late)                     AS delivered_late,
               COUNT(*) FILTER (WHERE is_overdue)                  AS overdue_open,
               COUNT(*) FILTER (WHERE is_late OR is_overdue)       AS delayed,
               ROUND(AVG(delivery_days), 2)                        AS avg_delivery_days,
               ROUND(AVG(delay_days) FILTER (WHERE is_late), 2)    AS avg_delay_days,
               ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'Delivered' AND NOT is_late)
                     / NULLIF(COUNT(*) FILTER (WHERE status = 'Delivered'), 0), 2) AS on_time_pct
        FROM v_shipment_performance v
        WHERE {WHERE}
    """, flt.params())


def status_distribution(db: Session, flt: f.Filters) -> list[dict]:
    """Mutually exclusive outcome buckets, so the bars add up to the shipment total."""
    return fetch_all(db, f"""
        WITH labelled AS (
            SELECT CASE WHEN status = 'Delivered' AND is_late THEN 'Delivered late'
                        WHEN status = 'Delivered'             THEN 'Delivered on time'
                        WHEN is_overdue                       THEN 'Overdue'
                        ELSE status END AS bucket
            FROM v_shipment_performance v
            WHERE {WHERE}
        )
        SELECT bucket AS status, COUNT(*) AS shipments FROM labelled GROUP BY bucket ORDER BY shipments DESC
    """, flt.params())


def monthly_delay_trend(db: Session, flt: f.Filters) -> list[dict]:
    """Grouped by expected delivery month; LAG gives the month-over-month movement."""
    return fetch_all(db, f"""
        WITH monthly AS (
            SELECT to_char(date_trunc('month', expected_delivery), 'YYYY-MM') AS month,
                   COUNT(*) AS delivered,
                   COUNT(*) FILTER (WHERE is_late) AS late,
                   ROUND(100.0 * COUNT(*) FILTER (WHERE is_late) / COUNT(*), 2) AS late_pct,
                   ROUND(AVG(delay_days) FILTER (WHERE is_late), 2) AS avg_delay_days
            FROM v_shipment_performance v
            -- months after the as-of date would contain only early arrivals, so they are excluded
            WHERE status = 'Delivered' AND expected_delivery <= app_as_of_date() AND {WHERE}
            GROUP BY 1
        )
        SELECT monthly.*, ROUND(late_pct - LAG(late_pct) OVER (ORDER BY month), 2) AS late_pct_change
        FROM monthly ORDER BY month
    """, flt.params())


def delayed_by_warehouse(db: Session, flt: f.Filters) -> list[dict]:
    return fetch_all(db, f"""
        SELECT warehouse_name,
               COUNT(*) FILTER (WHERE is_late)    AS delivered_late,
               COUNT(*) FILTER (WHERE is_overdue) AS overdue_open,
               ROUND(100.0 * COUNT(*) FILTER (WHERE is_late OR is_overdue) / COUNT(*), 2) AS delayed_pct
        FROM v_shipment_performance v
        WHERE {WHERE}
        GROUP BY warehouse_name
        HAVING COUNT(*) FILTER (WHERE is_late OR is_overdue) > 0
        ORDER BY COUNT(*) FILTER (WHERE is_late OR is_overdue) DESC
    """, flt.params())


def delayed_by_date(db: Session, flt: f.Filters) -> list[dict]:
    return fetch_all(db, f"""
        SELECT expected_delivery AS date,
               COUNT(*) FILTER (WHERE is_late)    AS delivered_late,
               COUNT(*) FILTER (WHERE is_overdue) AS overdue_open
        FROM v_shipment_performance v
        WHERE (is_late OR is_overdue) AND {WHERE}
        GROUP BY expected_delivery
        ORDER BY expected_delivery
    """, flt.params())


def list_shipments(db: Session, flt: f.Filters, status: str | None, delayed_only: bool,
                   search: str | None, page: int, page_size: int) -> dict:
    sql = f"""
        SELECT shipment_id, order_id, warehouse_name, customer_name, region, shipped_date,
               expected_delivery, actual_delivery, status, delay_days, days_overdue, is_late, is_overdue
        FROM v_shipment_performance v
        WHERE {WHERE}
          AND (CAST(:status AS text) IS NULL OR v.status = CAST(:status AS text))
          AND (NOT :delayed_only OR v.is_late OR v.is_overdue)
          AND (CAST(:search AS text) IS NULL
               OR v.customer_name ILIKE '%' || CAST(:search AS text) || '%'
               OR CAST(v.shipment_id AS text) = CAST(:search AS text)
               OR CAST(v.order_id AS text) = CAST(:search AS text))
    """
    params = {**flt.params(), "status": status, "delayed_only": delayed_only, "search": search or None}
    order = ("is_overdue DESC, days_overdue DESC NULLS LAST, delay_days DESC NULLS LAST, shipment_id DESC"
             if delayed_only else "expected_delivery DESC, shipment_id DESC")
    return fetch_page(db, sql, params, order, page, page_size)
