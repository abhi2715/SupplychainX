import { DollarSign, Package, ShoppingCart, TrendingUp } from 'lucide-react'
import { useMemo, useState } from 'react'
import { BarsChart, ChartCard, SERIES, TrendChart } from '../components/Charts'
import DataTable, { TableCard } from '../components/DataTable'
import { SearchBox } from '../components/Filters'
import { money, moneyCompact, num, pct } from '../components/format'
import KpiCard, { KpiGrid } from '../components/KpiCard'
import { Async } from '../components/States'
import { useApi } from '../hooks/useApi'
import { useDebounced } from '../hooks/useDebounced'
import { useFilterParams } from '../hooks/useFilters'
import type { DemandAnalytics, Page, Product, SalesAnalytics } from '../types'

export default function Demand() {
  const filters = useFilterParams()
  const [selected, setSelected] = useState<Product[]>([])
  const [search, setSearch] = useState('')
  const query = useDebounced(search)
  const sales = useApi<SalesAnalytics>('/api/analytics/sales', filters)
  // The first selected product drives the daily chart; all selected ones are compared monthly.
  const demand = useApi<DemandAnalytics>('/api/analytics/demand', {
    ...filters, product_id: selected.length === 1 ? selected[0].product_id : '',
    compare: selected.map((p) => p.product_id),
  })
  const matches = useApi<Page<Product>>('/api/products', { search: query, page_size: 6 })

  return (
    <>
      <Async state={sales}>{(d) => (
        <div className="space-y-4">
          <KpiGrid>
            <KpiCard label="Total Orders" value={num(d.summary.total_orders)} icon={ShoppingCart} />
            <KpiCard label="Total Units Sold" value={num(d.summary.units_sold)} icon={Package} />
            <KpiCard label="Total Sales Revenue" value={money(d.summary.revenue)} icon={DollarSign} />
            <KpiCard label="Latest Month-over-Month" value={pct(d.monthly.at(-1)?.mom_change_pct)} icon={TrendingUp}
              hint={d.monthly.at(-1) ? `Revenue change in ${d.monthly.at(-1)!.month}` : undefined} />
          </KpiGrid>
          <div className="grid gap-4 xl:grid-cols-2">
            <ChartCard title="Monthly sales trend" data={d.monthly}
              columns={[['month', 'Month'], ['revenue', 'Revenue'], ['mom_change_pct', 'MoM %'], ['cumulative_revenue', 'Cumulative']]}>
              <TrendChart data={d.monthly} x="month" format={moneyCompact} series={[{ key: 'revenue', label: 'Revenue' }]} />
            </ChartCard>
            <ChartCard title="Sales by category" data={d.by_category} columns={[['category', 'Category'], ['units', 'Units'], ['revenue', 'Revenue']]}>
              <BarsChart data={d.by_category} x="category" horizontal format={moneyCompact} series={[{ key: 'revenue', label: 'Revenue' }]} />
            </ChartCard>
          </div>
          <TableCard title="Top-selling products" subtitle="Ranked by units with RANK / DENSE_RANK window functions">
            <DataTable rows={d.top_products} rowKey={(r) => r.product_id} columns={[
              { header: 'Rank', align: 'right', render: (r) => r.units_rank },
              { header: 'Product', render: (r) => r.product_name },
              { header: 'Category', render: (r) => r.category },
              { header: 'Rank in category', align: 'right', render: (r) => r.category_rank },
              { header: 'Units', align: 'right', render: (r) => num(r.units) },
              { header: 'Revenue', align: 'right', render: (r) => money(r.revenue) },
            ]} />
          </TableCard>
        </div>
      )}</Async>

      <TableCard title="Compare products" subtitle="Pick up to three. With exactly one selected, the daily chart and forecast show that product."
        actions={<SearchBox value={search} onChange={setSearch} placeholder="Find a product…" />}>
        <div className="flex flex-wrap gap-2 p-4">
          {selected.map((p) => (
            <button key={p.product_id} className="btn border-primary bg-primary/15"
              onClick={() => setSelected(selected.filter((s) => s.product_id !== p.product_id))}>{p.product_name} ✕</button>
          ))}
          {selected.length < 3 && matches.data?.items
            .filter((p) => !selected.some((s) => s.product_id === p.product_id))
            .map((p) => <button key={p.product_id} className="btn text-muted" onClick={() => setSelected([...selected, p])}>+ {p.product_name}</button>)}
        </div>
      </TableCard>

      <Async state={demand}>{(d) => <DemandCharts data={d} selected={selected} />}</Async>
    </>
  )
}

