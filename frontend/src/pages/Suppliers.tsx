import { CircleCheck, Clock, FileText, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { BarsChart, ChartCard } from '../components/Charts'
import DataTable, { Pagination, TableCard } from '../components/DataTable'
import { SearchBox } from '../components/Filters'
import { days, num, pct } from '../components/format'
import KpiCard, { KpiGrid } from '../components/KpiCard'
import { Async } from '../components/States'
import StatusBadge from '../components/StatusBadge'
import { useApi } from '../hooks/useApi'
import { useDebounced } from '../hooks/useDebounced'
import { useFilterParams } from '../hooks/useFilters'
import type { SupplierPerformance } from '../types'

const PAGE_SIZE = 15

export default function Suppliers() {
  const filters = useFilterParams()
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('best')
  const [page, setPage] = useState(1)
  const query = useDebounced(search)
  useEffect(() => setPage(1), [query, sort, JSON.stringify(filters)])
  const state = useApi<SupplierPerformance>('/api/suppliers/performance', { ...filters, search: query, sort, page, page_size: PAGE_SIZE })

  return (
    <Async state={state}>{(d) => (
      <div className="space-y-4">
        <KpiGrid>
          <KpiCard label="Total Suppliers" value={num(d.summary.total_suppliers)} icon={Users} hint={`${d.summary.active_suppliers} active in range`} />
          <KpiCard label="Total Purchase Orders" value={num(d.summary.total_purchase_orders)} icon={FileText}
            hint={`${num(d.summary.received_orders)} received · ${num(d.summary.pending_orders)} pending`} />
          <KpiCard label="On-Time Delivery" value={pct(d.summary.on_time_pct)} icon={CircleCheck} tone="ok" hint="Received orders only" />
          <KpiCard label="Average Delay" value={days(d.summary.avg_delay_days)} icon={Clock} tone="warn" hint="Across late deliveries" />
        </KpiGrid>
        <div className="grid gap-4 xl:grid-cols-2">
          <ChartCard title="Most reliable suppliers" subtitle="Reliability score (0–100)" data={d.ranking}
            columns={[['supplier_name', 'Supplier'], ['reliability_score', 'Score'], ['on_time_pct', 'On-time %']]}>
            <BarsChart data={d.ranking} x="supplier_name" horizontal height={320} series={[{ key: 'reliability_score', label: 'Score' }]} />
          </ChartCard>
          <ChartCard title="On-time delivery by supplier location" data={d.by_location}
            columns={[['location', 'Location'], ['suppliers', 'Suppliers'], ['on_time_pct', 'On-time %'], ['avg_delay_days', 'Avg delay']]}>
            <BarsChart data={d.by_location} x="location" horizontal height={320} format={(v) => `${v.toFixed(0)}%`}
              series={[{ key: 'on_time_pct', label: 'On-time %' }]} />
          </ChartCard>
        </div>
        <TableCard title="Supplier performance ranking"
          subtitle="Score = 0.7 × on-time % + 0.3 × max(0, 100 − 10 × average days late). Repeated = 3+ late orders."
          actions={<>
            <SearchBox value={search} onChange={setSearch} placeholder="Search supplier…" />
            <select className="field" value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort by">
              <option value="best">Most reliable</option><option value="worst">Least reliable</option>
              <option value="late">Most late orders</option><option value="delay">Longest delays</option><option value="name">Name</option>
            </select>
          </>}>
          <DataTable rows={d.table.items} rowKey={(r) => r.supplier_id} columns={[
            { header: 'Rank', align: 'right', render: (r) => r.reliability_rank ?? '—' },
            { header: 'Supplier', render: (r) => r.supplier_name },
            { header: 'Location', render: (r) => r.location },
            { header: 'Orders', align: 'right', render: (r) => r.total_orders },
            { header: 'Late', align: 'right', render: (r) => r.late_orders },
            { header: 'On-time', align: 'right', render: (r) => pct(r.on_time_pct) },
            { header: 'Avg delay', align: 'right', render: (r) => days(r.avg_delay_days) },
            { header: 'Score', align: 'right', render: (r) => num(r.reliability_score) },
            { header: 'Rating', render: (r) => <StatusBadge value={r.rating} /> },
            { header: 'Pattern', render: (r) => (r.repeated_late ? 'Repeated late' : '—') },
          ]} />
          <Pagination page={page} pageSize={PAGE_SIZE} total={d.table.total} onChange={setPage} />
        </TableCard>
      </div>
    )}</Async>
  )
}
