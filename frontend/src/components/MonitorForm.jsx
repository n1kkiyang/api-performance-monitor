import { useState } from 'react'

const INTERVALS = [10, 30, 60, 300, 900, 3600]

const formatInterval = (s) => (s < 60 ? `${s} seconds` : s < 3600 ? `${s / 60} min` : '1 hour')

// Optional number boxes: an empty box means "no rule" (sent as null).
const toNumberOrNull = (text) => (text.trim() === '' ? null : Number(text))

// One form used for BOTH adding and editing a monitor.
//   initial     - starting values (empty for "add", the monitor for "edit")
//   onSubmit    - async function that saves; if it throws, the error is shown
//   resetOnSave - clear the boxes after saving (useful for "add")
function MonitorForm({ title, submitLabel, initial = {}, onSubmit, onCancel, resetOnSave }) {
  // "Controlled inputs": React state holds what's typed in each box.
  const [name, setName] = useState(initial.name ?? '')
  const [url, setUrl] = useState(initial.url ?? '')
  const [intervalSeconds, setIntervalSeconds] = useState(initial.interval_seconds ?? 60)
  // Number boxes hold text while typing; converted when saving.
  const [expectedStatus, setExpectedStatus] = useState(
    initial.expected_status_code?.toString() ?? '',
  )
  const [slowMs, setSlowMs] = useState(initial.degraded_threshold_ms?.toString() ?? '')
  // Show the optional rules right away if this monitor already uses them.
  const [showRules, setShowRules] = useState(
    initial.expected_status_code != null || initial.degraded_threshold_ms != null,
  )
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  // Keep a monitor's current interval selectable even if it's not in the list.
  const intervals = INTERVALS.includes(intervalSeconds)
    ? INTERVALS
    : [...INTERVALS, intervalSeconds].sort((a, b) => a - b)

  async function handleSubmit(event) {
    event.preventDefault() // stop the browser from reloading the page
    setSubmitting(true)
    setError(null)
    try {
      await onSubmit({
        name,
        url,
        interval_seconds: intervalSeconds,
        expected_status_code: toNumberOrNull(expectedStatus),
        degraded_threshold_ms: toNumberOrNull(slowMs),
      })
      if (resetOnSave) {
        setName('')
        setUrl('')
        setExpectedStatus('')
        setSlowMs('')
      }
    } catch (err) {
      // e.g. "Input should be a valid URL" straight from FastAPI
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form className="card" onSubmit={handleSubmit}>
      <h2>{title}</h2>
      <div className="form-row">
        <label>
          Name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="GitHub API"
            required
            maxLength={100}
          />
        </label>
        <label className="grow">
          URL
          <input
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://api.github.com"
            required
          />
        </label>
        <label>
          Check every
          <select
            value={intervalSeconds}
            onChange={(e) => setIntervalSeconds(Number(e.target.value))}
          >
            {intervals.map((s) => (
              <option key={s} value={s}>
                {formatInterval(s)}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={submitting}>
          {submitting ? 'Saving…' : submitLabel}
        </button>
        {onCancel && (
          <button type="button" className="secondary-button" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>

      <button
        type="button"
        className="link-button rules-toggle"
        aria-expanded={showRules}
        onClick={() => setShowRules(!showRules)}
      >
        {showRules ? '▾' : '▸'} Success rules (optional)
      </button>

      {showRules && (
        <div className="form-row">
          <label>
            Expected status code
            <input
              type="number"
              className="number-input"
              min={100}
              max={599}
              value={expectedStatus}
              onChange={(e) => setExpectedStatus(e.target.value)}
              placeholder="any below 400"
            />
          </label>
          <label>
            Slow if slower than (ms)
            <input
              type="number"
              className="number-input"
              min={1}
              max={60000}
              value={slowMs}
              onChange={(e) => setSlowMs(e.target.value)}
              placeholder="no limit"
            />
          </label>
          <p className="muted rules-help">
            Leave empty to use the defaults. A slow but successful check is marked{' '}
            <strong>Slow</strong>: it still counts as up.
          </p>
        </div>
      )}

      {error && <p className="error">{error}</p>}
    </form>
  )
}

export default MonitorForm
