"""Executive dashboard endpoints."""
from fastapi import APIRouter, Query

from app.database import fetch_all, fetch_one
from app.routes.common import Db, Flt
from app.schemas import schemas as s
from app.services import analytics_service, inventory_service, shipment_service, supplier_service
from app.utils import filters as f
from app.utils.config import get_settings

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/filters", response_model=s.FilterOptions)
def filter_options(db: Db):
    dates = fetch_one(db, "SELECT MIN(order_date) AS min_date, MAX(order_date) AS max_date FROM orders")
    return {
        "warehouses": fetch_all(db, "SELECT warehouse_id AS id, warehouse_name AS name FROM warehouses ORDER BY 2"),
        "suppliers": fetch_all(db, "SELECT supplier_id AS id, supplier_name AS name FROM suppliers ORDER BY 2"),
        "categories": [r["category"] for r in
                       fetch_all(db, "SELECT DISTINCT category FROM products ORDER BY category")],
        **dates,
        "writes_require_key": bool(get_settings().write_api_key),
    }


@router.get("/summary", response_model=s.DashboardSummary)
def summary(db: Db, flt: Flt):
    inventory = inventory_service.summary(db, flt)
    sales = analytics_service.sales_summary(db, flt)
    suppliers = supplier_service.summary(db, flt)
    shipments = shipment_service.summary(db, flt)
    products = fetch_one(db, f"""
        SELECT COUNT(*) AS n FROM products p
        WHERE {f.product('p')}
          AND (CAST(:warehouse_id AS int) IS NULL OR EXISTS (
               SELECT 1 FROM inventory i WHERE i.product_id = p.product_id
                 AND i.warehouse_id = CAST(:warehouse_id AS int)))
    """, flt.params())
    return {
        "as_of_date": fetch_one(db, "SELECT app_as_of_date() AS d")["d"],
        "total_products": products["n"],
        "total_inventory_value": inventory["total_value"],
        "total_orders": sales["total_orders"],
        "total_revenue": sales["revenue"],
        "active_suppliers": suppliers["active_suppliers"],
        "delayed_shipments": shipments["delayed"],
        "delivered_late": shipments["delivered_late"],
        "overdue_open": shipments["overdue_open"],
        "low_stock_products": inventory["low_stock_products"],
        "on_time_delivery_pct": suppliers["on_time_pct"],
    }


@router.get("/revenue-trend", response_model=list[s.MonthlySales])
def revenue_trend(db: Db, flt: Flt):
    return analytics_service.monthly_sales(db, flt)


@router.get("/inventory-distribution", response_model=s.InventoryDistribution)
def inventory_distribution(db: Db, flt: Flt):
    return {"by_warehouse": inventory_service.by_warehouse(db, flt),
            "by_category": inventory_service.by_category(db, flt),
            "by_risk": inventory_service.risk_distribution(db, flt)}


@router.get("/top-products", response_model=list[s.TopProduct])
def top_products(db: Db, flt: Flt, limit: int = Query(10, ge=1, le=50)):
    return analytics_service.top_products(db, flt, limit)


@router.get("/supplier-performance", response_model=list[s.SupplierScore])
def supplier_performance(db: Db, flt: Flt, limit: int = Query(10, ge=1, le=50)):
    return supplier_service.ranking(db, flt, limit)


@router.get("/shipment-analytics", response_model=s.ShipmentAnalytics)
def shipment_analytics(db: Db, flt: Flt):
    return {"summary": shipment_service.summary(db, flt),
            "status_distribution": shipment_service.status_distribution(db, flt),
            "monthly_delays": shipment_service.monthly_delay_trend(db, flt),
            "by_warehouse": shipment_service.delayed_by_warehouse(db, flt),
            "by_date": shipment_service.delayed_by_date(db, flt)}
