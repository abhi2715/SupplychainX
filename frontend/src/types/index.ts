// Mirrors backend/app/schemas/schemas.py
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface Filters {
  start_date: string; end_date: string; warehouse_id: string; category: string; supplier_id: string
}
export interface FilterOptions {
  warehouses: { id: number; name: string }[]; suppliers: { id: number; name: string }[]
  categories: string[]; min_date: string | null; max_date: string | null; writes_require_key: boolean
}
export interface DashboardSummary {
  as_of_date: string; total_products: number; total_inventory_value: number; total_orders: number
  total_revenue: number; active_suppliers: number; delayed_shipments: number; delivered_late: number
  overdue_open: number; low_stock_products: number; on_time_delivery_pct: number | null
}
export interface MonthlySales {
  month: string; orders: number; units: number; revenue: number; mom_change_pct: number | null
  cumulative_revenue: number
}
export interface InventoryDistribution {
  by_warehouse: {
    warehouse_id: number; warehouse_name: string; quantity: number; stock_value: number
    high_risk_items: number; capacity: number; utilisation_pct: number; above_average_value: boolean
  }[]
  by_category: { category: string; quantity: number; stock_value: number; value_share_pct: number | null }[]
  by_risk: { risk_level: string; items: number; stock_value: number }[]
}
export interface InventoryItem {
  inventory_id: number; product_id: number; product_name: string; category: string; warehouse_id: number
  warehouse_name: string; quantity: number; reorder_level: number; stock_value: number; risk_level: string
  stock_ratio: number; is_overstock: boolean; last_updated: string
}
export interface InventorySummary {
  total_quantity: number; total_value: number; stock_records: number; high_risk: number
  medium_risk: number; low_risk: number; overstocked: number; low_stock_products: number
}
export interface Movement {
  movement_id: number; product_name: string; warehouse_name: string; old_quantity: number
  new_quantity: number; change: number; reason: string | null; changed_at: string
}
export interface SupplierScore {
  supplier_id: number; supplier_name: string; location: string; total_orders: number
  received_orders: number; on_time_orders: number; late_orders: number; on_time_pct: number | null
  avg_delay_days: number | null; reliability_score: number | null; reliability_rank: number | null
  rating: string; below_average: boolean | null; repeated_late: boolean
}
export interface SupplierPerformance {
  summary: {
    total_suppliers: number; active_suppliers: number; total_purchase_orders: number
    received_orders: number; pending_orders: number; on_time_pct: number | null; avg_delay_days: number | null
  }
  ranking: SupplierScore[]
  by_location: { location: string; suppliers: number; purchase_orders: number; on_time_pct: number | null; avg_delay_days: number | null }[]
  table: Page<SupplierScore>
}
export interface Shipment {
  shipment_id: number; order_id: number; warehouse_name: string; customer_name: string; region: string
  shipped_date: string | null; expected_delivery: string; actual_delivery: string | null; status: string
  delay_days: number | null; days_overdue: number | null; is_late: boolean; is_overdue: boolean
}
export interface ShipmentAnalytics {
  summary: {
    total_shipments: number; delivered: number; in_transit: number; pending: number; delivered_late: number
    overdue_open: number; delayed: number; avg_delivery_days: number | null; avg_delay_days: number | null
    on_time_pct: number | null
  }
  status_distribution: { status: string; shipments: number }[]
  monthly_delays: { month: string; delivered: number; late: number; late_pct: number; avg_delay_days: number | null; late_pct_change: number | null }[]
  by_warehouse: { warehouse_name: string; delivered_late: number; overdue_open: number; delayed_pct: number }[]
  by_date: { date: string; delivered_late: number; overdue_open: number }[]
}
export interface TopProduct {
  product_id: number; product_name: string; category: string; units: number; revenue: number
  position: number; units_rank: number; category_rank: number; above_average_demand: boolean
}
export interface SalesAnalytics {
  summary: { total_orders: number; units_sold: number; revenue: number }
  monthly: MonthlySales[]
  by_category: { category: string; units: number; revenue: number }[]
  top_products: TopProduct[]
}
export interface DemandAnalytics {
  daily: { date: string; units: number; moving_avg: number | null }[]
  forecast: { method: string; daily_forecast: number | null; mae: number | null; forecast: { date: string; units: number }[] }
  growth: {
    product_id: number; product_name: string; category: string; recent_units: number
    previous_units: number; on_hand: number; growth_pct: number; days_of_cover: number | null
  }[]
  comparison: { month: string; product_id: number; product_name: string; units: number }[]
}
export interface RiskAlert {
  risk_type: string; entity_id: number; entity: string; score: number; severity: string
  reason: string; action: string
}
export interface RiskReport extends Page<RiskAlert> {
  summary: { risk_type: string; high: number; medium: number; low: number }[]
}
export interface Product { product_id: number; product_name: string; category: string }
