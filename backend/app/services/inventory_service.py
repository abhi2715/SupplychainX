"""Inventory intelligence: stock levels, valuation, risk classes and stock updates."""
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database import fetch_all, fetch_one, fetch_page
from app.models import Inventory
from app.utils import filters as f
from app.utils.config import get_settings

# Stock is a current snapshot, so the date range is intentionally not applied.
WHERE = f"{f.warehouse('v.warehouse_id')} AND {f.product('v')}"

SORTS = {
    "risk": "stock_ratio ASC, inventory_id",
    "quantity": "quantity DESC, inventory_id",
    "value": "stock_value DESC, inventory_id",
    "product": "product_name, warehouse_name",
}


def classify_stock(quantity: int, reorder_level: int) -> str:
    """Python mirror of the SQL function stock_risk_level (tests assert they agree)."""
    if quantity <= reorder_level:
        return "HIGH"
    if quantity <= reorder_level * 1.5:
        return "MEDIUM"
    return "LOW"


def summary(db: Session, flt: f.Filters) -> dict:
    return fetch_one(db, f"""
        SELECT COALESCE(SUM(quantity), 0)                       AS total_quantity,
               COALESCE(SUM(stock_value), 0)                    AS total_value,
               COUNT(*)                                         AS stock_records,
               COUNT(*) FILTER (WHERE risk_level = 'HIGH')      AS high_risk,
               COUNT(*) FILTER (WHERE risk_level = 'MEDIUM')    AS medium_risk,
               COUNT(*) FILTER (WHERE risk_level = 'LOW')       AS low_risk,
               COUNT(*) FILTER (WHERE quantity > reorder_level * :multiplier) AS overstocked,
               COUNT(DISTINCT product_id) FILTER (WHERE risk_level = 'HIGH')  AS low_stock_products
        FROM v_inventory_overview v
        WHERE {WHERE}
    """, {**flt.params(), "multiplier": get_settings().overstock_multiplier})


def by_warehouse(db: Session, flt: f.Filters) -> list[dict]:
    # Subquery: flag warehouses whose stock value exceeds the average warehouse value.
    return fetch_all(db, f"""
        WITH per_wh AS (
            SELECT warehouse_id, warehouse_name,
                   SUM(quantity) AS quantity, SUM(stock_value) AS stock_value,
                   COUNT(*) FILTER (WHERE risk_level = 'HIGH') AS high_risk_items
            FROM v_inventory_overview v
            WHERE {WHERE}
            GROUP BY warehouse_id, warehouse_name
        )
        SELECT pw.*, w.capacity,
               ROUND(100.0 * t.units / w.capacity, 1) AS utilisation_pct,
               pw.stock_value > (SELECT AVG(stock_value) FROM per_wh) AS above_average_value
        FROM per_wh pw
        JOIN warehouses w ON w.warehouse_id = pw.warehouse_id
        JOIN (SELECT warehouse_id, SUM(quantity) AS units FROM inventory GROUP BY warehouse_id) t
          ON t.warehouse_id = pw.warehouse_id
        ORDER BY pw.stock_value DESC
    """, flt.params())


def by_category(db: Session, flt: f.Filters) -> list[dict]:
    return fetch_all(db, f"""
        SELECT category, SUM(quantity) AS quantity, SUM(stock_value) AS stock_value,
               ROUND(100.0 * SUM(stock_value) / NULLIF(SUM(SUM(stock_value)) OVER (), 0), 1) AS value_share_pct
        FROM v_inventory_overview v
        WHERE {WHERE}
        GROUP BY category
        ORDER BY stock_value DESC
    """, flt.params())


def risk_distribution(db: Session, flt: f.Filters) -> list[dict]:
    return fetch_all(db, f"""
        SELECT risk_level, COUNT(*) AS items, SUM(stock_value) AS stock_value
        FROM v_inventory_overview v
        WHERE {WHERE}
        GROUP BY risk_level
        ORDER BY CASE risk_level WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END
    """, flt.params())


def list_inventory(db: Session, flt: f.Filters, search: str | None, risk_level: str | None,
                   overstock_only: bool, sort: str, page: int, page_size: int) -> dict:
    sql = f"""
        SELECT inventory_id, product_id, product_name, category, warehouse_id, warehouse_name,
               quantity, reorder_level, stock_value, risk_level, stock_ratio,
               quantity > reorder_level * :multiplier AS is_overstock, last_updated
        FROM v_inventory_overview v
        WHERE {WHERE}
          AND (CAST(:search AS text) IS NULL OR v.product_name ILIKE '%' || CAST(:search AS text) || '%')
          AND (CAST(:risk_level AS text) IS NULL OR v.risk_level = CAST(:risk_level AS text))
          AND (NOT :overstock_only OR v.quantity > v.reorder_level * :multiplier)
    """
    params = {**flt.params(), "search": search or None, "risk_level": risk_level,
              "overstock_only": overstock_only, "multiplier": get_settings().overstock_multiplier}
    return fetch_page(db, sql, params, SORTS[sort], page, page_size)


def movements(db: Session, limit: int) -> list[dict]:
    return fetch_all(db, """
        SELECT m.movement_id, v.product_name, v.warehouse_name, m.old_quantity, m.new_quantity,
               m.new_quantity - m.old_quantity AS change, m.reason, m.changed_at
        FROM inventory_movements m
        JOIN v_inventory_overview v ON v.inventory_id = m.inventory_id
        ORDER BY m.movement_id DESC
        LIMIT :limit
    """, {"limit": limit})


class StockError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def apply_stock_changes(db: Session, changes: list[tuple[int, int, int]], reason: str | None) -> list[dict]:
    """Apply (product_id, warehouse_id, delta) changes atomically.

    Rows are locked with SELECT ... FOR UPDATE in a stable order (avoids deadlocks). If any change
    would drive stock negative, or targets a missing row, the WHOLE batch is rolled back.
    The CHECK (quantity >= 0) constraint is the database-level backstop.
    """
    results = []
    try:
        db.execute(text("SELECT set_config('supplychainx.reason', :reason, true)"), {"reason": reason or ""})
        for product_id, warehouse_id, delta in sorted(changes):
            row = db.execute(
                select(Inventory)
                .where(Inventory.product_id == product_id, Inventory.warehouse_id == warehouse_id)
                .with_for_update()
            ).scalar_one_or_none()
            if row is None:
                raise StockError(404, f"No inventory record for product {product_id} in warehouse {warehouse_id}")
            previous = row.quantity
            if previous + delta < 0:
                raise StockError(409, f"Insufficient stock for product {product_id} in warehouse "
                                      f"{warehouse_id}: {previous} available, change {delta}")
            if previous + delta > 1_000_000_000:
                raise StockError(422, "Resulting quantity is too large")
            row.quantity = previous + delta
            db.flush()  # fires the movement-history trigger inside this transaction
            results.append({"product_id": product_id, "warehouse_id": warehouse_id,
                            "previous_quantity": previous, "new_quantity": row.quantity,
                            "risk_level": classify_stock(row.quantity, row.reorder_level)})
        db.commit()
    except Exception:
        db.rollback()
        raise
    return results
