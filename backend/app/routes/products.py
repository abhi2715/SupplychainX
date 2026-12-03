"""Product catalogue endpoint."""
from fastapi import APIRouter

from app.database import fetch_page
from app.routes.common import Db, Flt, PageNo, PageSize, Search
from app.schemas import schemas as s
from app.utils import filters as f

router = APIRouter(prefix="/api/products", tags=["Products"])


@router.get("", response_model=s.Page[s.Product])
def list_products(db: Db, flt: Flt, search: Search = None, page: PageNo = 1, page_size: PageSize = 20):
    sql = f"""
        SELECT p.product_id, p.product_name, p.category, p.unit_price, p.units_sold, p.revenue
        FROM v_product_sales_summary p
        WHERE {f.product('p')}
          AND (CAST(:search AS text) IS NULL OR p.product_name ILIKE '%' || CAST(:search AS text) || '%')
    """
    return fetch_page(db, sql, {**flt.params(), "search": search or None}, "product_name", page, page_size)
