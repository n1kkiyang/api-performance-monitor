import { useCallback, useState } from 'react'
import { createMonitor, getSummary } from '../api/client.js'
import MonitorForm from '../components/MonitorForm.jsx'
import MonitorList from '../components/MonitorList.jsx'
import { usePolling } from '../hooks/usePolling.js'

function Dashboard() {
  const [items, setItems] = useState(null) // null = still loading the first time
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    try {
      // One request returns every monitor together with its stats.
      setItems(await getSummary())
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
      {items?.length > 0 && <MonitorList items={items} />}
    </>
  )
}

export default Dashboard
