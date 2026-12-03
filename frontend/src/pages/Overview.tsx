import { AlertTriangle, Boxes, CircleCheck, DollarSign, Package, ShoppingCart, Truck, Users } from 'lucide-react'
import { BarsChart, ChartCard, STATUS_COLORS, TrendChart } from '../components/Charts'
import { money, moneyCompact, num, pct } from '../components/format'
import KpiCard, { KpiGrid } from '../components/KpiCard'
import { Async } from '../components/States'
import { useApi } from '../hooks/useApi'
import { useFilterParams } from '../hooks/useFilters'
import type { DashboardSummary, InventoryDistribution, MonthlySales, ShipmentAnalytics, SupplierScore, TopProduct } from '../types'

export default function Overview() {
  const filters = useFilterParams()
  const summary = useApi<DashboardSummary>('/api/dashboard/summary', filters)
  const revenue = useApi<MonthlySales[]>('/api/dashboard/revenue-trend', filters)
  const inventory = useApi<InventoryDistribution>('/api/dashboard/inventory-distribution', filters)
  const products = useApi<TopProduct[]>('/api/dashboard/top-products', filters)
  const suppliers = useApi<SupplierScore[]>('/api/dashboard/supplier-performance', filters)
  const shipments = useApi<ShipmentAnalytics>('/api/dashboard/shipment-analytics', filters)

  return (
    <>
      <Async state={summary}>{(s) => (
        <div className="space-y-2">
          <KpiGrid>
            <KpiCard label="Total Products" value={num(s.total_products)} icon={Package} />
            <KpiCard label="Total Inventory Value" value={money(s.total_inventory_value)} icon={Boxes} hint="Current stock at list price" />
            <KpiCard label="Total Orders" value={num(s.total_orders)} icon={ShoppingCart} hint="Excludes cancelled" />
            <KpiCard label="Total Sales Revenue" value={money(s.total_revenue)} icon={DollarSign} />
            <KpiCard label="Active Suppliers" value={num(s.active_suppliers)} icon={Users} hint="With purchase orders in range" />
            <KpiCard label="Delayed Shipments" value={num(s.delayed_shipments)} icon={Truck} tone="bad"
              hint={`${num(s.delivered_late)} delivered late · ${num(s.overdue_open)} overdue`} />
            <KpiCard label="Low Stock Products" value={num(s.low_stock_products)} icon={AlertTriangle} tone="warn" hint="At or below reorder level somewhere" />
            <KpiCard label="On-Time Delivery" value={pct(s.on_time_delivery_pct)} icon={CircleCheck} tone="ok" hint="Received purchase orders" />
          </KpiGrid>
          <p className="text-xs text-muted">
            Data as of {s.as_of_date}. Inventory is a current snapshot (date filter not applied); purchase-order metrics have no warehouse dimension.
          </p>
        </div>
      )}</Async>

      <div className="grid gap-4 xl:grid-cols-2">
        <Async state={revenue}>{(data) => (
          <ChartCard title="Monthly revenue trend" data={data} columns={[['month', 'Month'], ['revenue', 'Revenue'], ['mom_change_pct', 'MoM %']]}>
            <TrendChart data={data} x="month" series={[{ key: 'revenue', label: 'Revenue' }]} format={moneyCompact} />
          </ChartCard>
        )}</Async>

        <Async state={inventory}>{(d) => (
          <ChartCard title="Inventory value by warehouse" data={d.by_warehouse}
            columns={[['warehouse_name', 'Warehouse'], ['stock_value', 'Value'], ['quantity', 'Units']]}>
            <BarsChart data={d.by_warehouse} x="warehouse_name" horizontal height={460}
              series={[{ key: 'stock_value', label: 'Stock value' }]} format={moneyCompact} />
          </ChartCard>
        )}</Async>

        <Async state={inventory}>{(d) => (
          <ChartCard title="Inventory distribution by category" subtitle="Stock value" data={d.by_category}
            columns={[['category', 'Category'], ['stock_value', 'Value'], ['value_share_pct', 'Share %']]}>
            <BarsChart data={d.by_category} x="category" horizontal series={[{ key: 'stock_value', label: 'Stock value' }]} format={moneyCompact} />
          </ChartCard>
        )}</Async>

        <Async state={products}>{(data) => (
          <ChartCard title="Top 10 selling products" subtitle="Units sold" data={data}
            columns={[['position', '#'], ['product_name', 'Product'], ['units', 'Units'], ['revenue', 'Revenue']]}>
            <BarsChart data={data} x="product_name" horizontal height={320} series={[{ key: 'units', label: 'Units' }]} />
          </ChartCard>
        )}</Async>

        <Async state={suppliers}>{(data) => (
          <ChartCard title="Supplier performance ranking" subtitle="Top 10 reliability scores (0–100)" data={data}
            columns={[['reliability_rank', 'Rank'], ['supplier_name', 'Supplier'], ['reliability_score', 'Score'], ['on_time_pct', 'On-time %']]}>
            <BarsChart data={data} x="supplier_name" horizontal height={320} series={[{ key: 'reliability_score', label: 'Reliability score' }]} />
          </ChartCard>
        )}</Async>

        <Async state={shipments}>{(d) => (
          <ChartCard title="Shipment delivery status" data={d.status_distribution} columns={[['status', 'Status'], ['shipments', 'Shipments']]}>
            <BarsChart data={d.status_distribution} x="status" horizontal colorBy={STATUS_COLORS} height={320}
              series={[{ key: 'shipments', label: 'Shipments' }]} />
          </ChartCard>
        )}</Async>

        <Async state={shipments}>{(d) => (
          <ChartCard title="Monthly shipment delay trend" subtitle="Share of delivered shipments that arrived late" data={d.monthly_delays}
            columns={[['month', 'Month'], ['late', 'Late'], ['delivered', 'Delivered'], ['late_pct', 'Late %']]}>
            <TrendChart data={d.monthly_delays} x="month" series={[{ key: 'late_pct', label: 'Late %' }]} format={(v) => `${v.toFixed(0)}%`} />
          </ChartCard>
        )}</Async>

        <Async state={inventory}>{(d) => (
          <ChartCard title="Inventory risk distribution" subtitle="Product–warehouse stock records" data={d.by_risk}
            columns={[['risk_level', 'Risk'], ['items', 'Records'], ['stock_value', 'Value']]}>
            <BarsChart data={d.by_risk} x="risk_level" colorBy={STATUS_COLORS} series={[{ key: 'items', label: 'Records' }]} />
          </ChartCard>
        )}</Async>
      </div>
    </>
  )
}
