// Small helpers that turn raw numbers into readable text.
// "—" means "no data yet".

export const formatMs = (value) => (value == null ? '—' : `${Math.round(value)} ms`)

export const formatPercent = (value) => (value == null ? '—' : `${value.toFixed(1)}%`)

export const formatTime = (iso) =>
  new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })

// Short time for chart axes: "14:30" for one day or less, "Nov 18" for longer.
export const formatAxisTime = (ms, rangeHours) =>
  rangeHours <= 24
    ? new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : new Date(ms).toLocaleDateString([], { month: 'short', day: 'numeric' })

// "Nov 18, 14:30" - used in tooltips.
export const formatDateTime = (ms) =>
  new Date(ms).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })

// 900 -> "15 min", 7200 -> "2 hours"
export const formatDuration = (seconds) => {
  if (seconds < 3600) return `${seconds / 60} min`
  const hours = seconds / 3600
  return hours === 1 ? '1 hour' : `${hours} hours`
}
