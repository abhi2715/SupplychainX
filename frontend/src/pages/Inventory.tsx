import { AlertTriangle, Boxes, DollarSign, PackagePlus } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { BarsChart, ChartCard, STATUS_COLORS } from '../components/Charts'
import DataTable, { Pagination, TableCard } from '../components/DataTable'
import { SearchBox, Select } from '../components/Filters'
import { money, moneyCompact, num } from '../components/format'
import KpiCard, { KpiGrid } from '../components/KpiCard'
import { Async, ErrorMessage } from '../components/States'
import StatusBadge from '../components/StatusBadge'
import { useApi } from '../hooks/useApi'
import { useDebounced } from '../hooks/useDebounced'
import { useFilterParams } from '../hooks/useFilters'
import { updateInventory } from '../services/api'
import type { FilterOptions, InventoryDistribution, InventoryItem, InventorySummary, Movement, Page } from '../types'

const PAGE_SIZE = 15

export default function Inventory() {
  const filters = useFilterParams()
  const [search, setSearch] = useState('')
  const [view, setView] = useState('')
  const [sort, setSort] = useState('risk')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<InventoryItem | null>(null)
  const query = useDebounced(search)
  useEffect(() => setPage(1), [query, view, sort, JSON.stringify(filters)])

  const risks = useApi<{ summary: InventorySummary }>('/api/inventory/risks', { ...filters, page_size: 1 })
  const dist = useApi<InventoryDistribution>('/api/dashboard/inventory-distribution', filters)
  const table = useApi<Page<InventoryItem>>('/api/inventory', {
    ...filters, search: query, sort, page, page_size: PAGE_SIZE,
    risk_level: view === 'OVER' ? '' : view, overstock_only: view === 'OVER' || '',
  })
  const movements = useApi<Movement[]>('/api/inventory/movements', { limit: 8 })
  const refresh = () => { risks.reload(); dist.reload(); table.reload(); movements.reload() }

  return (
    <>
      <Async state={risks}>{({ summary: s }) => (
        <KpiGrid>
          <KpiCard label="Total Inventory Quantity" value={num(s.total_quantity)} icon={Boxes} hint={`${num(s.stock_records)} stock records`} />
          <KpiCard label="Total Inventory Value" value={money(s.total_value)} icon={DollarSign} hint="At list price" />
          <KpiCard label="High Stockout Risk" value={num(s.high_risk)} icon={AlertTriangle} tone="bad" hint={`${num(s.medium_risk)} medium · ${num(s.low_risk)} low`} />
          <KpiCard label="Overstocked Records" value={num(s.overstocked)} icon={PackagePlus} tone="warn" hint="Above the overstock threshold" />
        </KpiGrid>
      )}</Async>

      <Async state={dist}>{(d) => (
        <div className="grid gap-4 xl:grid-cols-3">
          <ChartCard title="Stock units by warehouse" data={d.by_warehouse} className="xl:col-span-2"
            columns={[['warehouse_name', 'Warehouse'], ['quantity', 'Units'], ['high_risk_items', 'High-risk'], ['utilisation_pct', 'Capacity used %']]}>
            <BarsChart data={d.by_warehouse} x="warehouse_name" horizontal height={460} series={[{ key: 'quantity', label: 'Units' }]} />
          </ChartCard>
          <div className="space-y-4">
            <ChartCard title="Value by category" data={d.by_category} columns={[['category', 'Category'], ['stock_value', 'Value']]}>
              <BarsChart data={d.by_category} x="category" horizontal height={210} format={moneyCompact} series={[{ key: 'stock_value', label: 'Value' }]} />
            </ChartCard>
            <ChartCard title="Stockout risk levels" data={d.by_risk} columns={[['risk_level', 'Risk'], ['items', 'Records']]}>
              <BarsChart data={d.by_risk} x="risk_level" colorBy={STATUS_COLORS} height={160} series={[{ key: 'items', label: 'Records' }]} />
            </ChartCard>
          </div>
        </div>
      )}</Async>

      <TableCard title="Stock levels" subtitle="HIGH: at or below reorder level · MEDIUM: up to 1.5× · LOW: above"
        actions={<>
          <SearchBox value={search} onChange={setSearch} placeholder="Search product…" />
          <Select value={view} onChange={setView} all="All stock"
            options={[['HIGH', 'High risk'], ['MEDIUM', 'Medium risk'], ['LOW', 'Low risk'], ['OVER', 'Overstocked']]} />
          <select className="field" value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort by">
            <option value="risk">Most urgent</option><option value="value">Highest value</option>
            <option value="quantity">Highest quantity</option><option value="product">Product name</option>
          </select>
        </>}>
        <Async state={table}>{(t) => (
          <>
            <DataTable rows={t.items} rowKey={(r) => r.inventory_id} columns={[
              { header: 'Product', render: (r) => r.product_name },
              { header: 'Category', render: (r) => r.category },
              { header: 'Warehouse', render: (r) => r.warehouse_name },
              { header: 'Qty', align: 'right', render: (r) => num(r.quantity) },
              { header: 'Reorder', align: 'right', render: (r) => num(r.reorder_level) },
              { header: 'Value', align: 'right', render: (r) => money(r.stock_value) },
              { header: 'Risk', render: (r) => <span className="flex gap-1"><StatusBadge value={r.risk_level} />{r.is_overstock && <StatusBadge value="Overstock" />}</span> },
              { header: '', render: (r) => <button className="btn h-7" onClick={() => setSelected(r)}>Adjust</button> },
            ]} />
            <Pagination page={page} pageSize={PAGE_SIZE} total={t.total} onChange={setPage} />
          </>
        )}</Async>
      </TableCard>

      {selected && <AdjustStock key={selected.inventory_id} item={selected} onDone={refresh} onClose={() => setSelected(null)} />}

      <TableCard title="Recent stock movements" subtitle="Written by a database trigger on every quantity change">
        <Async state={movements}>{(rows) => (
          <DataTable rows={rows} rowKey={(r) => r.movement_id} columns={[
            { header: 'When', render: (r) => new Date(r.changed_at).toLocaleString() },
            { header: 'Product', render: (r) => r.product_name },
            { header: 'Warehouse', render: (r) => r.warehouse_name },
            { header: 'Before', align: 'right', render: (r) => num(r.old_quantity) },
            { header: 'After', align: 'right', render: (r) => num(r.new_quantity) },
            { header: 'Change', align: 'right', render: (r) => (r.change > 0 ? `+${r.change}` : r.change) },
            { header: 'Reason', render: (r) => r.reason ?? '—' },
          ]} />
        )}</Async>
      </TableCard>
    </>
  )
}

