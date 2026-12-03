"""Analytical results checked against independent computations."""
from datetime import date, timedelta

import pytest

from app.database import fetch_all, fetch_one
from app.services import analytics_service, risk_engine
from app.services.inventory_service import classify_stock


@pytest.mark.parametrize("qty,reorder,expected", [
    (0, 10, "HIGH"), (10, 10, "HIGH"), (11, 10, "MEDIUM"), (15, 10, "MEDIUM"), (16, 10, "LOW")])
def test_stock_classification_python_and_sql_agree(db, qty, reorder, expected):
    assert classify_stock(qty, reorder) == expected
    assert fetch_one(db, "SELECT stock_risk_level(:q, :r) AS level", {"q": qty, "r": reorder})["level"] == expected


def test_inventory_value(client, db):
    rows = fetch_all(db, "SELECT i.quantity, p.unit_price FROM inventory i JOIN products p USING (product_id)")
    expected = sum(r["quantity"] * r["unit_price"] for r in rows)
    assert client.get("/api/dashboard/summary").json()["total_inventory_value"] == pytest.approx(expected)


def test_revenue_matches_raw_rows(client, db):
    rows = fetch_all(db, """SELECT oi.quantity, oi.unit_price, o.order_id FROM order_items oi
                            JOIN orders o USING (order_id) WHERE o.status <> 'Cancelled'""")
    body = client.get("/api/dashboard/summary").json()
    expected = sum(r["quantity"] * r["unit_price"] for r in rows)
    assert body["total_revenue"] == pytest.approx(expected)
    assert body["total_orders"] == len({r["order_id"] for r in rows})
    monthly = client.get("/api/dashboard/revenue-trend").json()
    assert sum(m["revenue"] for m in monthly) == pytest.approx(expected)
    assert monthly[-1]["cumulative_revenue"] == pytest.approx(expected)


def test_supplier_on_time_ignores_unreceived_orders(client, db):
    received = fetch_all(db, "SELECT expected_date, received_date FROM purchase_orders WHERE status = 'Received'")
    expected = 100 * sum(r["received_date"] <= r["expected_date"] for r in received) / len(received)
    body = client.get("/api/suppliers/performance").json()
    assert body["summary"]["on_time_pct"] == pytest.approx(expected, abs=0.01)
    assert body["summary"]["received_orders"] == len(received)


def test_reliability_score_formula(client):
    for row in client.get("/api/suppliers/performance?page_size=100&sort=worst").json()["table"]["items"]:
        orders, late = row["received_orders"], row["late_orders"]
        assert row["on_time_pct"] == pytest.approx(100 * (orders - late) / orders, abs=0.01)
        avg_all = (row["avg_delay_days"] or 0) * late / orders  # early/on-time orders count as zero days
        expected = 0.7 * row["on_time_pct"] + 0.3 * max(0, 100 - 10 * avg_all)
        assert row["reliability_score"] == pytest.approx(expected, abs=0.1)


def test_view_and_filtered_query_agree(client, db):
    view = {r["supplier_id"]: r["reliability_score"]
            for r in fetch_all(db, "SELECT supplier_id, reliability_score FROM v_supplier_performance")}
    for row in client.get("/api/suppliers/performance?page_size=100").json()["table"]["items"]:
        assert row["reliability_score"] == view[row["supplier_id"]]


def test_shipment_delay(client, db):
    as_of = fetch_one(db, "SELECT app_as_of_date() AS d")["d"]
    rows = fetch_all(db, "SELECT expected_delivery, actual_delivery FROM shipments")
    late = [(r["actual_delivery"] - r["expected_delivery"]).days
            for r in rows if r["actual_delivery"] and r["actual_delivery"] > r["expected_delivery"]]
    overdue = sum(r["actual_delivery"] is None and r["expected_delivery"] < as_of for r in rows)
    summary = client.get("/api/dashboard/shipment-analytics").json()["summary"]
    assert summary["delivered_late"] == len(late)
    assert summary["overdue_open"] == overdue
    assert summary["avg_delay_days"] == pytest.approx(sum(late) / len(late), abs=0.01)


def test_pending_shipments_are_never_late(client):
    for status in ("Pending", "In Transit"):
        items = client.get(f"/api/shipments?status={status}&page_size=100").json()["items"]
        assert items and all(not i["is_late"] and i["delay_days"] is None for i in items)


def test_moving_average_forecast():
    history = [{"date": date(2026, 1, 1) + timedelta(days=i), "units": u} for i, u in enumerate(range(1, 11))]
    result = analytics_service.moving_average_forecast(history, horizon=3)
    assert result["daily_forecast"] == 7  # mean of 4..10
    assert result["mae"] == 4             # each actual is 4 above the mean of the previous 7
    assert [f["date"] for f in result["forecast"]] == [date(2026, 1, 11), date(2026, 1, 12), date(2026, 1, 13)]
    assert analytics_service.moving_average_forecast(history[:3])["forecast"] == []


def test_sql_moving_average(client):
    daily = client.get("/api/analytics/demand").json()["daily"]
    assert daily[5]["moving_avg"] is None
    assert daily[20]["moving_avg"] == pytest.approx(sum(d["units"] for d in daily[14:21]) / 7, abs=0.01)


def test_risk_scoring_rules():
    assert risk_engine.severity(70) == "HIGH"
    assert risk_engine.severity(69.9) == "MEDIUM"
    assert risk_engine.severity(44.9) == "LOW"
    assert risk_engine.stockout_score(0, 10) == 100
    assert risk_engine.stockout_score(10, 10) == 60
    assert risk_engine.overstock_score(40, 10, 4) == 30
    assert risk_engine.overstock_score(80, 10, 4) == 70
    assert risk_engine.supplier_score(0, 75) == 100
    assert risk_engine.shipment_score(1) == 50
    assert risk_engine.shipment_score(400) == 100
    assert risk_engine.demand_score(30) == 40


def test_risk_counts_match_database(client, db):
    summary = {r["risk_type"]: r["high"] + r["medium"] + r["low"]
               for r in client.get("/api/analytics/risk").json()["summary"]}
    count = lambda sql: fetch_one(db, sql)["n"]  # noqa: E731
    assert summary["Stockout"] == count("SELECT COUNT(*) AS n FROM inventory WHERE quantity <= reorder_level")
    assert summary["Overstock"] == count("SELECT COUNT(*) AS n FROM inventory WHERE quantity > reorder_level * 4")
    assert summary["Shipment"] == count("SELECT COUNT(*) AS n FROM v_shipment_performance WHERE is_overdue")
    assert summary["Supplier"] > 0 and summary["Demand"] > 0
