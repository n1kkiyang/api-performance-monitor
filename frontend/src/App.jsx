import { useState } from 'react'
import Dashboard from './pages/Dashboard.jsx'
import MonitorDetail from './pages/MonitorDetail.jsx'

function App() {
  // Which page to show: null = the dashboard, a number = that monitor's page.
  // (A bigger app would use a router library so each page has its own URL.)
  const [selectedId, setSelectedId] = useState(null)

  return (
    <main className="container">
      {selectedId === null ? (
        <Dashboard onSelect={setSelectedId} />
      ) : (
        <MonitorDetail monitorId={selectedId} onBack={() => setSelectedId(null)} />
      )}
    </main>
  )
}

export default App
