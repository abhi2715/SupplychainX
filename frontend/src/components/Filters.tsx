import { RotateCcw } from 'lucide-react'
import { useApi } from '../hooks/useApi'
import { EMPTY_FILTERS, useFilters } from '../hooks/useFilters'
import type { Filters, FilterOptions } from '../types'

/** One row of global filters, above everything it scopes. */
export default function FilterBar() {
  const { filters, setFilters } = useFilters()
  const { data } = useApi<FilterOptions>('/api/dashboard/filters')
  const set = (key: keyof Filters, value: string) => setFilters({ ...filters, [key]: value })
  const dirty = Object.values(filters).some(Boolean)

  return (
    <div className="grid grid-cols-2 items-end gap-3 sm:flex sm:flex-wrap">
      {(['start_date', 'end_date'] as const).map((key) => (
        <label key={key} className="text-xs text-muted">
          {key === 'start_date' ? 'From' : 'To'}
          <input type="date" className="field mt-1 block w-full sm:w-auto" value={filters[key]}
            min={(key === 'end_date' && filters.start_date) || data?.min_date || undefined}
            max={(key === 'start_date' && filters.end_date) || data?.max_date || undefined}
            onChange={(e) => set(key, e.target.value)} />
        </label>
      ))}
      <Select label="Warehouse" value={filters.warehouse_id} onChange={(v) => set('warehouse_id', v)}
        options={data?.warehouses.map((w) => [String(w.id), w.name]) ?? []} />
      <Select label="Category" value={filters.category} onChange={(v) => set('category', v)}
        options={data?.categories.map((c) => [c, c]) ?? []} />
      <Select label="Supplier" value={filters.supplier_id} onChange={(v) => set('supplier_id', v)}
        options={data?.suppliers.map((s) => [String(s.id), s.name]) ?? []} />
      <button className="btn" disabled={!dirty} onClick={() => setFilters(EMPTY_FILTERS)}>
        <RotateCcw className="size-3.5" /> Reset
      </button>
    </div>
  )
}

export function Select({ label, value, onChange, options, all = 'All' }: {
  label?: string; value: string; onChange: (v: string) => void; options: string[][]; all?: string
}) {
  const select = (
    <select className={`field ${label ? 'mt-1 block w-full sm:w-44' : ''}`} value={value} aria-label={label ?? all}
      onChange={(e) => onChange(e.target.value)}>
      <option value="">{all}</option>
      {options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
    </select>
  )
  return label ? <label className="text-xs text-muted">{label}{select}</label> : select
}

export function SearchBox({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder: string }) {
  return <input type="search" className="field w-56" value={value} placeholder={placeholder} aria-label={placeholder}
    maxLength={100} onChange={(e) => onChange(e.target.value)} />
}
