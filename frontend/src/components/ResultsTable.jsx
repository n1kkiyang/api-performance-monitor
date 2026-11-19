import StatusBadge from './StatusBadge.jsx'
import { formatMs, formatTime } from '../utils/format.js'

function ResultsTable({ results }) {
  if (results.length === 0) return <p className="muted">No checks yet.</p>

  return (
    <table className="results-table">
      <thead>
        <tr>
          <th>Time</th>
          <th>Status</th>
          <th>HTTP</th>
          <th className="num">Response time</th>
          <th className="num">Tries</th>
          <th>Error</th>
        </tr>
      </thead>
      <tbody>
        {results.map((r) => (
          <tr key={r.id}>
            <td>{formatTime(r.checked_at)}</td>
            <td>
              <StatusBadge isSuccess={r.is_success} isDegraded={r.is_degraded} />
            </td>
            <td>{r.status_code ?? '—'}</td>
            <td className="num">{formatMs(r.response_time_ms)}</td>
            {/* 2 tries = the first attempt failed and it was retried */}
            <td className="num">{r.attempts}</td>
            <td className="muted">{r.error_message ?? ''}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default ResultsTable
