"""Global dashboard filters and the matching SQL predicates.

Each predicate is a constant string; user values are only ever passed as bound parameters.
A NULL parameter switches that filter off.
"""
from dataclasses import asdict, dataclass
from datetime import date

from fastapi import HTTPException, Query


@dataclass(frozen=True)
class Filters:
    start_date: date | None = None
    end_date: date | None = None
    warehouse_id: int | None = None
    category: str | None = None
    supplier_id: int | None = None

    def params(self) -> dict:
        return asdict(self)


def get_filters(
    start_date: date | None = None,
    end_date: date | None = None,
    warehouse_id: int | None = Query(None, ge=1),
    category: str | None = Query(None, max_length=60),
    supplier_id: int | None = Query(None, ge=1),
) -> Filters:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must be on or before end_date")
    return Filters(start_date, end_date, warehouse_id, category or None, supplier_id)


def date_range(column: str) -> str:
    return (f"(CAST(:start_date AS date) IS NULL OR {column} >= CAST(:start_date AS date)) "
            f"AND (CAST(:end_date AS date) IS NULL OR {column} <= CAST(:end_date AS date))")


def warehouse(column: str) -> str:
    return f"(CAST(:warehouse_id AS int) IS NULL OR {column} = CAST(:warehouse_id AS int))"


def product(alias: str = "p") -> str:
    """Category and supplier filters for any row that exposes product_id and category."""
    return (f"(CAST(:category AS text) IS NULL OR {alias}.category = CAST(:category AS text)) "
            f"AND (CAST(:supplier_id AS int) IS NULL OR EXISTS (SELECT 1 FROM supplier_products sx "
            f"WHERE sx.product_id = {alias}.product_id AND sx.supplier_id = CAST(:supplier_id AS int)))")


# Sold lines (requires aliases: o = orders, oi = order_items, p = products)
SALES_FROM = f"""
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p     ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
  AND {date_range('o.order_date')}
  AND {warehouse('o.warehouse_id')}
  AND {product('p')}
"""

# Shipments (alias v = v_shipment_performance). Date range applies to expected_delivery.
SHIPMENT_WHERE = f"""
{date_range('v.expected_delivery')}
AND {warehouse('v.warehouse_id')}
AND ((CAST(:category AS text) IS NULL AND CAST(:supplier_id AS int) IS NULL)
     OR EXISTS (SELECT 1 FROM order_items oi JOIN products p ON p.product_id = oi.product_id
                WHERE oi.order_id = v.order_id AND {product('p')}))
"""

# Purchase orders (alias po). Purchase orders carry no warehouse, so that filter cannot apply.
PO_WHERE = f"""
{date_range('po.order_date')}
AND (CAST(:supplier_id AS int) IS NULL OR po.supplier_id = CAST(:supplier_id AS int))
AND (CAST(:category AS text) IS NULL OR EXISTS (
     SELECT 1 FROM purchase_order_items pi JOIN products p ON p.product_id = pi.product_id
     WHERE pi.po_id = po.po_id AND p.category = CAST(:category AS text)))
"""
