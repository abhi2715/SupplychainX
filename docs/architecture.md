# Architecture

SupplyChainX is a modular monolith: one database, one API process, one single-page app.

```mermaid
flowchart TD
    G[data/generate_data.py<br/>seeded synthetic data] --> C[(CSV files)]
    C --> L[data/load_data.py<br/>Pandas validation, one transaction]
    L --> DB[(PostgreSQL)]
    DB --> V[SQL views, functions, CTEs, window functions]
    V --> S[services/<br/>analytics + risk engine]
    S --> R[routes/<br/>FastAPI + Pydantic]
    R --> UI[React + TypeScript<br/>Recharts dashboards]
```

## Backend layers
| Layer | Responsibility |
|---|---|
| `routes/` | HTTP, parameter validation, status codes |
| `schemas/` | Pydantic request and response contracts |
| `services/` | SQL analytics, Pandas statistics, risk rules, stock transactions |
| `models/` | SQLAlchemy mapping of the schema |
| `utils/` | Settings and global filter predicates |

Services return plain dictionaries built from SQL rows. The ORM is used for the transactional write
(`SELECT ... FOR UPDATE`); analytics are written as SQL because that is the point of the project.

## Request flow
1. A filter changes in the React app (`useFilters`).
2. `useApi` calls the endpoint through `services/api.ts`.
3. FastAPI validates query parameters into a `Filters` object.
4. The service runs parameterised SQL; a `NULL` parameter disables its predicate.
5. Pydantic validates the response.

## Design decisions
- **Analysis date.** `app_as_of_date()` is the latest order date, so historical demo data does not drift
  into "everything is overdue".
- **One definition per metric.** Stock risk and supplier reliability are SQL functions used by views and queries.
- **Filter scope.** Inventory is a snapshot (no date filter). Purchase orders have no warehouse.
  Shipments filter by expected delivery date.
- **SQL safety.** Query text is assembled only from constants in the code; user values are bound parameters.
- **Deployment.** For hosting, one container serves both API and compiled UI (no CORS, one URL).
  Docker Compose runs database, API and nginx separately.

## Known limitations
- There is no user authentication. The single write endpoint can be protected with `WRITE_API_KEY`.
- The risk report is computed on each request and paginated in Python. That is fine at this data size;
  a much larger system would materialise alerts.
- The forecast is a flat 7-day moving average with no trend or seasonality.
- Stock updates adjust inventory only; they do not create purchase or customer orders.
