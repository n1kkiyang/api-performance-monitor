import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import UptimeStrip from './UptimeStrip.jsx'

const bucket = (checks, failures = 0, degraded = 0) => ({
  bucket_start: new Date(2026, 0, 1, 0, checks * 10 + failures).toISOString(),
  checks,
  failures,
  degraded,
})

// Render one slot and return its color class.
function slotClass(b) {
  const { container } = render(<UptimeStrip series={{ buckets: [b] }} />)
  const slot = container.querySelector('.uptime-strip .uptime-slot')
  return [...slot.classList].find((c) => c.startsWith('slot-'))
}

describe('UptimeStrip', () => {
  it.each([
    ['no checks', bucket(0), 'slot-empty'],
    ['all OK', bucket(10), 'slot-ok'],
    ['some slow', bucket(10, 0, 2), 'slot-slow'],
    ['1 of 10 failed (10%)', bucket(10, 1), 'slot-fail-few'],
    ['3 of 10 failed (30%)', bucket(10, 3), 'slot-fail-some'],
    ['5 of 10 failed (50%)', bucket(10, 5), 'slot-fail-some'],
    ['6 of 10 failed (60%)', bucket(10, 6), 'slot-fail-most'],
    ['failures beat slowness', bucket(10, 1, 5), 'slot-fail-few'],
  ])('%s -> %s', (_, b, expected) => {
    expect(slotClass(b)).toBe(expected)
  })

  it('explains each slot on hover', () => {
    const { container } = render(<UptimeStrip series={{ buckets: [bucket(4, 1)] }} />)
    const slot = container.querySelector('.uptime-strip .uptime-slot')
    expect(slot.getAttribute('title')).toMatch(/1 of 4 failed \(25%\)/)
  })
})
