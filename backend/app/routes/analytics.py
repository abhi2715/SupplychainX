"""Sales, demand and risk analytics endpoints."""
from typing import Literal

from fastapi import APIRouter, Query

from app.routes.common import Db, Flt, PageNo, PageSize, Search
from app.schemas import schemas as s
from app.services import analytics_service, risk_engine

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/sales", response_model=s.SalesAnalytics)
def sales(db: Db, flt: Flt):
    return {"summary": analytics_service.sales_summary(db, flt),
            "monthly": analytics_service.monthly_sales(db, flt),
            "by_category": analytics_service.sales_by_category(db, flt),
            "top_products": analytics_service.top_products(db, flt, 10)}


@router.get("/demand", response_model=s.DemandAnalytics)
def demand(db: Db, flt: Flt,
           product_id: int | None = Query(None, ge=1, le=2_147_483_647),
           compare: list[int] = Query([], max_length=3, description="Up to three product ids"),
           horizon: int = Query(14, ge=1, le=30)):
    daily = analytics_service.daily_demand(db, flt, product_id)
    return {"daily": daily,
            "forecast": analytics_service.moving_average_forecast(daily, horizon),
            "growth": analytics_service.demand_growth(db, flt)[:15],
            "comparison": analytics_service.compare_products(db, flt, compare)}


@router.get("/risk", response_model=s.RiskReport)
def risk(db: Db, flt: Flt,
         risk_type: Literal["Stockout", "Overstock", "Supplier", "Shipment", "Demand"] | None = None,
         severity: Literal["HIGH", "MEDIUM", "LOW"] | None = None,
         search: Search = None, page: PageNo = 1, page_size: PageSize = 20):
    return risk_engine.detect(db, flt, risk_type, severity, search, page, page_size)
