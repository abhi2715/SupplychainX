"""Supplier performance. Only RECEIVED purchase orders count towards delivery metrics."""
from sqlalchemy.orm import Session

from app.database import fetch_all, fetch_one, fetch_page
from app.utils import filters as f

# Same definitions as the view v_supplier_performance, but honouring the global filters.
PERFORMANCE_SQL = f"""
WITH stats AS (
    SELECT s.supplier_id, s.supplier_name, s.location,
           COUNT(po.po_id)                                              AS total_orders,
           COUNT(*) FILTER (WHERE po.status = 'Received')               AS received_orders,
           COUNT(*) FILTER (WHERE po.status = 'Received'
                              AND po.received_date <= po.expected_date) AS on_time_orders,
           COUNT(*) FILTER (WHERE po.received_date > po.expected_date)  AS late_orders,
           AVG(po.received_date - po.expected_date)
               FILTER (WHERE po.received_date > po.expected_date)       AS avg_delay_when_late,
           AVG(GREATEST(po.received_date - po.expected_date, 0))
               FILTER (WHERE po.status = 'Received')                    AS avg_days_late
    FROM suppliers s
    JOIN purchase_orders po ON po.supplier_id = s.supplier_id
    WHERE {f.PO_WHERE}
    GROUP BY s.supplier_id, s.supplier_name, s.location
),
scored AS (
    SELECT supplier_id, supplier_name, location, total_orders, received_orders, on_time_orders, late_orders,
           ROUND(100.0 * on_time_orders / NULLIF(received_orders, 0), 2) AS on_time_pct,
           ROUND(avg_delay_when_late, 2) AS avg_delay_days,
           supplier_reliability_score(100.0 * on_time_orders / NULLIF(received_orders, 0), avg_days_late)
               AS reliability_score
    FROM stats
)
SELECT scored.*,
       CASE WHEN reliability_score IS NULL THEN NULL
            ELSE RANK() OVER (ORDER BY reliability_score DESC NULLS LAST) END AS reliability_rank,
       CASE WHEN reliability_score IS NULL THEN 'No data'
            WHEN reliability_score >= 85 THEN 'Excellent'
            WHEN reliability_score >= 70 THEN 'Good'
            WHEN reliability_score >= 50 THEN 'Watch'
            ELSE 'Poor' END AS rating,
       -- subquery: is this supplier below the average reliability of all suppliers in view?
       reliability_score < (SELECT AVG(reliability_score) FROM scored) AS below_average,
       late_orders >= 3 AS repeated_late
FROM scored
"""

SORTS = {
    "best": "reliability_score DESC NULLS LAST, supplier_id",
    "worst": "reliability_score ASC NULLS LAST, supplier_id",
    "delay": "avg_delay_days DESC NULLS LAST, supplier_id",
    "late": "late_orders DESC, supplier_id",
    "name": "supplier_name",
}


def summary(db: Session, flt: f.Filters) -> dict:
    result = fetch_one(db, f"""
        SELECT COUNT(po.po_id)                                  AS total_purchase_orders,
               COUNT(*) FILTER (WHERE po.status = 'Received')   AS received_orders,
               COUNT(*) FILTER (WHERE po.status = 'Pending')    AS pending_orders,
               COUNT(DISTINCT po.supplier_id) FILTER (WHERE po.status <> 'Cancelled') AS active_suppliers,
               ROUND(100.0 * COUNT(*) FILTER (WHERE po.status = 'Received' AND po.received_date <= po.expected_date)
                     / NULLIF(COUNT(*) FILTER (WHERE po.status = 'Received'), 0), 2) AS on_time_pct,
               ROUND(AVG(po.received_date - po.expected_date)
                     FILTER (WHERE po.received_date > po.expected_date), 2)          AS avg_delay_days
        FROM purchase_orders po
        WHERE {f.PO_WHERE}
    """, flt.params())
    result["total_suppliers"] = fetch_one(db, "SELECT COUNT(*) AS n FROM suppliers")["n"]
    return result


def performance(db: Session, flt: f.Filters, search: str | None, sort: str, page: int, page_size: int) -> dict:
    # Rank is computed before the search filter so a searched supplier keeps its true rank.
    sql = f"""SELECT * FROM ({PERFORMANCE_SQL}) r
              WHERE (CAST(:search AS text) IS NULL OR r.supplier_name ILIKE '%' || CAST(:search AS text) || '%')"""
    return fetch_page(db, sql, {**flt.params(), "search": search or None}, SORTS[sort], page, page_size)


def ranking(db: Session, flt: f.Filters, limit: int, order: str = "best") -> list[dict]:
    return fetch_all(db, f"SELECT * FROM ({PERFORMANCE_SQL}) r WHERE reliability_score IS NOT NULL "
                         f"ORDER BY {SORTS[order]} LIMIT :limit", {**flt.params(), "limit": limit})


def by_location(db: Session, flt: f.Filters) -> list[dict]:
    return fetch_all(db, f"""
        SELECT s.location,
               COUNT(DISTINCT s.supplier_id) AS suppliers,
               COUNT(po.po_id)               AS purchase_orders,
               ROUND(100.0 * COUNT(*) FILTER (WHERE po.status = 'Received' AND po.received_date <= po.expected_date)
                     / NULLIF(COUNT(*) FILTER (WHERE po.status = 'Received'), 0), 2) AS on_time_pct,
               ROUND(AVG(po.received_date - po.expected_date)
                     FILTER (WHERE po.received_date > po.expected_date), 2) AS avg_delay_days
        FROM suppliers s
        JOIN purchase_orders po ON po.supplier_id = s.supplier_id
        WHERE {f.PO_WHERE}
        GROUP BY s.location
        HAVING COUNT(*) FILTER (WHERE po.status = 'Received') > 0
        ORDER BY on_time_pct DESC
    """, flt.params())


def list_suppliers(db: Session, search: str | None, page: int, page_size: int) -> dict:
    sql = """
        SELECT s.supplier_id, s.supplier_name, s.location, s.contact_email,
               COUNT(sp.supplier_product_id) AS products_supplied,
               ROUND(AVG(sp.lead_time_days), 1) AS avg_lead_time_days
        FROM suppliers s
        LEFT JOIN supplier_products sp ON sp.supplier_id = s.supplier_id
        WHERE (CAST(:search AS text) IS NULL OR s.supplier_name ILIKE '%' || CAST(:search AS text) || '%')
        GROUP BY s.supplier_id
    """
    return fetch_page(db, sql, {"search": search or None}, "supplier_name", page, page_size)
