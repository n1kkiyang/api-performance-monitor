// Small helpers that turn raw numbers into readable text.
// "—" means "no data yet".

export const formatMs = (value) => (value == null ? '—' : `${Math.round(value)} ms`)

export const formatPercent = (value) => (value == null ? '—' : `${value.toFixed(1)}%`)

export const formatTime = (iso) =>
  new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
