import { Activity, Boxes, LayoutDashboard, Link2, ShieldAlert, TrendingUp, Truck, Users } from 'lucide-react'
import { NavLink } from 'react-router-dom'

export const NAV = [
  { to: '/', label: 'Overview', title: 'Overview Dashboard', icon: LayoutDashboard },
  { to: '/inventory', label: 'Inventory', title: 'Inventory Intelligence', icon: Boxes },
  { to: '/suppliers', label: 'Suppliers', title: 'Supplier Analytics', icon: Users },
  { to: '/shipments', label: 'Shipments', title: 'Shipment Analytics', icon: Truck },
  { to: '/demand', label: 'Demand Analytics', title: 'Demand & Sales Analytics', icon: TrendingUp },
  { to: '/risks', label: 'Risk Monitoring', title: 'Risk Monitoring', icon: ShieldAlert },
]

export default function Sidebar({ open, onNavigate }: { open: boolean; onNavigate: () => void }) {
  return (
    <aside className={`fixed inset-y-0 left-0 z-30 flex w-60 flex-col border-r border-line bg-side transition-transform lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
      <div className="flex items-center gap-2.5 px-5 py-5">
        <span className="rounded-lg bg-primary p-1.5"><Link2 className="size-5 text-white" /></span>
        <span className="text-lg font-semibold tracking-tight">SupplyChain<span className="text-secondary">X</span></span>
      </div>
      <nav className="flex-1 space-y-1 px-3">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'} onClick={onNavigate}
            className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${isActive ? 'bg-primary/15 text-secondary' : 'text-muted hover:bg-card hover:text-ink'}`}>
            <Icon className="size-4" /> {label}
          </NavLink>
        ))}
      </nav>
      <p className="flex items-center gap-2 border-t border-line px-5 py-4 text-xs text-muted">
        <Activity className="size-3.5" /> Smarter Supply Chains. Better Decisions.
      </p>
    </aside>
  )
}
