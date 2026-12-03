"""Initial schema, indexes, functions, views and trigger.

Revision ID: 0001
"""
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None

SQL_DIR = Path(__file__).resolve().parents[2]


def upgrade() -> None:
    # Use the raw driver cursor so '%' and ':' inside the SQL files are left untouched.
    cursor = op.get_bind().connection.cursor()
    for name in ("schema.sql", "indexes.sql", "views.sql"):
        cursor.execute((SQL_DIR / name).read_text())


def downgrade() -> None:
    op.execute("DROP SCHEMA public CASCADE")
    op.execute("CREATE SCHEMA public")
