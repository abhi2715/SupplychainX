import { Clock, PackageMinus, PackagePlus, TrendingUp, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { BarsChart, ChartCard, STATUS_COLORS } from '../components/Charts'
import DataTable, { Pagination, TableCard } from '../components/DataTable'
import { SearchBox, Select } from '../components/Filters'
import { num } from '../components/format'
import { Async } from '../components/States'
import StatusBadge from '../components/StatusBadge'
import { useApi } from '../hooks/useApi'
import { useDebounced } from '../hooks/useDebounced'
import { useFilterParams } from '../hooks/useFilters'
import type { RiskReport } from '../types'

const PAGE_SIZE = 15
const TYPES = {
  Stockout: { icon: PackageMinus, rule: 'Stock at or below reorder level' },
  Overstock: { icon: PackagePlus, rule: 'Stock above the configured multiple of reorder level' },
  Supplier: { icon: Users, rule: 'On-time delivery below the threshold' },
  Shipment: { icon: Clock, rule: 'Past expected date and not delivered' },
  Demand: { icon: TrendingUp, rule: 'Rising demand, under 30 days of cover' },
}

export default function Risks() {
  const filters = useFilterParams()
  const [type, setType] = useState('')
  const [severity, setSeverity] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const query = useDebounced(search)
  useEffect(() => setPage(1), [type, severity, query, JSON.stringify(filters)])
  const state = useApi<RiskReport>('/api/analytics/risk', { ...filters, risk_type: type, severity, search: query, page, page_size: PAGE_SIZE })

  return (
    <Async state={state}>{(d) => (
      <div className="space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
          {d.summary.map((s) => {
            const { icon: Icon, rule } = TYPES[s.risk_type as keyof typeof TYPES]
            return (
              <button key={s.risk_type} aria-pressed={type === s.risk_type}
                className={`card cursor-pointer p-4 text-left hover:border-primary ${type === s.risk_type ? 'border-primary' : ''}`}
                onClick={() => setType(type === s.risk_type ? '' : s.risk_type)}>
                <span className="flex items-center gap-2 text-xs font-medium text-muted"><Icon className="size-4" />{s.risk_type} risk</span>
                <span className="mt-2 block text-2xl font-semibold">{num(s.high + s.medium + s.low)}</span>
                <span className="mt-1 block text-xs text-bad">{s.high} high</span>
                <span className="block text-xs text-muted">{s.medium} medium · {s.low} low</span>
                <span className="mt-2 block text-xs text-muted">{rule}</span>
              </button>
            )
          })}
        </div>
        <ChartCard title="Alerts by type and severity" data={d.summary}
          columns={[['risk_type', 'Type'], ['high', 'High'], ['medium', 'Medium'], ['low', 'Low']]}>
          <BarsChart data={d.summary} x="risk_type" stacked height={240} series={[
            { key: 'high', label: 'High', color: STATUS_COLORS.HIGH },
            { key: 'medium', label: 'Medium', color: STATUS_COLORS.MEDIUM },
            { key: 'low', label: 'Low', color: STATUS_COLORS.LOW }]} />
        </ChartCard>
        <TableCard title="Risk alerts" subtitle="Score 0–100 from documented rules: ≥70 HIGH, ≥45 MEDIUM, otherwise LOW"
          actions={<>
            <SearchBox value={search} onChange={setSearch} placeholder="Search item…" />
            <Select value={type} onChange={setType} all="All types" options={Object.keys(TYPES).map((v) => [v, v])} />
            <Select value={severity} onChange={setSeverity} all="All severities" options={['HIGH', 'MEDIUM', 'LOW'].map((v) => [v, v])} />
          </>}>
          <DataTable rows={d.items} rowKey={(r) => `${r.risk_type}-${r.entity_id}`} columns={[
            { header: 'Type', render: (r) => r.risk_type },
            { header: 'Related item', render: (r) => r.entity },
            { header: 'Severity', render: (r) => <StatusBadge value={r.severity} /> },
            { header: 'Score', align: 'right', render: (r) => r.score.toFixed(0) },
            { header: 'Reason', render: (r) => r.reason },
            { header: 'Suggested action', render: (r) => r.action },
          ]} />
          <Pagination page={page} pageSize={PAGE_SIZE} total={d.total} onChange={setPage} />
        </TableCard>
      </div>
    )}</Async>
  )
}
