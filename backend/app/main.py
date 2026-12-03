"""SupplyChainX API. Also serves the compiled React app when it is present (single-service hosting)."""
import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import DataError, SQLAlchemyError

from app.database import fetch_one
from app.routes import analytics, dashboard, inventory, products, shipments, suppliers
from app.routes.common import Db
from app.utils.config import BACKEND_DIR, get_settings

log = logging.getLogger("supplychainx")

app = FastAPI(
    title="SupplyChainX API",
    description="Supply chain intelligence and inventory risk analytics. Smarter Supply Chains. Better Decisions.",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origin_list,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-API-Key"])

for module in (dashboard, inventory, suppliers, shipments, products, analytics):
    app.include_router(module.router)


@app.exception_handler(DataError)
def bad_data(_: Request, exc: DataError):
    log.warning("Rejected value: %s", exc.orig)
    return JSONResponse({"detail": "A parameter value is out of range"}, status_code=422)


@app.exception_handler(SQLAlchemyError)
def database_error(_: Request, exc: SQLAlchemyError):
    # Details go to the log only; never leak SQL or connection strings to clients.
    log.error("Database error", exc_info=exc)
    return JSONResponse({"detail": "Database unavailable or query failed"}, status_code=503)


@app.get("/api/health", tags=["Health"])
def health(db: Db):
    fetch_one(db, "SELECT 1 AS ok")
    return {"status": "ok"}


STATIC_DIR = Path(os.environ.get("STATIC_DIR", BACKEND_DIR.parent / "frontend" / "dist")).resolve()

if (STATIC_DIR / "index.html").is_file():
    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not found")
        target = (STATIC_DIR / path).resolve()
        if target.is_relative_to(STATIC_DIR) and target.is_file():
            return FileResponse(target)
        return FileResponse(STATIC_DIR / "index.html")  # client-side routes
