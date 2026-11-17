import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatMs, formatTime } from '../utils/format.js'

const SERIES_COLOR = '#2a78d6' // the one data line
const CRITICAL_COLOR = '#d03b3b' // failed checks
const GRID_COLOR = '#e8e8e6'
const AXIS_TEXT = '#656d76'

// Draws a dot ONLY on failed checks, so problems stand out on the line.
function FailureDot({ cx, cy, payload }) {
  if (payload.ok || cy == null) return null
  return (
    <circle cx={cx} cy={cy} r={5} fill={CRITICAL_COLOR} stroke="#fff" strokeWidth={2} />
  )
}

// The box that appears when you hover over the chart.
function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const point = payload[0].payload
  return (
    <div className="chart-tooltip">
      <div className="muted">{formatTime(point.time)}</div>
      <div>
        <strong>{formatMs(point.ms)}</strong>
      </div>
      <div className="muted">
        {point.ok ? `HTTP ${point.status}` : point.error ?? 'Failed'}
      </div>
    </div>
  )
}

function LatencyChart({ results }) {
  // The API returns newest first; a time chart reads left (old) to right (new).
  const data = [...results].reverse().map((r) => ({
    time: r.checked_at,
    ms: r.response_time_ms,
    ok: r.is_success,
    status: r.status_code,
    error: r.error_message,
  }))

  if (data.length < 2) {
    return <p className="muted">Waiting for more checks to draw a chart…</p>
  }

  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={data} margin={{ top: 10, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke={GRID_COLOR} />
        <XAxis
          dataKey="time"
          tickFormatter={formatTime}
          tick={{ fill: AXIS_TEXT, fontSize: 12 }}
          tickLine={false}
          axisLine={{ stroke: GRID_COLOR }}
          minTickGap={40}
        />
        <YAxis
          tickFormatter={(v) => `${v} ms`}
          tick={{ fill: AXIS_TEXT, fontSize: 12 }}
          tickLine={false}
          axisLine={false}
          width={64}
        />
        <Tooltip content={<ChartTooltip />} cursor={{ stroke: AXIS_TEXT, strokeDasharray: '3 3' }} />
        <Line
          type="monotone"
          dataKey="ms"
          stroke={SERIES_COLOR}
          strokeWidth={2}
          dot={<FailureDot />}
          activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }}
          isAnimationActive={false} // no re-animation on every auto-refresh
        />
      </LineChart>
    </ResponsiveContainer>
  )
}

export default LatencyChart
