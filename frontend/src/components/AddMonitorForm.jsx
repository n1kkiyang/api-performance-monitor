import { useState } from 'react'
import { createMonitor } from '../api/client.js'

const INTERVALS = [10, 30, 60, 300]

function AddMonitorForm({ onCreated }) {
  // "Controlled inputs": React state holds what's typed in each box.
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [intervalSeconds, setIntervalSeconds] = useState(60)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  async function handleSubmit(event) {
    event.preventDefault() // stop the browser from reloading the page
    setSubmitting(true)
    setError(null)
    try {
      await createMonitor({ name, url, interval_seconds: intervalSeconds })
      setName('')
      setUrl('')
      onCreated() // tell the parent to reload the list
    } catch (err) {
      // e.g. "Input should be a valid URL" straight from FastAPI
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form className="card add-form" onSubmit={handleSubmit}>
      <h2>Add a monitor</h2>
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
          <select value={intervalSeconds} onChange={(e) => setIntervalSeconds(Number(e.target.value))}>
            {INTERVALS.map((s) => (
              <option key={s} value={s}>
                {s < 60 ? `${s} seconds` : `${s / 60} min`}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={submitting}>
          {submitting ? 'Adding…' : 'Add'}
        </button>
      </div>
      {error && <p className="error">{error}</p>}
    </form>
  )
}

export default AddMonitorForm
