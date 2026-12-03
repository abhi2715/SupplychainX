"""Alembic environment: reads DATABASE_URL through the application settings."""
import sys
from pathlib import Path

from alembic import context

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import engine  # noqa: E402

with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
