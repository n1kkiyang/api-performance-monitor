import { formatDateTime } from '../utils/format.js'

// One small block per time slot: green = all OK, amber = some were slow,
// red = had failures, gray = no checks. Unlike the line chart, this also shows failures that
// had no response time at all (timeouts, DNS errors).
function slotState(bucket) {
  if (bucket.checks === 0) return { className: 'slot-empty', text: 'No checks' }
  if (bucket.failures > 0)
    return { className: 'slot-fail', text: `${bucket.failures} of ${bucket.checks} failed` }
  if (bucket.degraded > 0)
    return { className: 'slot-slow', text: `${bucket.degraded} of ${bucket.checks} slow` }
  return { className: 'slot-ok', text: `All ${bucket.checks} checks OK` }
}

function UptimeStrip({ series }) {
  return (
    <div className="uptime">
      <div className="uptime-strip" role="img" aria-label="Uptime per time slot">
        {series.buckets.map((b) => {
          const { className, text } = slotState(b)
          return (
            <span
              key={b.bucket_start}
              className={`uptime-slot ${className}`}
              title={`${formatDateTime(Date.parse(b.bucket_start))}: ${text}`}
            />
          )
        })}
      </div>
      <div className="uptime-legend muted">
        <span>
          <span className="uptime-slot slot-ok" /> All OK
        </span>
        <span>
          <span className="uptime-slot slot-slow" /> Some slow
        </span>
        <span>
          <span className="uptime-slot slot-fail" /> Had failures
        </span>
        <span>
          <span className="uptime-slot slot-empty" /> No checks
        </span>
      </div>
    </div>
  )
}

export default UptimeStrip
