"""Rule-based supply chain risk detection.

SQL finds the candidates; the pure functions below score them. Every score is 0-100 and maps to a
severity with one rule:  score >= 70 HIGH,  score >= 45 MEDIUM,  otherwise LOW.

    Type      Alert when                                   Score
    Stockout  quantity <= reorder level                    60 + 40 x (1 - quantity / reorder)
    Overstock quantity > reorder x OVERSTOCK_MULTIPLIER    30 + 40 x min(1, quantity / threshold - 1)
    Supplier  on-time % < SUPPLIER_OTD_THRESHOLD           50 + 50 x (threshold - on_time) / threshold
              (needs at least 5 received purchase orders)
    Shipment  undelivered and past expected date           min(100, 45 + 5 x days overdue)
    Demand    30-day growth >= DEMAND_GROWTH_THRESHOLD     40 + 60 x (1 - days_of_cover / 30)
              and stock covers fewer than 30 days
"""
from sqlalchemy.orm import Session

from app.database import fetch_all
from app.services import analytics_service, supplier_service
from app.utils import filters as f
from app.utils.config import get_settings

RISK_TYPES = ("Stockout", "Overstock", "Supplier", "Shipment", "Demand")
COVER_TARGET_DAYS = 30


def severity(score: float) -> str:
    if score >= 70:
        return "HIGH"
    return "MEDIUM" if score >= 45 else "LOW"


def stockout_score(quantity: int, reorder: int) -> float:
    return 60 + 40 * (1 - quantity / reorder)


def overstock_score(quantity: int, reorder: int, multiplier: float) -> float:
    return 30 + 40 * min(1.0, quantity / (reorder * multiplier) - 1)


def supplier_score(on_time_pct: float, threshold: float) -> float:
    return 50 + 50 * (threshold - on_time_pct) / threshold


def shipment_score(days_overdue: int) -> float:
    return min(100, 45 + 5 * days_overdue)


def demand_score(days_of_cover: float) -> float:
    return 40 + 60 * (1 - days_of_cover / COVER_TARGET_DAYS)


def _alert(risk_type: str, entity_id: int, entity: str, score: float, reason: str, action: str) -> dict:
    score = round(float(score), 1)
    return {"risk_type": risk_type, "entity_id": entity_id, "entity": entity, "score": score,
            "severity": severity(score), "reason": reason, "action": action}


def stock_alerts(db: Session, flt: f.Filters) -> list[dict]:
    multiplier = get_settings().overstock_multiplier
    rows = fetch_all(db, f"""
        SELECT inventory_id, product_name, warehouse_name, quantity, reorder_level
        FROM v_inventory_overview v
        WHERE {f.warehouse('v.warehouse_id')} AND {f.product('v')}
          AND (quantity <= reorder_level OR quantity > reorder_level * :multiplier)
    """, {**flt.params(), "multiplier": multiplier})
    alerts = []
    for r in rows:
        qty, reorder = r["quantity"], r["reorder_level"]
        name = f"{r['product_name']} @ {r['warehouse_name']}"
        if qty <= reorder:
            alerts.append(_alert(
                "Stockout", r["inventory_id"], name, stockout_score(qty, reorder),
                f"{qty} units on hand, reorder level {reorder}",
                f"Raise a purchase order for at least {int(reorder * 2 - qty)} units"))
        else:
            alerts.append(_alert(
                "Overstock", r["inventory_id"], name, overstock_score(qty, reorder, multiplier),
                f"{qty} units is {qty / reorder:.1f}x the reorder level (limit {multiplier:g}x)",
                "Pause replenishment; transfer surplus or run a promotion"))
    return alerts


def supplier_alerts(db: Session, flt: f.Filters) -> list[dict]:
    threshold = get_settings().supplier_otd_threshold
    rows = fetch_all(db, f"""
        SELECT * FROM ({supplier_service.PERFORMANCE_SQL}) r
        WHERE received_orders >= 5 AND on_time_pct < :threshold
    """, {**flt.params(), "threshold": threshold})
    return [_alert(
        "Supplier", r["supplier_id"], r["supplier_name"], supplier_score(r["on_time_pct"], threshold),
        f"On-time delivery {r['on_time_pct']:.1f}% (minimum {threshold:g}%), {r['late_orders']} late orders",
        "Review the contract and shift volume to an alternative supplier") for r in rows]


def shipment_alerts(db: Session, flt: f.Filters) -> list[dict]:
    rows = fetch_all(db, f"""
        SELECT shipment_id, order_id, customer_name, warehouse_name, expected_delivery, days_overdue, status
        FROM v_shipment_performance v
        WHERE is_overdue AND {f.SHIPMENT_WHERE}
    """, flt.params())
    return [_alert(
        "Shipment", r["shipment_id"], f"Shipment #{r['shipment_id']} (order #{r['order_id']})",
        shipment_score(r["days_overdue"]),
        f"{r['status']}, {r['days_overdue']} days past expected date {r['expected_delivery']}",
        f"Trace with the carrier from {r['warehouse_name']} and notify {r['customer_name']}") for r in rows]


def demand_alerts(db: Session, flt: f.Filters) -> list[dict]:
    threshold = get_settings().demand_growth_threshold
    return [_alert(
        "Demand", r["product_id"], r["product_name"], demand_score(r["days_of_cover"]),
        f"Demand up {r['growth_pct']:.0f}% in 30 days; stock covers {r['days_of_cover']:.0f} days",
        f"Replenish about {max(0, int(r['recent_units'] - r['on_hand']))} units to restore 30 days of cover")
        for r in analytics_service.demand_growth(db, flt)
        if r["growth_pct"] >= threshold and r["days_of_cover"] < COVER_TARGET_DAYS]


DETECTORS = {
    "Supplier": supplier_alerts,
    "Shipment": shipment_alerts,
    "Demand": demand_alerts,
}


def detect(db: Session, flt: f.Filters, risk_type: str | None = None, level: str | None = None,
           search: str | None = None, page: int = 1, page_size: int = 20) -> dict:
    alerts = stock_alerts(db, flt)
    for detector in DETECTORS.values():
        alerts.extend(detector(db, flt))

    # Summary reflects the global filters, not the table's type/severity/search selection.
    summary = [{"risk_type": t,
                **{s.lower(): sum(a["risk_type"] == t and a["severity"] == s for a in alerts)
                   for s in ("HIGH", "MEDIUM", "LOW")}} for t in RISK_TYPES]

    selected = [a for a in alerts
                if (not risk_type or a["risk_type"] == risk_type)
                and (not level or a["severity"] == level)
                and (not search or search.lower() in a["entity"].lower())]
    selected.sort(key=lambda a: (-a["score"], a["risk_type"], a["entity_id"]))
    start = (page - 1) * page_size
    return {"summary": summary, "items": selected[start:start + page_size], "total": len(selected),
            "page": page, "page_size": page_size}
