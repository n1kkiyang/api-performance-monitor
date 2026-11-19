import { useState } from 'react'

const INTERVALS = [10, 30, 60, 300, 900, 3600]

const formatInterval = (s) => (s < 60 ? `${s} seconds` : s < 3600 ? `${s / 60} min` : '1 hour')

// One form used for BOTH adding and editing a monitor.
//   initial     - starting values (empty for "add", the monitor for "edit")
//   onSubmit    - async function that saves; if it throws, the error is shown
//   resetOnSave - clear the boxes after saving (useful for "add")
function MonitorForm({ title, submitLabel, initial = {}, onSubmit, onCancel, resetOnSave }) {
  // "Controlled inputs": React state holds what's typed in each box.
  const [name, setName] = useState(initial.name ?? '')
  const [url, setUrl] = useState(initial.url ?? '')
  const [intervalSeconds, setIntervalSeconds] = useState(initial.interval_seconds ?? 60)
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
      await onSubmit({ name, url, interval_seconds: intervalSeconds })
      if (resetOnSave) {
        setName('')
        setUrl('')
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
      {error && <p className="error">{error}</p>}
    </form>
  )
}

export default MonitorForm
