"""Pydantic request and response models."""
from datetime import date, datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field, model_validator

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


# ── dashboard ──
class DashboardSummary(BaseModel):
    as_of_date: date
    total_products: int
    total_inventory_value: float
    total_orders: int
    total_revenue: float
    active_suppliers: int
    delayed_shipments: int
    delivered_late: int
    overdue_open: int
    low_stock_products: int
    on_time_delivery_pct: float | None


class MonthlySales(BaseModel):
    month: str
    orders: int
    units: int
    revenue: float
    mom_change_pct: float | None
    next_month_revenue: float | None
    cumulative_revenue: float


class WarehouseStock(BaseModel):
    warehouse_id: int
    warehouse_name: str
    quantity: int
    stock_value: float
    high_risk_items: int
    capacity: int
    utilisation_pct: float
    above_average_value: bool


class CategoryStock(BaseModel):
    category: str
    quantity: int
    stock_value: float
    value_share_pct: float | None


class RiskBucket(BaseModel):
    risk_level: str
    items: int
    stock_value: float


class InventoryDistribution(BaseModel):
    by_warehouse: list[WarehouseStock]
    by_category: list[CategoryStock]
    by_risk: list[RiskBucket]


# ── inventory ──
class InventoryItem(BaseModel):
    inventory_id: int
    product_id: int
    product_name: str
    category: str
    warehouse_id: int
    warehouse_name: str
    quantity: int
    reorder_level: int
    stock_value: float
    risk_level: str
    stock_ratio: float
    is_overstock: bool
    last_updated: datetime


class InventorySummary(BaseModel):
    total_quantity: int
    total_value: float
    stock_records: int
    high_risk: int
    medium_risk: int
    low_risk: int
    overstocked: int
    low_stock_products: int


class InventoryRisks(BaseModel):
    summary: InventorySummary
    items: list[InventoryItem]
    total: int
    page: int
    page_size: int


class StockChange(BaseModel):
    product_id: int = Field(ge=1, le=2_147_483_647)
    warehouse_id: int = Field(ge=1, le=2_147_483_647)
    quantity_change: int = Field(ge=-1_000_000, le=1_000_000, description="Positive adds stock, negative removes")

    @model_validator(mode="after")
    def non_zero(self):
        if self.quantity_change == 0:
            raise ValueError("quantity_change must not be zero")
        return self


class StockUpdateRequest(BaseModel):
    changes: list[StockChange] = Field(min_length=1, max_length=50)
    reason: str | None = Field(None, max_length=200)


class StockResult(BaseModel):
    product_id: int
    warehouse_id: int
    previous_quantity: int
    new_quantity: int
    risk_level: str


class StockUpdateResponse(BaseModel):
    updated: list[StockResult]


class Movement(BaseModel):
    movement_id: int
    product_name: str
    warehouse_name: str
    old_quantity: int
    new_quantity: int
    change: int
    reason: str | None
    changed_at: datetime


# ── suppliers ──
class Supplier(BaseModel):
    supplier_id: int
    supplier_name: str
    location: str
    contact_email: str
    products_supplied: int
    avg_lead_time_days: float | None


class SupplierScore(BaseModel):
    supplier_id: int
    supplier_name: str
    location: str
    total_orders: int
    received_orders: int
    on_time_orders: int
    late_orders: int
    on_time_pct: float | None
    avg_delay_days: float | None
    reliability_score: float | None
    reliability_rank: int | None
    rating: str
    below_average: bool | None
    repeated_late: bool


class SupplierSummary(BaseModel):
    total_suppliers: int
    active_suppliers: int
    total_purchase_orders: int
    received_orders: int
    pending_orders: int
    on_time_pct: float | None
    avg_delay_days: float | None


class LocationPerformance(BaseModel):
    location: str
    suppliers: int
    purchase_orders: int
    on_time_pct: float | None
    avg_delay_days: float | None


class SupplierPerformance(BaseModel):
    summary: SupplierSummary
    ranking: list[SupplierScore]
    by_location: list[LocationPerformance]
    table: Page[SupplierScore]


# ── shipments ──
class Shipment(BaseModel):
    shipment_id: int
    order_id: int
    warehouse_name: str
    customer_name: str
    region: str
    shipped_date: date | None
    expected_delivery: date
    actual_delivery: date | None
    status: str
    delay_days: int | None
    days_overdue: int | None
    is_late: bool
    is_overdue: bool


class ShipmentSummary(BaseModel):
    total_shipments: int
    delivered: int
    in_transit: int
    pending: int
    delivered_late: int
    overdue_open: int
    delayed: int
    avg_delivery_days: float | None
    avg_delay_days: float | None
    on_time_pct: float | None


class StatusCount(BaseModel):
    status: str
    shipments: int


class DelayMonth(BaseModel):
    month: str
    delivered: int
    late: int
    late_pct: float
    avg_delay_days: float | None
    late_pct_change: float | None


class WarehouseDelay(BaseModel):
    warehouse_name: str
    delivered_late: int
    overdue_open: int
    delayed_pct: float


class DateDelay(BaseModel):
    date: date
    delivered_late: int
    overdue_open: int


class ShipmentAnalytics(BaseModel):
    summary: ShipmentSummary
    status_distribution: list[StatusCount]
    monthly_delays: list[DelayMonth]
    by_warehouse: list[WarehouseDelay]
    by_date: list[DateDelay]


# ── products, sales, demand, risk ──
class Product(BaseModel):
    product_id: int
    product_name: str
    category: str
    unit_price: float
    units_sold: int
    revenue: float


class SalesSummary(BaseModel):
    total_orders: int
    units_sold: int
    revenue: float


class CategorySales(BaseModel):
    category: str
    units: int
    revenue: float


class TopProduct(BaseModel):
    product_id: int
    product_name: str
    category: str
    units: int
    revenue: float
    position: int
    units_rank: int
    category_rank: int
    above_average_demand: bool


class SalesAnalytics(BaseModel):
    summary: SalesSummary
    monthly: list[MonthlySales]
    by_category: list[CategorySales]
    top_products: list[TopProduct]


class DemandDay(BaseModel):
    date: date
    units: int
    moving_avg: float | None


class ForecastDay(BaseModel):
    date: date
    units: float


class Forecast(BaseModel):
    method: str
    daily_forecast: float | None
    mae: float | None
    forecast: list[ForecastDay]


class DemandGrowth(BaseModel):
    product_id: int
    product_name: str
    category: str
    recent_units: int
    previous_units: int
    on_hand: int
    growth_pct: float
    days_of_cover: float | None


class ProductMonth(BaseModel):
    month: str
    product_id: int
    product_name: str
    units: int


class DemandAnalytics(BaseModel):
    daily: list[DemandDay]
    forecast: Forecast
    growth: list[DemandGrowth]
    comparison: list[ProductMonth]


class RiskCount(BaseModel):
    risk_type: str
    high: int
    medium: int
    low: int


class RiskAlert(BaseModel):
    risk_type: str
    entity_id: int
    entity: str
    score: float
    severity: str
    reason: str
    action: str


class RiskReport(Page[RiskAlert]):
    summary: list[RiskCount]


class NamedOption(BaseModel):
    id: int
    name: str


class FilterOptions(BaseModel):
    warehouses: list[NamedOption]
    suppliers: list[NamedOption]
    categories: list[str]
    min_date: date | None
    max_date: date | None
    writes_require_key: bool
