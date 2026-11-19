// Small helpers that turn raw numbers into readable text.
// "—" means "no data yet".

export const formatMs = (value) => (value == null ? '—' : `${Math.round(value)} ms`)

export const formatPercent = (value) => (value == null ? '—' : `${value.toFixed(1)}%`)

export const formatTime = (iso) =>
  new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })

// Short time for chart axes:
//   up to 1 day  -> "14:30"
//   up to 7 days -> "Nov 18 14:00" (date alone would repeat: 2+ ticks per day)
//   longer       -> "Nov 18"
export const formatAxisTime = (ms, rangeHours) => {
  const date = new Date(ms)
  const time = date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  const day = date.toLocaleDateString([], { month: 'short', day: 'numeric' })
  if (rangeHours <= 24) return time
  if (rangeHours <= 168) return `${day} ${time}`
  return day
}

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