function DemandCharts({ data, selected }: { data: DemandAnalytics; selected: Product[] }) {
  // Actuals and forecast are separate series so they can never be confused.
  const series = useMemo(() => [
    ...data.daily.slice(-90).map((r) => ({ date: r.date, actual: r.units, average: r.moving_avg, forecast: null as number | null })),
    ...data.forecast.forecast.map((r) => ({ date: r.date, actual: null, average: null, forecast: r.units })),
  ], [data])

  const comparison = useMemo(() => {
    const months = new Map<string, Record<string, string | number>>()
    for (const r of data.comparison) {
      const row = months.get(r.month) ?? { month: r.month }
      row[`p${r.product_id}`] = r.units
      months.set(r.month, row)
    }
    return [...months.values()]
  }, [data])

  const scope = selected.length === 1 ? selected[0].product_name : 'All products matching the filters'
  const { daily_forecast: level, mae } = data.forecast

  return (
    <div className="space-y-4">
      <ChartCard title="Daily demand, 7-day moving average and forecast" data={series}
        subtitle={`${scope} · last 90 days of actuals, then forecast (dashed)`}
        columns={[['date', 'Date'], ['actual', 'Actual units'], ['average', '7-day average'], ['forecast', 'Forecast']]}>
        <TrendChart data={series} x="date" height={320} series={[
          { key: 'actual', label: 'Actual units', color: SERIES[0] },
          { key: 'average', label: '7-day moving average', color: SERIES[1] },
          { key: 'forecast', label: 'Forecast', color: SERIES[2], dashed: true }]} />
        <p className="mt-2 text-xs text-muted">
          Forecast: {level == null ? 'needs at least 7 days of history.' : `${num(level)} units/day (mean of the last 7 actual days, held flat).`}
          {mae != null && ` Back-tested one-day-ahead mean absolute error: ${num(mae)} units.`} A simple baseline, not a machine-learning model.
        </p>
      </ChartCard>

      {selected.length > 0 && (
        <ChartCard title="Product demand comparison" subtitle="Units per month" data={comparison}
          columns={[['month', 'Month'], ...selected.map((p) => [`p${p.product_id}`, p.product_name] as [string, string])]}>
          <TrendChart data={comparison} x="month" series={selected.map((p, i) => ({ key: `p${p.product_id}`, label: p.product_name, color: SERIES[i] }))} />
        </ChartCard>
      )}

      <TableCard title="Fastest growing demand" subtitle="Last 30 days vs the previous 30 days (minimum base: 10 units)">
        <DataTable rows={data.growth} rowKey={(r) => r.product_id} columns={[
          { header: 'Product', render: (r) => r.product_name },
          { header: 'Category', render: (r) => r.category },
          { header: 'Previous 30 d', align: 'right', render: (r) => num(r.previous_units) },
          { header: 'Last 30 d', align: 'right', render: (r) => num(r.recent_units) },
          { header: 'Growth', align: 'right', render: (r) => pct(r.growth_pct) },
          { header: 'On hand', align: 'right', render: (r) => num(r.on_hand) },
          { header: 'Days of cover', align: 'right', render: (r) => num(r.days_of_cover) },
        ]} />
      </TableCard>
    </div>
  )
}
