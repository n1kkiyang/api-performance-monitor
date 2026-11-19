import { useCallback, useState } from 'react'
import {
  deleteMonitor,
  getMonitor,
  getResults,
  getStats,
  updateMonitor,
} from '../api/client.js'
import LatencyChart from '../components/LatencyChart.jsx'
import MonitorForm from '../components/MonitorForm.jsx'
import ResultsTable from '../components/ResultsTable.jsx'
import StatusBadge from '../components/StatusBadge.jsx'
import { usePolling } from '../hooks/usePolling.js'
import { formatMs, formatPercent } from '../utils/format.js'

function StatTile({ label, value }) {
  return (
    <div className="card stat-tile">
      <div className="muted">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  )
}

function MonitorDetail({ monitorId, onBack }) {
  const [monitor, setMonitor] = useState(null)
  const [stats, setStats] = useState(null)
  const [results, setResults] = useState([])
  const [error, setError] = useState(null)
  const [editing, setEditing] = useState(false)

  const load = useCallback(async () => {
    try {
      // Run the three requests at the same time, wait for all of them.
      const [newMonitor, newStats, newResults] = await Promise.all([
        getMonitor(monitorId),
        getStats(monitorId),
        getResults(monitorId, 100),
      ])
      setMonitor(newMonitor)
      setStats(newStats)
      setResults(newResults)
      setError(null)
    } catch (err) {
      setError(err.message)
    }
  }, [monitorId])

  // Reload everything every 10 seconds.
  usePolling(load, 10000)

  async function handleTogglePause() {
    try {
      await updateMonitor(monitorId, { is_active: !monitor.is_active })
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleSave(changes) {
    await updateMonitor(monitorId, changes) // errors are shown inside the form
    setEditing(false)
    await load()
  }

  async function handleDelete() {
    if (!window.confirm(`Delete "${monitor.name}" and all its results?`)) return
    try {
      await deleteMonitor(monitorId)
      onBack()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <>
      <button className="link-button" onClick={onBack}>
        ← All monitors
      </button>

      {error && <p className="error">{error}</p>}
      {!monitor && !error && <p className="muted">Loading…</p>}

      {monitor && stats && (
        <>
          <div className="detail-header">
            <div>
              <h1>{monitor.name}</h1>
              <div className="muted">
                {monitor.method} {monitor.url} · every {monitor.interval_seconds}s
              </div>
            </div>
            <div className="header-actions">
              <StatusBadge isSuccess={stats.last_is_success} paused={!monitor.is_active} />
              <button className="secondary-button" onClick={handleTogglePause}>
                {monitor.is_active ? 'Pause' : 'Resume'}
              </button>
              {!editing && (
                <button className="secondary-button" onClick={() => setEditing(true)}>
                  Edit
                </button>
              )}
            </div>
          </div>

          {editing && (
            <MonitorForm
              title="Edit monitor"
              submitLabel="Save"
              initial={monitor}
              onSubmit={handleSave}
              onCancel={() => setEditing(false)}
            />
          )}

          {!monitor.is_active && (
            <p className="notice">
              This monitor is paused. No new checks run until you resume it; its history is
              kept.
            </p>
          )}

          <div className="stat-grid">
            <StatTile label="Uptime (24h)" value={formatPercent(stats.uptime_percent)} />
            <StatTile label="Avg response" value={formatMs(stats.avg_response_time_ms)} />
            <StatTile label="p95 response" value={formatMs(stats.p95_response_time_ms)} />
            <StatTile
              label="Checks (24h)"
              value={`${stats.total_checks} · ${stats.failed_checks} failed`}
            />
          </div>

          <section className="card">
            <h2>Response time — last {results.length} checks</h2>
            <LatencyChart results={results} />
          </section>

          <section className="card">
            <h2>Recent checks</h2>
            <ResultsTable results={results.slice(0, 20)} />
          </section>

          <button className="danger-button" onClick={handleDelete}>
            Delete monitor
          </button>
        </>
      )}
    </>
  )
}

export default MonitorDetail
