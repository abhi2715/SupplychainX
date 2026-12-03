# SupplyChainX

**Supply Chain Intelligence & Inventory Risk Analytics Platform**
*Smarter Supply Chains. Better Decisions.*

A full-stack analytics application (React + FastAPI + PostgreSQL) that monitors inventory, suppliers,
customer orders and shipments, and turns them into prioritised operational risks. Every number on screen
is computed from the database.

![Overview dashboard](screenshots/overview.png)

## Problem statement
Supply chain data is usually spread across stock sheets, purchase records and courier updates. Shortages,
unreliable suppliers and stuck shipments are noticed after they have already hurt customers.

## Objectives
- Model a medium-sized supply chain in a normalised relational database.
- Answer operational questions with SQL: what is running out, who delivers late, what is stuck, what is selling.
- Detect risks with transparent rules and suggest an action for each.

## Features
| Page | What it answers |
|---|---|
| Overview | Eight KPIs and eight charts with global date, warehouse, category and supplier filters |
| Inventory | Stock value, risk classes, overstock, search, transactional stock adjustment with history |
| Suppliers | On-time %, average delay, reliability ranking, repeated offenders, comparison by location |
| Shipments | Status mix, late vs overdue, delays by warehouse and date, tracking table |
| Demand & Sales | Revenue trends, top products, comparison, 7-day moving average and forecast |
| Risk Monitoring | Stockout, overstock, supplier, shipment and demand alerts with reasons and actions |

### Three different questions
- **Inventory monitoring** is about the present: how much stock is on hand now, compared with its reorder level.
- **Supplier performance** is about the past behaviour of partners: did received purchase orders arrive on time?
- **Demand analytics** is about customers: how many units were ordered over time, and where is that heading?

The demand risk rule joins the first and third: rising demand with too little stock to cover it.

## Technology stack
Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, Psycopg 3, Pandas, NumPy, Alembic, Pytest · PostgreSQL 17 ·
React 19, TypeScript, Vite, Tailwind CSS 4, Recharts, Lucide, React Router · Docker Compose.

## Architecture
```mermaid
flowchart TD
    A[Synthetic CSV dataset] --> B[Pandas validation and loading]
    B --> C[(PostgreSQL)]
    C --> D[SQL analytics: CTEs, joins, windows, views]
    D --> E[FastAPI services and risk engine]
    E --> F[React + TypeScript dashboard]
```
More detail and known limitations: [docs/architecture.md](docs/architecture.md).

## Database
Full column-level ER diagram: [docs/database_design.md](docs/database_design.md).

```mermaid
erDiagram
    suppliers ||--o{ supplier_products : offers
    products ||--o{ supplier_products : has
    products ||--o{ inventory : stocked
    warehouses ||--o{ inventory : holds
    suppliers ||--o{ purchase_orders : receives
    purchase_orders ||--|{ purchase_order_items : contains
    products ||--o{ purchase_order_items : in
    customers ||--o{ orders : places
    warehouses ||--o{ orders : fulfils
    orders ||--|{ order_items : contains
    products ||--o{ order_items : in
    orders ||--o{ shipments : has
    inventory ||--o{ inventory_movements : logs
```

| Table | Contents | Rows |
|---|---|---|
| suppliers | Vendors and locations | 100 |
| warehouses | Storage sites and capacity | 20 |
| products | Catalogue, category, list price | 500 |
| customers | Buyers and regions | 1,000 |
| supplier_products | Which supplier sells what, at what cost and lead time | ~980 |
| inventory | Stock and reorder level per product and warehouse | 4,000 |
| purchase_orders / purchase_order_items | Replenishment from suppliers | 5,000 / ~15,000 |
| orders / order_items | Customer sales | 10,000 / ~25,000 |
| shipments | Deliveries (an order can be split) | 15,000 |
| inventory_movements | Trigger-maintained audit history | grows with updates |

