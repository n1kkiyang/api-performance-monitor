import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatAxisTime, formatDateTime, formatMs } from '../utils/format.js'

const SERIES_COLOR = '#2a78d6' // the one data line
const CRITICAL_COLOR = '#d03b3b' // slots with failures
const GRID_COLOR = '#e8e8e6'
const AXIS_TEXT = '#656d76'

// Turn the API's buckets into chart points. `t` is a number (milliseconds)
// so the x-axis is real time: a 2-hour outage takes 2 hours of width.
function toChartPoints(series) {
  const hasValue = (b) => b?.avg_response_time_ms != null
  return series.buckets.map((b, i, all) => ({
    t: Date.parse(b.bucket_start),
    avg: b.avg_response_time_ms,
    p95: b.p95_response_time_ms,
    max: b.max_response_time_ms,
    checks: b.checks,
    failures: b.failures,
    degraded: b.degraded,
    // A value with no neighbor on either side can't form a line segment,
    // so it needs a dot or it would be invisible.
    isolated: hasValue(b) && !hasValue(all[i - 1]) && !hasValue(all[i + 1]),
  }))
}

// Red dot: the slot had at least one failure.
// Blue dot: a lone value that would otherwise be invisible.
function PointDot({ cx, cy, payload }) {
  if (cy == null) return null
  if (payload.failures) {
    return <circle cx={cx} cy={cy} r={5} fill={CRITICAL_COLOR} stroke="#fff" strokeWidth={2} />
  }
  if (payload.isolated) {
    return <circle cx={cx} cy={cy} r={4} fill={SERIES_COLOR} stroke="#fff" strokeWidth={2} />
  }
  return null
}

function ChartTooltip({ active, payload, bucketSeconds }) {
  if (!active || !payload?.length) return null
  const p = payload[0].payload
  return (
    <div className="chart-tooltip">
      <div className="muted">
        {formatDateTime(p.t)} – {formatDateTime(p.t + bucketSeconds * 1000).split(', ').pop()}
      </div>
      {p.checks === 0 ? (
        <div>No checks in this period</div>
      ) : (
        <>
          <div>
            <strong>{formatMs(p.avg)}</strong> avg · {formatMs(p.p95)} p95
          </div>
          <div className="muted">
            {p.checks} checks{p.failures ? ` · ${p.failures} failed` : ''}
            {p.degraded ? ` · ${p.degraded} slow` : ''}
          </div>
        </>
      )}
    </div>
  )
}

function LatencyChart({ series, rangeHours }) {
  const data = toChartPoints(series)

  if (!data.some((p) => p.checks > 0)) {
    return <p className="muted">No checks in this time range yet.</p>
  }

  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={data} margin={{ top: 10, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke={GRID_COLOR} />
        <XAxis
          dataKey="t"
          type="number"
          scale="time"
          domain={['dataMin', 'dataMax']}
          tickFormatter={(t) => formatAxisTime(t, rangeHours)}
          tick={{ fill: AXIS_TEXT, fontSize: 12 }}
          tickLine={false}
          axisLine={{ stroke: GRID_COLOR }}
          minTickGap={60} // longer labels on multi-day ranges need more room
        />
        <YAxis
          tickFormatter={(v) => `${v} ms`}
          tick={{ fill: AXIS_TEXT, fontSize: 12 }}
          tickLine={false}
          axisLine={false}
          width={64}
        />
        <Tooltip
          content={<ChartTooltip bucketSeconds={series.bucket_seconds} />}
          cursor={{ stroke: AXIS_TEXT, strokeDasharray: '3 3' }}
        />
        <Line
          type="linear" // straight lines: curves would invent values between points
          dataKey="avg"
          stroke={SERIES_COLOR}
          strokeWidth={2}
          connectNulls={false} // a slot with no data leaves an honest gap
          dot={<PointDot />}
          activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }}
          isAnimationActive={false} // no re-animation on every auto-refresh
        />
      </LineChart>
    </ResponsiveContainer>
  )
}

export default LatencyChart
