export const num = (v: number | null | undefined) => (v == null ? '—' : v.toLocaleString('en-US', { maximumFractionDigits: 2 }))
export const compact = (v: number) => v.toLocaleString('en-US', { notation: 'compact', maximumFractionDigits: 1 })
export const money = (v: number | null | undefined) =>
  v == null ? '—' : v.toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })
export const moneyCompact = (v: number) =>
  v.toLocaleString('en-US', { style: 'currency', currency: 'USD', notation: 'compact', maximumFractionDigits: 1 })
export const pct = (v: number | null | undefined) => (v == null ? '—' : `${v.toFixed(1)}%`)
export const days = (v: number | null | undefined) => (v == null ? '—' : `${v.toFixed(1)} d`)
