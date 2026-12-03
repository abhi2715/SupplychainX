"""Shipment endpoints."""
from typing import Literal

from fastapi import APIRouter

from app.routes.common import Db, Flt, PageNo, PageSize, Search
from app.schemas import schemas as s
from app.services import shipment_service as service

router = APIRouter(prefix="/api/shipments", tags=["Shipments"])
Status = Literal["Pending", "In Transit", "Delivered"]


@router.get("", response_model=s.Page[s.Shipment])
def list_shipments(db: Db, flt: Flt, status: Status | None = None, search: Search = None,
                   page: PageNo = 1, page_size: PageSize = 20):
    return service.list_shipments(db, flt, status, False, search, page, page_size)


@router.get("/delayed", response_model=s.Page[s.Shipment])
def delayed(db: Db, flt: Flt, status: Status | None = None, search: Search = None,
            page: PageNo = 1, page_size: PageSize = 20):
    """Delivered late OR still open past the expected date."""
    return service.list_shipments(db, flt, status, True, search, page, page_size)
