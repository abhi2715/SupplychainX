import { CircleCheck, Clock, Hourglass, Timer, Truck, TriangleAlert } from 'lucide-react'
import { useEffect, useState } from 'react'
import { BarsChart, ChartCard, STATUS_COLORS, TrendChart } from '../components/Charts'
import DataTable, { Pagination, TableCard } from '../components/DataTable'
import { SearchBox, Select } from '../components/Filters'
import { days, num, pct } from '../components/format'
import KpiCard from '../components/KpiCard'
import { Async } from '../components/States'
import StatusBadge from '../components/StatusBadge'
import { useApi } from '../hooks/useApi'
import { useDebounced } from '../hooks/useDebounced'
import { useFilterParams } from '../hooks/useFilters'
import type { Page, Shipment, ShipmentAnalytics } from '../types'

const PAGE_SIZE = 15

export default function Shipments() {
  const filters = useFilterParams()
  const [status, setStatus] = useState('')
  const [delayedOnly, setDelayedOnly] = useState(false)
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const query = useDebounced(search)
  useEffect(() => setPage(1), [status, delayedOnly, query, JSON.stringify(filters)])

  const analytics = useApi<ShipmentAnalytics>('/api/dashboard/shipment-analytics', filters)
  const table = useApi<Page<Shipment>>(delayedOnly ? '/api/shipments/delayed' : '/api/shipments',
    { ...filters, status, search: query, page, page_size: PAGE_SIZE })

  return (
    <>
      <p className="text-xs text-muted">The date range filters shipments by expected delivery date.</p>
      <Async state={analytics}>{(d) => {
        const s = d.summary
        return (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <KpiCard label="Total Shipments" value={num(s.total_shipments)} icon={Truck} />
              <KpiCard label="Delivered" value={num(s.delivered)} icon={CircleCheck} tone="ok" hint={`${pct(s.on_time_pct)} on time`} />
              <KpiCard label="Not yet delivered" value={num(s.in_transit + s.pending)} icon={Hourglass} tone="warn"
                hint={`${num(s.in_transit)} in transit · ${num(s.pending)} pending`} />
              <KpiCard label="Delayed Shipments" value={num(s.delayed)} icon={TriangleAlert} tone="bad"
                hint={`${num(s.delivered_late)} delivered late · ${num(s.overdue_open)} overdue`} />
              <KpiCard label="Average Delivery Time" value={days(s.avg_delivery_days)} icon={Timer} hint="Shipped → delivered" />
              <KpiCard label="Average Delay" value={days(s.avg_delay_days)} icon={Clock} tone="warn" hint="Late deliveries: actual − expected" />
            </div>
            <div className="grid gap-4 xl:grid-cols-2">
              <ChartCard title="Shipment status distribution" data={d.status_distribution} columns={[['status', 'Status'], ['shipments', 'Shipments']]}>
                <BarsChart data={d.status_distribution} x="status" horizontal colorBy={STATUS_COLORS} series={[{ key: 'shipments', label: 'Shipments' }]} />
              </ChartCard>
              <ChartCard title="Monthly delay trend" subtitle="% of delivered shipments that were late" data={d.monthly_delays}
                columns={[['month', 'Month'], ['late_pct', 'Late %'], ['late_pct_change', 'Change (pts)'], ['avg_delay_days', 'Avg delay']]}>
                <TrendChart data={d.monthly_delays} x="month" format={(v) => `${v.toFixed(0)}%`} series={[{ key: 'late_pct', label: 'Late %' }]} />
              </ChartCard>
              <ChartCard title="Delayed shipments by warehouse" data={d.by_warehouse}
                columns={[['warehouse_name', 'Warehouse'], ['delivered_late', 'Delivered late'], ['overdue_open', 'Overdue'], ['delayed_pct', 'Delayed %']]}>
                <BarsChart data={d.by_warehouse} x="warehouse_name" horizontal stacked height={460} series={[
                  { key: 'delivered_late', label: 'Delivered late', color: STATUS_COLORS['Delivered late'] },
                  { key: 'overdue_open', label: 'Overdue', color: STATUS_COLORS.Overdue }]} />
              </ChartCard>
              <ChartCard title="Delayed shipments by expected date" data={d.by_date}
                columns={[['date', 'Date'], ['delivered_late', 'Delivered late'], ['overdue_open', 'Overdue']]}>
                <TrendChart data={d.by_date} x="date" height={460} series={[
                  { key: 'delivered_late', label: 'Delivered late', color: STATUS_COLORS['Delivered late'] },
                  { key: 'overdue_open', label: 'Overdue', color: STATUS_COLORS.Overdue }]} />
              </ChartCard>
            </div>
          </div>
        )
      }}</Async>

      <TableCard title="Shipment tracking" actions={<>
        <SearchBox value={search} onChange={setSearch} placeholder="Customer, shipment or order #" />
        <Select value={status} onChange={setStatus} all="All statuses"
          options={['Pending', 'In Transit', 'Delivered'].map((v) => [v, v])} />
        <label className="flex items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={delayedOnly} onChange={(e) => setDelayedOnly(e.target.checked)} /> Delayed only
        </label>
      </>}>
        <Async state={table}>{(t) => (
          <>
            <DataTable rows={t.items} rowKey={(r) => r.shipment_id} columns={[
              { header: 'Shipment', render: (r) => `#${r.shipment_id}` },
              { header: 'Order', render: (r) => `#${r.order_id}` },
              { header: 'Customer', render: (r) => r.customer_name },
              { header: 'Warehouse', render: (r) => r.warehouse_name },
              { header: 'Shipped', render: (r) => r.shipped_date ?? '—' },
              { header: 'Expected', render: (r) => r.expected_delivery },
              { header: 'Delivered', render: (r) => r.actual_delivery ?? '—' },
              { header: 'Status', render: (r) => <StatusBadge value={r.status} /> },
              { header: 'Delay', render: (r) => r.is_overdue
                ? <StatusBadge value="Overdue" label={`Overdue ${r.days_overdue} d`} />
                : r.is_late ? <StatusBadge value="Delivered late" label={`Late ${r.delay_days} d`} /> : '—' },
            ]} />
            <Pagination page={page} pageSize={PAGE_SIZE} total={t.total} onChange={setPage} />
          </>
        )}</Async>
      </TableCard>
    </>
  )
}
