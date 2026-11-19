import StatusBadge from './StatusBadge.jsx'
import { formatMs, formatPercent } from '../utils/format.js'

// items = [{ monitor, stats }, ...]
function MonitorList({ items, onSelect }) {
  return (
    <ul className="monitor-list">
      {items.map(({ monitor, stats }) => (
        <li key={monitor.id}>
          {/* A <button> (not a <div>) so it works with keyboard and screen readers. */}
          <button className="card monitor-card" onClick={() => onSelect(monitor.id)}>
            <div className="monitor-main">
              <StatusBadge
                isSuccess={stats.last_is_success}
                isDegraded={stats.last_is_degraded}
                paused={!monitor.is_active}
              />
              <div>
                <strong>{monitor.name}</strong>
                <div className="muted">{monitor.url}</div>
              </div>
            </div>
            <dl className="mini-stats">
              <div>
                <dt>Uptime 24h</dt>
                <dd>{formatPercent(stats.uptime_percent)}</dd>
              </div>
              <div>
                <dt>Avg</dt>
                <dd>{formatMs(stats.avg_response_time_ms)}</dd>
              </div>
              <div>
                <dt>p95</dt>
                <dd>{formatMs(stats.p95_response_time_ms)}</dd>
              </div>
            </dl>
          </button>
        </li>
      ))}
    </ul>
  )
}

export default MonitorList