## How SQL solves the supply chain problems
| Concept | Business use | Where |
|---|---|---|
| INNER / LEFT JOIN | Stock by product and warehouse; suppliers without orders | `database/views.sql` |
| Aggregations, `FILTER`, `HAVING` | On-time %, repeated late suppliers | `sql/supplier_analysis.sql` |
| Subqueries | Above-average demand and warehouse value, below-average reliability | `sql/`, services |
| CTEs | Demand growth against stock | `analytics_service.demand_growth` |
| `ROW_NUMBER`, `RANK`, `DENSE_RANK` | Product and supplier rankings | `sql/sales_analysis.sql` |
| `LAG`, `LEAD` | Month-over-month revenue and delay rate | `analytics_service.monthly_sales` |
| `AVG() OVER`, `SUM() OVER` | Moving average, running revenue, category share | services |
| Views and functions | One definition per business metric | `database/views.sql` |
| Indexes, `EXPLAIN ANALYZE` | Filter and join performance | `database/indexes.sql`, `sql/advanced_analytics.sql` |
| Transactions, row locks | Atomic stock changes that can never go negative | `inventory_service.apply_stock_changes` |
| Trigger | Stock movement history | `database/schema.sql` |

## Data science techniques
- **Inventory risk:** HIGH if quantity ≤ reorder level; MEDIUM if ≤ 1.5 × reorder level; otherwise LOW.
- **Supplier reliability:** `0.7 × on_time_pct + 0.3 × max(0, 100 − 10 × avg_days_late)`, using received orders only.
  `avg_days_late` counts early and on-time orders as zero. Ratings: ≥85 Excellent, ≥70 Good, ≥50 Watch, else Poor.
- **Demand:** daily units from non-cancelled orders, with zero-filled calendar days.
- **Moving average forecast:** each future day equals the mean of the last 7 actual days. It is a flat baseline.
  The mean absolute error of the same rule applied one day ahead over history is shown beside it.
- **Sales trend:** month-over-month percentage change.
- **Shipment delay:** `actual − expected` for delivered shipments only. Open shipments past their date are "overdue".

### Risk scoring
Score ≥ 70 is HIGH, ≥ 45 MEDIUM, otherwise LOW.

| Risk | Alert when | Score |
|---|---|---|
| Stockout | quantity ≤ reorder level | 60 + 40 × (1 − qty / reorder) |
| Overstock | quantity > reorder × 4 | 30 + 40 × min(1, qty / threshold − 1) |
| Supplier | on-time < 75% with ≥ 5 received orders | 50 + 50 × (75 − on_time) / 75 |
| Shipment | undelivered and past expected date | min(100, 45 + 5 × days overdue) |
| Demand | 30-day growth ≥ 25% and cover < 30 days | 40 + 60 × (1 − cover / 30) |

Thresholds are configurable with `OVERSTOCK_MULTIPLIER`, `SUPPLIER_OTD_THRESHOLD` and `DEMAND_GROWTH_THRESHOLD`.

## Screenshots
| Inventory | Suppliers |
|---|---|
| ![Inventory](screenshots/inventory.png) | ![Suppliers](screenshots/suppliers.png) |
| **Shipments** | **Demand & Sales** |
| ![Shipments](screenshots/shipments.png) | ![Demand](screenshots/demand.png) |
| **Risk Monitoring** | **Mobile** |
| ![Risks](screenshots/risks.png) | <img src="screenshots/mobile.png" width="260" alt="Mobile view"> |

## API
Interactive Swagger documentation is served at `/api/docs`.

| Method and path | Purpose |
|---|---|
| GET `/api/dashboard/summary` · `revenue-trend` · `inventory-distribution` · `supplier-performance` · `shipment-analytics` · `top-products` · `filters` | Dashboard |
| GET `/api/inventory` · `/risks` · `/movements` | Stock levels, risk list, history |
| POST `/api/inventory/update` | Atomic stock adjustment |
| GET `/api/suppliers` · `/performance` | Suppliers |
| GET `/api/shipments` · `/delayed` | Shipments |
| GET `/api/products` | Catalogue |
| GET `/api/analytics/sales` · `demand` · `risk` | Analytics |
| GET `/api/health` | Health check |

