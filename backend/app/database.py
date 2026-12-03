"""Database engine, session management and small query helpers."""
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.utils.config import get_settings

engine = create_engine(get_settings().sqlalchemy_url, pool_pre_ping=True, pool_size=5, max_overflow=10)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed."""
    with SessionLocal() as session:
        yield session


def _plain(value: Any) -> Any:
    # NUMERIC arrives as Decimal; JSON consumers expect numbers.
    return float(value) if isinstance(value, Decimal) else value


def fetch_all(db: Session, sql: str, params: dict | None = None) -> list[dict]:
    """Run a parameterised SQL statement and return rows as dictionaries."""
    rows = db.execute(text(sql), params or {}).mappings().all()
    return [{k: _plain(v) for k, v in row.items()} for row in rows]


def fetch_one(db: Session, sql: str, params: dict | None = None) -> dict:
    rows = fetch_all(db, sql, params)
    return rows[0] if rows else {}


def fetch_page(db: Session, sql: str, params: dict, order_by: str, page: int, page_size: int) -> dict:
    """Paginate a query.

    `sql` and `order_by` must be constants written in this codebase (order_by comes from a
    whitelist); every user value travels through bound parameters.
    """
    total = fetch_one(db, f"SELECT COUNT(*) AS n FROM ({sql}) AS q", params)["n"]
    items = fetch_all(
        db,
        f"{sql} ORDER BY {order_by} LIMIT :_limit OFFSET :_offset",
        {**params, "_limit": page_size, "_offset": (page - 1) * page_size},
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}
