"""Validate, clean and load the CSV dataset into PostgreSQL with Pandas + SQLAlchemy.

    python data/load_data.py              # load into empty tables
    python data/load_data.py --reset      # truncate everything first
    python data/load_data.py --if-empty   # do nothing if data already exists (used at deploy time)

The whole load runs in ONE transaction: any failure leaves the database unchanged.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import engine  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent / "sample_data"

# Load order respects foreign keys.
TABLES: dict[str, dict] = {
    "suppliers": {"key": "supplier_id"},
    "warehouses": {"key": "warehouse_id", "positive": ["capacity"]},
    "products": {"key": "product_id", "positive": ["unit_price"]},
    "customers": {"key": "customer_id"},
    "supplier_products": {"key": "supplier_product_id", "positive": ["unit_cost", "lead_time_days"],
                          "fks": {"supplier_id": "suppliers", "product_id": "products"},
                          "unique": ["supplier_id", "product_id"]},
    "inventory": {"key": "inventory_id", "positive": ["reorder_level"], "non_negative": ["quantity"],
                  "fks": {"product_id": "products", "warehouse_id": "warehouses"},
                  "unique": ["product_id", "warehouse_id"]},
    "purchase_orders": {"key": "po_id", "fks": {"supplier_id": "suppliers"},
                        "dates": ["order_date", "expected_date", "received_date"], "nullable": ["received_date"]},
    "purchase_order_items": {"key": "po_item_id", "positive": ["quantity", "unit_cost"],
                             "fks": {"po_id": "purchase_orders", "product_id": "products"}},
    "orders": {"key": "order_id", "fks": {"customer_id": "customers", "warehouse_id": "warehouses"},
               "dates": ["order_date"]},
    "order_items": {"key": "order_item_id", "positive": ["quantity", "unit_price"],
                    "fks": {"order_id": "orders", "product_id": "products"}},
    "shipments": {"key": "shipment_id", "fks": {"order_id": "orders"},
                  "dates": ["shipped_date", "expected_delivery", "actual_delivery"],
                  "nullable": ["shipped_date", "actual_delivery"]},
}


class ValidationError(Exception):
    pass


def clean(name: str, frame: pd.DataFrame, loaded: dict[str, set]) -> pd.DataFrame:
    """Trim text, drop exact duplicates, parse dates and enforce the business rules."""
    rules = TABLES[name]
    frame = frame.drop_duplicates().copy()
    for column in frame.columns:
        if pd.api.types.is_string_dtype(frame[column]):
            frame[column] = frame[column].str.strip()
    for column in rules.get("dates", []):
        parsed = pd.to_datetime(frame[column], format="%Y-%m-%d", errors="coerce")
        if (parsed.isna() & frame[column].notna()).any():
            raise ValidationError(f"{name}.{column}: unparseable date")
        frame[column] = parsed.dt.date.astype(object).where(parsed.notna(), None)

    for column in ("created_at", "last_updated"):
        if column in frame.columns:
            frame[column] = pd.to_datetime(frame[column], utc=True)

    required = [c for c in frame.columns if c not in rules.get("nullable", [])]
    if frame[required].isna().any().any():
        raise ValidationError(f"{name}: missing values in required columns")
    if frame[rules["key"]].duplicated().any():
        raise ValidationError(f"{name}: duplicate primary key")
    if "unique" in rules and frame.duplicated(rules["unique"]).any():
        raise ValidationError(f"{name}: duplicate {rules['unique']}")
    for column in rules.get("positive", []):
        if (frame[column] <= 0).any():
            raise ValidationError(f"{name}.{column}: must be positive")
    for column in rules.get("non_negative", []):
        if (frame[column] < 0).any():
            raise ValidationError(f"{name}.{column}: must not be negative")
    for column, parent in rules.get("fks", {}).items():
        orphans = ~frame[column].isin(loaded[parent])
        if orphans.any():
            raise ValidationError(f"{name}.{column}: {orphans.sum()} rows reference a missing {parent} row")
    return frame


def load(data_dir: Path = DATA_DIR, reset: bool = False, if_empty: bool = False) -> None:
    loaded: dict[str, set] = {}
    frames: dict[str, pd.DataFrame] = {}
    for name, rules in TABLES.items():
        frames[name] = clean(name, pd.read_csv(data_dir / f"{name}.csv"), loaded)
        loaded[name] = set(frames[name][rules["key"]])

    with engine.begin() as conn:
        # Serialise concurrent deploys so two instances never load at once.
        conn.execute(text("SELECT pg_advisory_xact_lock(724001)"))
        if if_empty and conn.execute(text("SELECT EXISTS (SELECT 1 FROM suppliers)")).scalar():
            print("Data already present; skipping load.")
            return
        if reset:
            conn.execute(text(f"TRUNCATE {', '.join([*TABLES, 'inventory_movements'])} RESTART IDENTITY CASCADE"))
        for name, frame in frames.items():
            # 1000 rows x <=7 columns stays well under PostgreSQL's 65535 bound-parameter limit.
            frame.to_sql(name, conn, if_exists="append", index=False, method="multi", chunksize=1000)
            print(f"loaded {name:22s} {len(frame):>7,d} rows")
        conn.connection.cursor().execute((ROOT / "database" / "seed.sql").read_text())
    print("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--reset", action="store_true")
    group.add_argument("--if-empty", action="store_true")
    args = parser.parse_args()
    load(args.data_dir, args.reset, args.if_empty)
