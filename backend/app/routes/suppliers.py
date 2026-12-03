"""Supplier endpoints."""
from typing import Literal

from fastapi import APIRouter

from app.routes.common import Db, Flt, PageNo, PageSize, Search
from app.schemas import schemas as s
from app.services import supplier_service as service

router = APIRouter(prefix="/api/suppliers", tags=["Suppliers"])


@router.get("", response_model=s.Page[s.Supplier])
def list_suppliers(db: Db, search: Search = None, page: PageNo = 1, page_size: PageSize = 20):
    return service.list_suppliers(db, search, page, page_size)


@router.get("/performance", response_model=s.SupplierPerformance)
def performance(db: Db, flt: Flt, search: Search = None,
                sort: Literal["best", "worst", "delay", "late", "name"] = "best",
                page: PageNo = 1, page_size: PageSize = 20):
    return {"summary": service.summary(db, flt),
            "ranking": service.ranking(db, flt, 10),
            "by_location": service.by_location(db, flt),
            "table": service.performance(db, flt, search, sort, page, page_size)}
