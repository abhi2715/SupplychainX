"""Generate a deterministic, internally consistent synthetic supply-chain dataset.

    python data/generate_data.py            # writes data/sample_data/*.csv

Business patterns built into the data:
  * suppliers are reliable (60%), average (25%) or poor (15%) at delivering on time
  * product demand is long-tailed; some products are slow movers, some are trending up
  * four warehouses run short of stock and four hold excess; short ones also ship late more often
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
END_DATE = date(2026, 11, 30)  # last day of history (the "as of" date of the demo)
DAYS = 365
OUT_DIR = Path(__file__).resolve().parent / "sample_data"

N_SUPPLIERS, N_WAREHOUSES, N_PRODUCTS, N_CUSTOMERS = 100, 20, 500, 1000
N_PURCHASE_ORDERS, N_ORDERS, N_SHIPMENTS = 5000, 10000, 15000

CITIES = ["Mumbai", "Delhi", "Bengaluru", "Chennai", "Hyderabad", "Pune", "Ahmedabad", "Kolkata",
          "Jaipur", "Surat"]
REGIONS = ["North", "South", "East", "West", "Central"]
# category: (price low, price high, nouns)
CATEGORIES = {
    "Electronics": (20, 400, ["Sensor", "Router", "Adapter", "Monitor", "Controller"]),
    "Industrial": (35, 600, ["Pump", "Valve", "Bearing", "Motor", "Gearbox"]),
    "Office Supplies": (3, 60, ["Binder", "Stapler", "Notebook", "Toner", "Organizer"]),
    "Packaging": (1, 30, ["Carton", "Tape Roll", "Pallet Wrap", "Mailer", "Label Pack"]),
    "Safety Equipment": (8, 150, ["Helmet", "Gloves", "Goggles", "Harness", "Respirator"]),
    "Tools": (10, 250, ["Drill", "Wrench Set", "Grinder", "Saw", "Torque Driver"]),
}
ADJECTIVES = ["Apex", "Nova", "Prime", "Titan", "Vertex", "Orbit", "Summit", "Delta", "Quantum", "Atlas"]
FIRST = ["Aarav", "Diya", "Ishaan", "Meera", "Kabir", "Anaya", "Rohan", "Sara", "Vivaan", "Nisha"]
LAST = ["Sharma", "Iyer", "Patel", "Reddy", "Khan", "Das", "Nair", "Gupta", "Joshi", "Rao"]


def generate(seed: int = SEED, end: date = END_DATE) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    start = end - timedelta(days=DAYS - 1)
    created = f"{start - timedelta(days=30)} 09:00:00+00"
    day = lambda offset: start + timedelta(days=int(offset))  # noqa: E731

    # ── master data ───────────────────────────────────────────────
    suppliers = pd.DataFrame([{
        "supplier_id": i,
        "supplier_name": f"{ADJECTIVES[(i - 1) % 10]} {['Industries', 'Traders', 'Components', 'Supply Co', 'Global', 'Works', 'Logistics', 'Manufacturing', 'Enterprises', 'Partners'][(i - 1) // 10]}",
        "location": str(rng.choice(CITIES)),
        "contact_email": f"contact{i}@supplier{i}.example.com",
        "created_at": created,
    } for i in range(1, N_SUPPLIERS + 1)])
    profile = rng.permutation(["reliable"] * 60 + ["average"] * 25 + ["poor"] * 15)
    late_prob = {"reliable": 0.05, "average": 0.25, "poor": 0.65}
    max_late = {"reliable": 3, "average": 7, "poor": 15}

    wh_profile = rng.permutation(["short"] * 4 + ["excess"] * 4 + ["normal"] * 12)

    categories = list(CATEGORIES)
    products = []
    for i in range(1, N_PRODUCTS + 1):
        cat = categories[(i - 1) % len(categories)]
        low, high, nouns = CATEGORIES[cat]
        products.append({
            "product_id": i,
            "product_name": f"{rng.choice(ADJECTIVES)} {rng.choice(nouns)} {i:03d}",
            "category": cat,
            "unit_price": round(float(rng.uniform(low, high)), 2),
            "created_at": created,
        })
    products = pd.DataFrame(products)
    price = dict(zip(products.product_id, products.unit_price))

    # Long-tailed popularity, with explicit slow movers and trending products.
    popularity = rng.lognormal(0, 1.0, N_PRODUCTS)
    special = rng.permutation(N_PRODUCTS)
    slow, trending = special[:60], special[60:90]
    popularity[slow] *= 0.08
    popularity[trending] *= 2.5

    customers = pd.DataFrame([{
        "customer_id": i,
        "customer_name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
        "region": str(rng.choice(REGIONS)),
        "email": f"customer{i}@example.com",
        "created_at": created,
    } for i in range(1, N_CUSTOMERS + 1)])

    # Every product has 1-3 suppliers and every supplier has at least one product.
    pairs: dict[tuple[int, int], dict] = {}
    for p in range(1, N_PRODUCTS + 1):
        chosen = {(p - 1) % N_SUPPLIERS + 1}
        chosen.update(int(s) for s in rng.choice(np.arange(1, N_SUPPLIERS + 1), rng.integers(0, 3), replace=False))
        for s in sorted(chosen):
            pairs[(s, p)] = {"supplier_id": s, "product_id": p,
                             "unit_cost": round(price[p] * float(rng.uniform(0.5, 0.75)), 2),
                             "lead_time_days": int(rng.integers(4, 22))}
    supplier_products = pd.DataFrame(pairs.values())
    supplier_products.insert(0, "supplier_product_id", range(1, len(supplier_products) + 1))
    catalogue = {s: g.product_id.to_numpy() for s, g in supplier_products.groupby("supplier_id")}

    # Each warehouse stocks a subset of products (8 warehouses per product).
    stocked: dict[int, list[int]] = {w: [] for w in range(1, N_WAREHOUSES + 1)}
    for p in range(1, N_PRODUCTS + 1):
        for w in rng.choice(np.arange(1, N_WAREHOUSES + 1), 8, replace=False):
            stocked[int(w)].append(p)

    # ── purchase orders ───────────────────────────────────────────
    purchase_orders, po_items = [], []
    po_dates = np.sort(rng.integers(0, DAYS, N_PURCHASE_ORDERS))
    for po_id, offset in enumerate(po_dates, start=1):
        s = int(rng.integers(1, N_SUPPLIERS + 1))
        items = rng.choice(catalogue[s], min(len(catalogue[s]), int(rng.integers(1, 6))), replace=False)
        lead = max(pairs[(s, int(p))]["lead_time_days"] for p in items)
        order_date = day(offset)
        expected = order_date + timedelta(days=lead)
        kind = profile[s - 1]
        if rng.random() < late_prob[kind]:
            arrival = expected + timedelta(days=int(rng.integers(1, max_late[kind] + 1)))
        else:
            arrival = max(order_date + timedelta(days=1), expected - timedelta(days=int(rng.integers(0, 3))))
        if rng.random() < 0.02:
            status, received = "Cancelled", None
        elif arrival > end:
            status, received = "Pending", None
        else:
            status, received = "Received", arrival
        purchase_orders.append({"po_id": po_id, "supplier_id": s, "order_date": order_date,
                                "expected_date": expected, "received_date": received, "status": status})
        for p in items:
            po_items.append({"po_id": po_id, "product_id": int(p), "quantity": int(rng.integers(20, 401)),
                             "unit_cost": pairs[(s, int(p))]["unit_cost"]})

    # ── customer orders ───────────────────────────────────────────
    offsets = np.arange(DAYS)
    weekday = np.array([day(d).weekday() for d in offsets])
    daily_weight = (1 + 0.5 * offsets / DAYS) * np.where(weekday >= 5, 0.6, 1.0)  # growth + weekends
    order_offsets = np.sort(rng.choice(offsets, N_ORDERS, p=daily_weight / daily_weight.sum()))
    order_offsets[-1] = DAYS - 1  # guarantees app_as_of_date() == END_DATE

    orders, order_items = [], []
    for order_id, offset in enumerate(order_offsets, start=1):
        w = int(rng.integers(1, N_WAREHOUSES + 1))
        available = np.array(stocked[w])
        weights = popularity[available - 1].copy()
        if offset >= DAYS - 45:  # trending products surge in the last 45 days
            weights[np.isin(available - 1, trending)] *= 7
        chosen = rng.choice(available, int(rng.integers(1, 5)), replace=False, p=weights / weights.sum())
        orders.append({"order_id": order_id, "customer_id": int(rng.integers(1, N_CUSTOMERS + 1)),
                       "warehouse_id": w, "order_date": day(offset), "status": "Pending"})
        for p in chosen:
            order_items.append({"order_id": order_id, "product_id": int(p),
                                "quantity": int(rng.integers(1, 13)), "unit_price": price[int(p)]})

    # ── shipments ─────────────────────────────────────────────────
    cancelled = rng.random(N_ORDERS) < 0.04
    for i in np.flatnonzero(cancelled):
        orders[i]["status"] = "Cancelled"
    # Orders from the last two days may not have a shipment yet.
    unshipped = (order_offsets >= DAYS - 2) & (rng.random(N_ORDERS) < 0.5)
    eligible = np.flatnonzero(~cancelled & ~unshipped)
    per_order = np.ones(len(eligible), dtype=int)
    extra = rng.choice(len(eligible), N_SHIPMENTS - len(eligible), replace=True)  # split shipments
    np.add.at(per_order, extra, 1)

    shipments = []
    ship_late = {"short": 0.30, "normal": 0.12, "excess": 0.07}
    for idx, count in zip(eligible, per_order):
        order = orders[idx]
        statuses = []
        for _ in range(count):
            planned = order["order_date"] + timedelta(days=int(rng.integers(0, 4)))
            expected = planned + timedelta(days=int(rng.integers(3, 8)))
            delta = (int(rng.integers(1, 9)) if rng.random() < ship_late[wh_profile[order["warehouse_id"] - 1]]
                     else -int(rng.integers(0, 3)))
            arrival = max(planned + timedelta(days=1), expected + timedelta(days=delta))
            if planned > end:
                shipped, actual, status = None, None, "Pending"
            elif arrival > end or rng.random() < 0.006:  # a few shipments get stuck in transit
                shipped, actual, status = planned, None, "In Transit"
            else:
                shipped, actual, status = planned, arrival, "Delivered"
            statuses.append(status)
            shipments.append({"order_id": order["order_id"], "shipped_date": shipped,
                              "expected_delivery": expected, "actual_delivery": actual, "status": status})
        if all(s == "Delivered" for s in statuses):
            order["status"] = "Delivered"
        elif all(s == "Pending" for s in statuses):
            order["status"] = "Processing"
        else:
            order["status"] = "Shipped"

    # ── inventory snapshot (sized from observed demand) ───────────
    items_df = pd.DataFrame(order_items).merge(pd.DataFrame(orders)[["order_id", "warehouse_id"]], on="order_id")
    demand = items_df.groupby("product_id").quantity.sum()
    inventory = []
    for w, plist in stocked.items():
        for p in plist:
            monthly = demand.get(p, 0) / 12
            reorder = int(max(10, round(monthly / 8 * rng.uniform(0.8, 1.6) + rng.integers(5, 25))))
            kind = wh_profile[w - 1]
            high, medium = {"short": (0.38, 0.22), "normal": (0.07, 0.13), "excess": (0.01, 0.03)}[kind]
            roll = rng.random()
            if p - 1 in trending and roll < 0.85:
                ratio = rng.uniform(0.1, 0.8)       # trending but under-stocked -> demand risk
            elif p - 1 in slow and roll < 0.5:
                ratio = rng.uniform(4.5, 9.0)       # slow movers pile up
            elif roll < high:
                ratio = rng.uniform(0.0, 1.0)
            elif roll < high + medium:
                ratio = rng.uniform(1.05, 1.5)
            elif kind == "excess" and rng.random() < 0.45:
                ratio = rng.uniform(4.2, 8.0)
            else:
                ratio = rng.uniform(1.6, 3.8)
            inventory.append({"product_id": p, "warehouse_id": w, "quantity": int(reorder * ratio),
                              "reorder_level": reorder, "last_updated": f"{end} 18:00:00+00"})

    on_hand = pd.DataFrame(inventory).groupby("warehouse_id").quantity.sum()
    warehouses = pd.DataFrame([{
        "warehouse_id": w,
        "warehouse_name": f"{CITIES[(w - 1) % 10]} Hub {'A' if w <= 10 else 'B'}",
        "location": CITIES[(w - 1) % 10],
        "capacity": int(np.ceil(on_hand[w] * rng.uniform(1.15, 1.9) / 1000) * 1000),
        "created_at": created,
    } for w in range(1, N_WAREHOUSES + 1)])

    def with_id(rows: list[dict], column: str) -> pd.DataFrame:
        frame = pd.DataFrame(rows)
        frame.insert(0, column, range(1, len(frame) + 1))
        return frame

    return {
        "suppliers": suppliers,
        "warehouses": warehouses,
        "products": products,
        "customers": customers,
        "supplier_products": supplier_products,
        "inventory": with_id(inventory, "inventory_id"),
        "purchase_orders": pd.DataFrame(purchase_orders),
        "purchase_order_items": with_id(po_items, "po_item_id"),
        "orders": pd.DataFrame(orders),
        "order_items": with_id(order_items, "order_item_id"),
        "shipments": with_id(shipments, "shipment_id"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--end-date", type=date.fromisoformat, default=END_DATE)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, frame in generate(args.seed, args.end_date).items():
        frame.to_csv(args.out / f"{name}.csv", index=False)
        print(f"{name:22s} {len(frame):>7,d} rows")


if __name__ == "__main__":
    main()
