"""Database connectivity, schema fidelity, data integrity and the SQL scripts."""
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.database import engine, fetch_all, fetch_one
from app.models import Base

ROOT = Path(__file__).resolve().parents[2]


def test_connectivity(db):
    assert fetch_one(db, "SELECT 1 AS ok")["ok"] == 1


def test_models_match_schema():
    inspector = inspect(engine)
    for table in Base.metadata.sorted_tables:
        actual = {c["name"]: c["nullable"] for c in inspector.get_columns(table.name)}
        assert actual == {c.name: c.nullable for c in table.columns}, table.name
    assert len(Base.metadata.tables) == 12  # 11 business tables + movement history


def test_dataset_size(db):
    expected = {"suppliers": 100, "warehouses": 20, "products": 500, "customers": 1000,
                "purchase_orders": 5000, "orders": 10000, "shipments": 15000}
    for table, count in expected.items():
        assert fetch_one(db, f"SELECT COUNT(*) AS n FROM {table}")["n"] == count


def test_every_foreign_key_resolves(db):
    for table in Base.metadata.sorted_tables:
        for fk in table.foreign_keys:
            orphans = fetch_one(db, f"""
                SELECT COUNT(*) AS n FROM {table.name} c
                LEFT JOIN {fk.column.table.name} p ON p.{fk.column.name} = c.{fk.parent.name}
                WHERE p.{fk.column.name} IS NULL""")["n"]
            assert orphans == 0, f"{table.name}.{fk.parent.name}"


def test_no_duplicate_or_negative_inventory(db):
    assert fetch_all(db, "SELECT 1 FROM inventory GROUP BY product_id, warehouse_id HAVING COUNT(*) > 1") == []
    assert fetch_one(db, "SELECT COUNT(*) AS n FROM inventory WHERE quantity < 0")["n"] == 0


@pytest.mark.parametrize("statement", [
    "UPDATE inventory SET quantity = -1 WHERE inventory_id = 1",
    "INSERT INTO inventory (product_id, warehouse_id, quantity, reorder_level) "
    "SELECT product_id, warehouse_id, 1, 1 FROM inventory WHERE inventory_id = 1",
    "UPDATE products SET unit_price = 0 WHERE product_id = 1",
])
def test_constraints_reject_bad_data(db, statement):
    from sqlalchemy import text
    with pytest.raises(IntegrityError):
        db.execute(text(statement))
    db.rollback()


def test_business_consistency(db):
    # order items carry the product's price, PO items the supplier's agreed cost
    assert fetch_one(db, """SELECT COUNT(*) AS n FROM order_items oi JOIN products p USING (product_id)
                            WHERE oi.unit_price <> p.unit_price""")["n"] == 0
    assert fetch_one(db, """
        SELECT COUNT(*) AS n FROM purchase_order_items i
        JOIN purchase_orders po USING (po_id)
        LEFT JOIN supplier_products sp ON sp.supplier_id = po.supplier_id AND sp.product_id = i.product_id
        WHERE sp.supplier_id IS NULL OR sp.unit_cost <> i.unit_cost""")["n"] == 0
    assert fetch_one(db, """SELECT COUNT(*) AS n FROM shipments s JOIN orders o USING (order_id)
                            WHERE o.status = 'Cancelled' OR s.shipped_date < o.order_date""")["n"] == 0


@pytest.mark.parametrize("path", sorted((ROOT / "sql").glob("*.sql")), ids=lambda p: p.name)
def test_sql_scripts_execute(path):
    raw = engine.raw_connection()
    try:
        raw.driver_connection.autocommit = True
        with raw.cursor() as cursor:
            cursor.execute(path.read_text())
            while cursor.nextset():
                pass
    finally:
        raw.driver_connection.autocommit = False
        raw.close()


def test_generator_is_deterministic():
    import importlib.util
    spec = importlib.util.spec_from_file_location("generate_data", ROOT / "data" / "generate_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    first, second = module.generate(), module.generate()
    assert all(first[name].equals(second[name]) for name in first)
