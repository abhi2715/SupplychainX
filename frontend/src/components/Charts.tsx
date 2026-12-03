import { Table2 } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import {
  Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import DataTable from './DataTable'
import { compact, num } from './format'
import { Empty } from './States'

// Categorical order validated for colour-blind safety against the card surface.
export const SERIES = ['#3B82F6', '#D97706', '#0D9488']
export const STATUS_COLORS: Record<string, string> = {
  HIGH: '#EF4444', MEDIUM: '#F59E0B', LOW: '#22C55E',
  'Delivered on time': '#22C55E', 'Delivered late': '#F59E0B', Overdue: '#EF4444',
  'In Transit': '#3B82F6', Pending: '#94A3B8',
}

type Row = Record<string, string | number | null | undefined>
export interface Series { key: string; label: string; color?: string; dashed?: boolean }

const axis = { stroke: '#94A3B8', fontSize: 11, tickLine: false, axisLine: false } as const
const tooltip = {
  contentStyle: { background: '#111C2E', border: '1px solid #263652', borderRadius: 8, fontSize: 12 },
  labelStyle: { color: '#F1F5F9' }, itemStyle: { color: '#F1F5F9' }, cursor: { fill: '#ffffff0d', stroke: '#263652' },
}
const legend = <Legend iconSize={10} itemSorter={null} wrapperStyle={{ fontSize: 12 }}
  formatter={(value: string) => <span style={{ color: '#94A3B8' }}>{value}</span>} />

/** Card around a chart with a built-in "view as table" toggle. */
export function ChartCard({ title, subtitle, data, columns, children, className = '' }: {
  title: string; subtitle?: string; data: object[]; columns: [key: string, header: string][]
  children: ReactNode; className?: string
}) {
  const [table, setTable] = useState(false)
  return (
    <section className={`card min-w-0 p-4 ${className}`}>
      <header className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold">{title}</h2>
          {subtitle && <p className="text-xs text-muted">{subtitle}</p>}
        </div>
        <button className="btn h-7 px-2" aria-pressed={table} title={table ? 'Show chart' : 'Show data table'}
          aria-label={table ? 'Show chart' : 'Show data table'} onClick={() => setTable(!table)}>
          <Table2 className="size-3.5" />
        </button>
      </header>
      {!data.length ? <Empty /> : table ? (
        <div className="max-h-72 overflow-auto">
          <DataTable rows={data as Row[]} rowKey={(_, i) => i}
            columns={columns.map(([key, header]) => ({
              header, render: (r: Row) => (typeof r[key] === 'number' ? num(r[key] as number) : r[key] ?? '—'),
            }))} />
        </div>
      ) : children}
    </section>
  )
}

/** Line chart; also used for actual / moving average / forecast overlays. */
export function TrendChart({ data, x, series, format = compact, height = 280 }: {
  data: object[]; x: string; series: Series[]; format?: (v: number) => string; height?: number
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#263652" vertical={false} />
        <XAxis dataKey={x} {...axis} minTickGap={24} />
        <YAxis {...axis} tickFormatter={format} width={56} />
        <Tooltip {...tooltip} formatter={(v) => format(Number(v))} />
        {series.length > 1 && legend}
        {series.map((s, i) => (
          <Line key={s.key} dataKey={s.key} name={s.label} stroke={s.color ?? SERIES[i]} strokeWidth={2}
            strokeDasharray={s.dashed ? '6 4' : undefined} dot={data.length <= 24 ? { r: 3 } : false}
            activeDot={{ r: 5 }} connectNulls isAnimationActive={false} />
        ))}
      </ComposedChart>
    </ResponsiveContainer>
  )
}

/** Bar chart. `horizontal` draws category names on the y axis (rankings). */
export function BarsChart({ data, x, series, horizontal, stacked, format = compact, height = 280, colorBy }: {
  data: object[]; x: string; series: Series[]; horizontal?: boolean; stacked?: boolean
  format?: (v: number) => string; height?: number; colorBy?: Record<string, string>
}) {
  const category = { dataKey: x, type: 'category' as const, ...axis }
  const value = { type: 'number' as const, tickFormatter: format, ...axis }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout={horizontal ? 'vertical' : 'horizontal'} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#263652" horizontal={!horizontal} vertical={!!horizontal} />
        {horizontal ? <XAxis {...value} /> : <XAxis {...category} minTickGap={4} />}
        {horizontal ? <YAxis {...category} width={150} interval={0} /> : <YAxis {...value} width={56} />}
        <Tooltip {...tooltip} formatter={(v) => format(Number(v))} />
        {series.length > 1 && legend}
        {series.map((s, i) => (
          <Bar key={s.key} dataKey={s.key} name={s.label} fill={s.color ?? SERIES[i]} maxBarSize={28}
            stackId={stacked ? 'stack' : undefined} stroke="#172438" strokeWidth={stacked ? 2 : 0}
            radius={stacked ? 0 : horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]} isAnimationActive={false}>
            {colorBy && data.map((row, j) => <Cell key={j} fill={colorBy[String((row as Row)[x])] ?? SERIES[0]} />)}
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}
