import { Menu } from 'lucide-react'
import { useLocation } from 'react-router-dom'
import FilterBar from './Filters'
import { NAV } from './Sidebar'

export default function Header({ onMenu }: { onMenu: () => void }) {
  const { pathname } = useLocation()
  const title = NAV.find((n) => n.to === pathname)?.title ?? 'SupplyChainX'
  return (
    <header className="space-y-3 border-b border-line px-4 py-4 lg:px-8">
      <div className="flex items-center gap-3">
        <button className="btn lg:hidden" onClick={onMenu} aria-label="Open navigation"><Menu className="size-4" /></button>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
      </div>
      <FilterBar />
    </header>
  )
}
