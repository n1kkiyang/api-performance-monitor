import { formatDateTime } from '../utils/format.js'

// One small block per time slot: green = all OK, amber = some were slow,
// red = had failures (darker = a bigger share failed), gray = no checks.
// Unlike the line chart, this also shows failures that had no response
// time at all (timeouts, DNS errors).

// Share of failed checks -> how dark the red is.
function failureClass(ratio) {
  if (ratio <= 0.1) return 'slot-fail-few' // up to 10%: a blip
  if (ratio <= 0.5) return 'slot-fail-some' // up to half
  return 'slot-fail-most' // more than half: really down
}

function slotState(bucket) {
  if (bucket.checks === 0) return { className: 'slot-empty', text: 'No checks' }
  if (bucket.failures > 0) {
    const percent = Math.round((bucket.failures / bucket.checks) * 100)
    return {
      className: failureClass(bucket.failures / bucket.checks),
      text: `${bucket.failures} of ${bucket.checks} failed (${percent}%)`,
    }
  }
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
          <span className="uptime-slot slot-fail-few" />
          <span className="uptime-slot slot-fail-some" />
          <span className="uptime-slot slot-fail-most" /> Failures: ≤10% · ≤50% · more
        </span>
        <span>
          <span className="uptime-slot slot-empty" /> No checks
        </span>
      </div>
    </div>
  )
}

export default UptimeStrip
