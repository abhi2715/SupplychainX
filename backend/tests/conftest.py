"""Tests run against a real, disposable PostgreSQL database given by TEST_DATABASE_URL.

The database is wiped and reloaded, so its name must contain "test".
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
url = os.environ.get("TEST_DATABASE_URL")
if not url or "test" not in url.rsplit("/", 1)[-1]:
    raise pytest.UsageError("Set TEST_DATABASE_URL to a disposable database whose name contains 'test'")

# Must happen before the application is imported.
os.environ.update(DATABASE_URL=url, WRITE_API_KEY="", OVERSTOCK_MULTIPLIER="4",
                  SUPPLIER_OTD_THRESHOLD="75", DEMAND_GROWTH_THRESHOLD="25")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP SCHEMA public CASCADE")
        conn.exec_driver_sql("CREATE SCHEMA public")
    for command in (["-m", "alembic", "upgrade", "head"], [str(ROOT / "data" / "load_data.py")]):
        subprocess.run([sys.executable, *command], cwd=ROOT / "backend", check=True, capture_output=True)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture(scope="session")
def client():
    return TestClient(app)
