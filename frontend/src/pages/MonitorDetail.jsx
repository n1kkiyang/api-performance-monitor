import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import {
  deleteMonitor,
  getMonitor,
  getResults,
  getStats,
  getTimeseries,
  updateMonitor,
} from '../api/client.js'
import LatencyChart from '../components/LatencyChart.jsx'
import MonitorForm from '../components/MonitorForm.jsx'
import ResultsTable from '../components/ResultsTable.jsx'
import StatusBadge from '../components/StatusBadge.jsx'
import UptimeStrip from '../components/UptimeStrip.jsx'
import { usePolling } from '../hooks/usePolling.js'
import { formatDuration, formatMs, formatPercent } from '../utils/format.js'

// The time ranges the user can pick (30 days = how long data is kept).
const RANGES = [
  { label: '1h', hours: 1 },
  { label: '6h', hours: 6 },
  { label: '24h', hours: 24 },
  { label: '7d', hours: 168 },
  { label: '30d', hours: 720 },
]
const DEFAULT_RANGE = RANGES[2] // 24h

function StatTile({ label, value, detail }) {
  return (
    <div className="card stat-tile">
      <div className="muted">{label}</div>
      <div className="stat-value">{value}</div>
      {detail && <div className="muted">{detail}</div>}
    </div>
  )
}

function MonitorDetail() {
  // From the URL: /monitors/5?range=7d -> monitorId 5, range "7d"
  const monitorId = Number(useParams().monitorId)
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()

  const [monitor, setMonitor] = useState(null)
  const [stats, setStats] = useState(null)
  const [series, setSeries] = useState(null)
  const [results, setResults] = useState([])
  const [error, setError] = useState(null)
  const [editing, setEditing] = useState(false)
  // The time range lives in the URL, so a refresh or a shared link keeps it.
  const range = RANGES.find((r) => r.label === searchParams.get('range')) ?? DEFAULT_RANGE
  const rangeHours = range.hours
  const rangeLabel = range.label

  // Changes whenever monitorId or rangeHours changes, which makes
  // usePolling reload right away with the new range.
  const load = useCallback(async () => {
    if (!Number.isInteger(monitorId)) {
      setError('Monitor not found') // e.g. /monitors/abc
      return
    }
    try {
      // Run the four requests at the same time, wait for all of them.
      const [newMonitor, newStats, newSeries, newResults] = await Promise.all([
        getMonitor(monitorId),
        getStats(monitorId, rangeHours),
        getTimeseries(monitorId, rangeHours),
        getResults(monitorId, 20),
      ])
      setMonitor(newMonitor)
      setStats(newStats)
      setSeries(newSeries)
      setResults(newResults)
      setError(null)
    } catch (err) {
      setError(err.message)
    }
  }, [monitorId, rangeHours])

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
      navigate('/') // back to the list
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <>
      <Link className="back-link" to="/">
        ← All monitors
      </Link>

      {error && <p className="error">{error}</p>}
      {!monitor && !error && <p className="muted">Loading…</p>}

      {monitor && stats && series && (
        <>
          <div className="detail-header">
            <div>
              <h1>{monitor.name}</h1>
              <div className="muted">
                {monitor.method} {monitor.url} · every {monitor.interval_seconds}s
                {monitor.expected_status_code != null &&
                  ` · expects ${monitor.expected_status_code}`}
                {monitor.degraded_threshold_ms != null &&
                  ` · slow above ${monitor.degraded_threshold_ms} ms`}
              </div>
            </div>
            <div className="header-actions">
              <StatusBadge
                isSuccess={stats.last_is_success}
                isDegraded={stats.last_is_degraded}
                paused={!monitor.is_active}
              />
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

          {/* aria-pressed tells screen readers which range is selected */}
          <div className="range-picker" role="group" aria-label="Time range">
            {RANGES.map((r) => (
              <button
                key={r.hours}
                aria-pressed={r.hours === rangeHours}
                onClick={() =>
                  // replace: switching ranges shouldn't fill the Back button history
                  setSearchParams(r === DEFAULT_RANGE ? {} : { range: r.label }, { replace: true })
                }
              >
                {r.label}
              </button>
            ))}
          </div>

          <div className="stat-grid">
            <StatTile
              label={`Uptime (${rangeLabel})`}
              value={formatPercent(stats.uptime_percent)}
            />
            <StatTile label="Avg response" value={formatMs(stats.avg_response_time_ms)} />
            <StatTile label="p95 response" value={formatMs(stats.p95_response_time_ms)} />
            <StatTile
              label={`Checks (${rangeLabel})`}
              value={stats.total_checks}
              detail={`${stats.failed_checks} failed${
                stats.degraded_checks ? ` · ${stats.degraded_checks} slow` : ''
              }`}
            />
          </div>

          <section className="card">
            <h2>
              Response time — average per {formatDuration(series.bucket_seconds)}, last{' '}
              {rangeLabel}
            </h2>
            <LatencyChart series={series} rangeHours={rangeHours} />
            <UptimeStrip series={series} />
          </section>

          <section className="card">
            <h2>Recent checks</h2>
            <ResultsTable results={results} />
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
