import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'
import type { Filters } from '../types'

export const EMPTY_FILTERS: Filters = { start_date: '', end_date: '', warehouse_id: '', category: '', supplier_id: '' }

interface Ctx { filters: Filters; setFilters: (f: Filters) => void }
const FilterContext = createContext<Ctx>({ filters: EMPTY_FILTERS, setFilters: () => {} })

/** Global filters, shared by every page. */
export function FilterProvider({ children }: { children: ReactNode }) {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS)
  const value = useMemo(() => ({ filters, setFilters }), [filters])
  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>
}

export const useFilters = () => useContext(FilterContext)
/** Filters as a plain object ready to merge into API query parameters. */
export const useFilterParams = () => ({ ...useFilters().filters })
