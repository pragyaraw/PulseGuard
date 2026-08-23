import { useEffect, useState } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Sidebar } from './components/Sidebar'
import { useLiveEvents } from './hooks/useLiveEvents'
import { api } from './services/api'
import { Overview } from './pages/Overview'
import { Incidents } from './pages/Incidents'
import { IncidentDetailPage } from './pages/IncidentDetail'
import { Analytics } from './pages/Analytics'
import { Evaluation } from './pages/Evaluation'
import { Copilot } from './pages/Copilot'

export default function App() {
  const { connected } = useLiveEvents()
  const [merchantName, setMerchantName] = useState('Demo Merchant')

  useEffect(() => {
    api
      .dashboardSummary()
      .then((s) => setMerchantName(s.merchant_name))
      .catch(() => {})
  }, [])

  return (
    <BrowserRouter>
      <div className="flex h-screen overflow-hidden bg-ink">
        <Sidebar merchantName={merchantName} connected={connected} />
        <main className="flex-1 overflow-y-auto">
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/incidents" element={<Incidents />} />
            <Route path="/incidents/:id" element={<IncidentDetailPage />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/evaluation" element={<Evaluation />} />
            <Route path="/copilot" element={<Copilot />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}
