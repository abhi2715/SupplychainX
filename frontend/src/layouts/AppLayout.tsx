import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import Header from '../components/Header'
import Sidebar from '../components/Sidebar'

export default function AppLayout() {
  const [open, setOpen] = useState(false)
  return (
    <div className="min-h-screen lg:pl-60">
      <Sidebar open={open} onNavigate={() => setOpen(false)} />
      {open && <div className="fixed inset-0 z-20 bg-black/60 lg:hidden" onClick={() => setOpen(false)} />}
      <Header onMenu={() => setOpen(true)} />
      <main className="space-y-4 p-4 lg:p-8"><Outlet /></main>
    </div>
  )
}