function AdjustStock({ item, onDone, onClose }: { item: InventoryItem; onDone: () => void; onClose: () => void }) {
  const options = useApi<FilterOptions>('/api/dashboard/filters')
  const [change, setChange] = useState('')
  const [reason, setReason] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState('')
  const [error, setError] = useState('')

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true); setError(''); setResult('')
    try {
      const { updated } = await updateInventory({
        changes: [{ product_id: item.product_id, warehouse_id: item.warehouse_id, quantity_change: Number(change) }],
        reason: reason || undefined,
      }, apiKey)
      setResult(`Stock updated: ${updated[0].previous_quantity} → ${updated[0].new_quantity} (${updated[0].risk_level} risk)`)
      setChange('')
      onDone()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/60 p-4" onClick={onClose}>
      <form className="card w-full max-w-md space-y-3 p-5" onSubmit={submit} onClick={(e) => e.stopPropagation()}
        role="dialog" aria-label="Adjust stock">
        <h2 className="font-semibold">Adjust stock</h2>
        <p className="text-sm text-muted">{item.product_name} · {item.warehouse_name}</p>
        <input className="field w-full" type="number" step="1" required autoFocus value={change}
          onChange={(e) => setChange(e.target.value)} placeholder="Quantity change, e.g. 50 or -10" aria-label="Quantity change" />
        <input className="field w-full" value={reason} maxLength={200} onChange={(e) => setReason(e.target.value)}
          placeholder="Reason (optional)" aria-label="Reason" />
        {options.data?.writes_require_key && (
          <input className="field w-full" type="password" required value={apiKey} onChange={(e) => setApiKey(e.target.value)}
            placeholder="API key (required on this server)" aria-label="API key" />
        )}
        {error && <ErrorMessage message={error} />}
        {result && <p className="text-sm text-ok" role="status">{result}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn" onClick={onClose}>Close</button>
          <button className="btn border-primary bg-primary text-white" disabled={busy || !Number(change)}>
            {busy ? 'Saving…' : 'Apply change'}
          </button>
        </div>
      </form>
    </div>
  )
}