Common filters: `start_date`, `end_date`, `warehouse_id`, `category`, `supplier_id`.
Large lists accept `page` and `page_size` (max 100).

```bash
curl -X POST http://localhost:8000/api/inventory/update \
  -H "Content-Type: application/json" -H "X-API-Key: $WRITE_API_KEY" \
  -d '{"changes":[{"product_id":1,"warehouse_id":2,"quantity_change":25}],"reason":"Goods received"}'
```
(Pick a product and warehouse pair that exists in `GET /api/inventory`.)

## Running it

### Option A: Docker Compose
```bash
cp .env.example .env        # set POSTGRES_PASSWORD (letters and digits)
docker compose up --build
```
Open http://localhost:8080 (API docs: http://localhost:8000/api/docs). The first start creates the schema and
loads the demo data. Data persists in the `pgdata` volume; `docker compose down -v` erases it.

### Option B: local installation
Requirements: Python 3.12+, Node.js 22+, PostgreSQL 14+.

```bash
createdb supplychainx

cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                  # set DATABASE_URL
alembic upgrade head
python ../data/load_data.py           # --reset to reload
uvicorn app.main:app --reload         # http://localhost:8000

# second terminal
cd frontend
npm install
npm run dev                           # http://localhost:5173
```
To regenerate the CSV files: `python data/generate_data.py` (fixed seed 42).

### Environment variables
| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (required) |
| `WRITE_API_KEY` | If set, stock updates require the `X-API-Key` header. **Set it on any public host.** |
| `CORS_ORIGINS` | Allowed browser origins when the UI is hosted separately |
| `OVERSTOCK_MULTIPLIER`, `SUPPLIER_OTD_THRESHOLD`, `DEMAND_GROWTH_THRESHOLD` | Risk thresholds |
| `SEED_DEMO_DATA` | Container start loads demo data into an empty database (default `true`) |
| `VITE_API_URL` | Frontend build-time API address if not same-origin |

## Deployment
The root `Dockerfile` builds one image containing the API and the compiled UI. It needs only `DATABASE_URL`
(and `PORT`, which most hosts set for you).

**Render (blueprint included):** push to GitHub, then in Render choose *New → Blueprint* and select the
repository. `render.yaml` creates the database and web service and generates a `WRITE_API_KEY`
(find it in the service's environment settings). Free plans sleep when idle and have limits on free
databases; check the current terms before relying on one.

**Any other Docker host** (Railway, Fly.io, a VPS):
```bash
docker build -t supplychainx .
docker run -p 8000:8000 -e DATABASE_URL=... -e WRITE_API_KEY=... supplychainx
```

## Testing
```bash
createdb supplychainx_test
cd backend
TEST_DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/supplychainx_test pytest
cd ../frontend && npm run build      # TypeScript check + production build
```
The tests wipe the test database and rebuild it, and refuse to run unless its name contains `test`.
They cover connectivity, model/schema agreement, referential integrity, calculations against independent
recomputation, filters, validation, pagination, rollback, and that every script in `sql/` executes.

## Project layout
```
backend/    FastAPI app (routes, services, schemas, models) and tests
frontend/   React + TypeScript app
database/   schema, indexes, views, post-load seed step, Alembic migrations
data/       generator, loader and CSV dataset
sql/        documented analytical queries
docs/       architecture and database design
```

## Future enhancements
- User authentication and role-based access
- Forecasting with trend and weekly seasonality, evaluated against the moving-average baseline
- Purchase-order creation from a stockout alert
- Materialised views and scheduled refresh for larger data volumes
- CSV export and email alerts

## Licence
MIT. All data is synthetic.
