import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMonitor, deleteMonitor, getMonitors } from './client.js'

// Replace the browser's fetch() with a fake that returns `response`.
function fakeFetch(status, body, { json = true } = {}) {
  const fetch = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: json ? async () => body : async () => { throw new SyntaxError('not JSON') },
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

afterEach(() => vi.unstubAllGlobals())

describe('api client', () => {
  it('calls the backend under /api and returns the JSON', async () => {
    const fetch = fakeFetch(200, [{ id: 1 }])
    expect(await getMonitors()).toEqual([{ id: 1 }])
    expect(fetch).toHaveBeenCalledWith('/api/monitors', expect.any(Object))
  })

  it('sends JSON when creating', async () => {
    const fetch = fakeFetch(201, { id: 2 })
    await createMonitor({ name: 'x' })
    const [, options] = fetch.mock.calls[0]
    expect(options.method).toBe('POST')
    expect(JSON.parse(options.body)).toEqual({ name: 'x' })
  })

  it('returns null for 204 No Content', async () => {
    fakeFetch(204, null)
    expect(await deleteMonitor(1)).toBeNull()
  })

  it('uses FastAPI\'s "detail" text as the error message', async () => {
    fakeFetch(404, { detail: 'Monitor not found' })
    await expect(getMonitors()).rejects.toThrow('Monitor not found')
  })

  it('joins validation (422) messages', async () => {
    fakeFetch(422, { detail: [{ msg: 'Input should be a valid URL' }, { msg: 'Field required' }] })
    await expect(createMonitor({})).rejects.toThrow('Input should be a valid URL, Field required')
  })

  it('falls back to the status code when the body is not JSON', async () => {
    fakeFetch(502, null, { json: false })
    await expect(getMonitors()).rejects.toThrow('Request failed (HTTP 502)')
  })
})
