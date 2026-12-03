import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { FilterProvider } from './hooks/useFilters'
import AppLayout from './layouts/AppLayout'
import Demand from './pages/Demand'
import Inventory from './pages/Inventory'
import Overview from './pages/Overview'
import Risks from './pages/Risks'
import Shipments from './pages/Shipments'
import Suppliers from './pages/Suppliers'

export default function App() {
  return (
    <BrowserRouter>
      <FilterProvider>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<Overview />} />
            <Route path="inventory" element={<Inventory />} />
            <Route path="suppliers" element={<Suppliers />} />
            <Route path="shipments" element={<Shipments />} />
            <Route path="demand" element={<Demand />} />
            <Route path="risks" element={<Risks />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </FilterProvider>
    </BrowserRouter>
  )
}
