"""Endpoint responses, filtering, validation, pagination and inventory transactions."""
import pytest

from app.database import fetch_all, fetch_one
from app.utils.config import get_settings

ENDPOINTS = [
    "/api/health", "/api/dashboard/filters", "/api/dashboard/summary", "/api/dashboard/revenue-trend",
    "/api/dashboard/inventory-distribution", "/api/dashboard/top-products",
    "/api/dashboard/supplier-performance", "/api/dashboard/shipment-analytics", "/api/inventory",
    "/api/inventory/risks", "/api/inventory/movements", "/api/suppliers", "/api/suppliers/performance",
    "/api/shipments", "/api/shipments/delayed", "/api/products", "/api/analytics/sales",
    "/api/analytics/demand", "/api/analytics/risk",
]
ALL_FILTERS = {"start_date": "2026-06-01", "end_date": "2026-09-30", "warehouse_id": 3,
               "category": "Tools", "supplier_id": 5}


@pytest.mark.parametrize("path", ENDPOINTS)
@pytest.mark.parametrize("params", [{}, ALL_FILTERS, {"category": "Does not exist"}], ids=["none", "all", "empty"])
def test_endpoints_respond(client, path, params):
    assert client.get(path, params=params).status_code == 200


def test_date_filter(client, db):
    params = {"start_date": "2026-03-01", "end_date": "2026-03-31"}
    expected = fetch_one(db, """SELECT COUNT(*) AS n FROM orders WHERE status <> 'Cancelled'
                                AND order_date BETWEEN '2026-03-01' AND '2026-03-31'""")["n"]
    assert client.get("/api/dashboard/summary", params=params).json()["total_orders"] == expected
    assert [m["month"] for m in client.get("/api/dashboard/revenue-trend", params=params).json()] == ["2026-03"]
    items = client.get("/api/shipments", params={**params, "page_size": 100}).json()["items"]
    assert all(params["start_date"] <= i["expected_delivery"] <= params["end_date"] for i in items)


def test_warehouse_and_category_filters(client):
    items = client.get("/api/inventory", params={"warehouse_id": 2, "category": "Tools", "page_size": 100}).json()
    assert items["total"] > 0
    assert all(i["warehouse_id"] == 2 and i["category"] == "Tools" for i in items["items"])


def test_pagination(client):
    first = client.get("/api/inventory?page=1&page_size=10").json()
    second = client.get("/api/inventory?page=2&page_size=10").json()
    assert first["total"] == 4000 and len(first["items"]) == 10
    assert not {i["inventory_id"] for i in first["items"]} & {i["inventory_id"] for i in second["items"]}
    assert client.get("/api/inventory?page=99999").json()["items"] == []


def test_search_is_parameterised(client):
    response = client.get("/api/inventory", params={"search": "'; DROP TABLE inventory; --"})
    assert response.status_code == 200 and response.json()["total"] == 0
    assert client.get("/api/inventory").json()["total"] == 4000


@pytest.mark.parametrize("url", [
    "/api/inventory?page=0", "/api/inventory?page_size=1000", "/api/inventory?risk_level=EXTREME",
    "/api/inventory?sort=password", "/api/shipments?status=Lost", "/api/dashboard/summary?start_date=yesterday",
    "/api/dashboard/summary?start_date=2026-05-01&end_date=2026-04-01",
    "/api/dashboard/summary?warehouse_id=-1", "/api/dashboard/summary?warehouse_id=99999999999",
])
def test_invalid_inputs(client, url):
    assert client.get(url).status_code == 422


def test_unknown_api_path_is_404(client):
    assert client.get("/api/nope").status_code == 404


def stock(db, inventory_id):
    db.rollback()  # fresh snapshot
    return fetch_one(db, "SELECT product_id, warehouse_id, quantity FROM inventory WHERE inventory_id = :i",
                     {"i": inventory_id})


def change(row, delta):
    return {"product_id": row["product_id"], "warehouse_id": row["warehouse_id"], "quantity_change": delta}


def test_update_and_history(client, db):
    before = stock(db, 10)
    response = client.post("/api/inventory/update", json={"changes": [change(before, 7)], "reason": "test receipt"})
    assert response.status_code == 200
    assert stock(db, 10)["quantity"] == before["quantity"] + 7
    movement = client.get("/api/inventory/movements?limit=1").json()[0]
    assert (movement["change"], movement["reason"]) == (7, "test receipt")


def test_failed_batch_rolls_back_everything(client, db):
    a, b = stock(db, 20), stock(db, 21)
    history = fetch_one(db, "SELECT COUNT(*) AS n FROM inventory_movements")["n"]
    response = client.post("/api/inventory/update",
                           json={"changes": [change(a, 5), change(b, -(b["quantity"] + 1))]})
    assert response.status_code == 409
    assert stock(db, 20)["quantity"] == a["quantity"]
    assert stock(db, 21)["quantity"] == b["quantity"]
    assert fetch_one(db, "SELECT COUNT(*) AS n FROM inventory_movements")["n"] == history
    assert fetch_all(db, "SELECT 1 FROM inventory WHERE quantity < 0") == []


def test_update_validation(client):
    missing = {"product_id": 999999, "warehouse_id": 1, "quantity_change": 1}
    assert client.post("/api/inventory/update", json={"changes": [missing]}).status_code == 404
    assert client.post("/api/inventory/update", json={"changes": []}).status_code == 422
    assert client.post("/api/inventory/update",
                       json={"changes": [{**missing, "quantity_change": 0}]}).status_code == 422


def test_update_requires_key_when_configured(client, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "write_api_key", "unit-test-value")
    body = {"changes": [change(stock(db, 30), 1)]}
    assert client.post("/api/inventory/update", json=body).status_code == 401
    assert client.post("/api/inventory/update", json=body, headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.post("/api/inventory/update", json=body,
                       headers={"X-API-Key": "unit-test-value"}).status_code == 200
