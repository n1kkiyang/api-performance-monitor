import { useCallback, useState } from 'react'
import { createMonitor, getMonitors, getStats } from '../api/client.js'
import MonitorForm from '../components/MonitorForm.jsx'
import MonitorList from '../components/MonitorList.jsx'
import { usePolling } from '../hooks/usePolling.js'

function Dashboard({ onSelect }) {
  const [items, setItems] = useState(null) // null = still loading the first time
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    try {
      const monitors = await getMonitors()
      // Fetch every monitor's stats at the same time.
      const allStats = await Promise.all(monitors.map((m) => getStats(m.id)))
      setItems(monitors.map((monitor, i) => ({ monitor, stats: allStats[i] })))
      setError(null)
    } catch (err) {
      setError(err.message)
    }
  }, [])

  // Load now, then refresh every 10 seconds.
  usePolling(load, 10000)

  return (
    <>
      <h1>API Performance Monitor</h1>
      <MonitorForm
        title="Add a monitor"
        submitLabel="Add"
        resetOnSave
        onSubmit={async (data) => {
          await createMonitor(data)
          await load() // refresh the list so the new monitor appears
        }}
      />

      {error && <p className="error">Could not load monitors: {error}. Is the backend running?</p>}
      {items === null && !error && <p className="muted">Loading monitors…</p>}
      {items?.length === 0 && <p className="muted">No monitors yet. Add one above.</p>}
      {items?.length > 0 && <MonitorList items={items} onSelect={onSelect} />}
    </>
  )
}

export default Dashboard
