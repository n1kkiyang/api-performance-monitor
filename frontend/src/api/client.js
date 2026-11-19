// The ONLY file that knows how to talk to the backend.
// Components call these functions instead of using fetch() directly.

// "/api" is forwarded to FastAPI by the proxy in vite.config.js.
const BASE_URL = '/api'

async function request(path, options = {}) {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })

  // fetch() does NOT throw on 404/422/500, so we check ourselves.
  if (!response.ok) {
    let message = `Request failed (HTTP ${response.status})`
    try {
      const body = await response.json()
      // FastAPI puts error details in "detail": a string, or a list for 422.
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) message = body.detail.map((d) => d.msg).join(', ')
    } catch {
      // The body wasn't JSON (e.g. the backend is down); keep the default.
    }
    throw new Error(message)
  }

  // 204 No Content has no body to read.
  return response.status === 204 ? null : response.json()
}

// ---------- Monitors ----------
export const getMonitors = () => request('/monitors')

// Every monitor with its stats, in one request: [{ monitor, stats }, ...]
export const getSummary = (hours = 24) => request(`/monitors/summary?hours=${hours}`)

export const getMonitor = (id) => request(`/monitors/${id}`)

export const createMonitor = (data) =>
  request('/monitors', { method: 'POST', body: JSON.stringify(data) })

// Send only the fields you want to change, e.g. { is_active: false }.
export const updateMonitor = (id, changes) =>
  request(`/monitors/${id}`, { method: 'PATCH', body: JSON.stringify(changes) })

export const deleteMonitor = (id) => request(`/monitors/${id}`, { method: 'DELETE' })

// ---------- Results & stats ----------
export const getResults = (id, limit = 50) => request(`/monitors/${id}/results?limit=${limit}`)

export const getStats = (id, hours = 24) => request(`/monitors/${id}/stats?hours=${hours}`)

// Chart data: checks summarized into equal time slots over the last `hours`.
export const getTimeseries = (id, hours = 24) =>
  request(`/monitors/${id}/timeseries?hours=${hours}`)
