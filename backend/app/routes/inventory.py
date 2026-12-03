"""Inventory endpoints, including the only write operation of the API."""
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException, Query

from app.routes.common import Db, Flt, PageNo, PageSize, Search
from app.schemas import schemas as s
from app.services import inventory_service as service
from app.utils.config import get_settings

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])
RiskLevel = Literal["HIGH", "MEDIUM", "LOW"]


@router.get("", response_model=s.Page[s.InventoryItem])
def list_inventory(db: Db, flt: Flt, search: Search = None, risk_level: RiskLevel | None = None,
                   overstock_only: bool = False, sort: Literal["risk", "quantity", "value", "product"] = "risk",
                   page: PageNo = 1, page_size: PageSize = 20):
    return service.list_inventory(db, flt, search, risk_level, overstock_only, sort, page, page_size)


@router.get("/risks", response_model=s.InventoryRisks)
def inventory_risks(db: Db, flt: Flt, risk_level: RiskLevel = "HIGH", page: PageNo = 1, page_size: PageSize = 20):
    items = service.list_inventory(db, flt, None, risk_level, False, "risk", page, page_size)
    return {"summary": service.summary(db, flt), **items}


@router.get("/movements", response_model=list[s.Movement])
def movements(db: Db, limit: int = Query(20, ge=1, le=100)):
    return service.movements(db, limit)


@router.post("/update", response_model=s.StockUpdateResponse,
             responses={401: {"description": "Missing or wrong API key"},
                        404: {"description": "No such inventory record"},
                        409: {"description": "Insufficient stock; nothing was changed"}})
def update_inventory(body: s.StockUpdateRequest, db: Db,
                     x_api_key: Annotated[str | None, Header()] = None):
    required = get_settings().write_api_key
    if required and not secrets.compare_digest((x_api_key or "").encode(), required.encode()):
        raise HTTPException(401, "A valid X-API-Key header is required to modify inventory")
    try:
        updated = service.apply_stock_changes(
            db, [(c.product_id, c.warehouse_id, c.quantity_change) for c in body.changes], body.reason)
    except service.StockError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc
    return {"updated": updated}
