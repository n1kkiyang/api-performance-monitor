import { describe, expect, it } from 'vitest'
import { formatDuration, formatMs, formatPercent } from './format.js'

describe('formatMs', () => {
  it('rounds to whole milliseconds', () => {
    expect(formatMs(155.67)).toBe('156 ms')
  })
  it('shows a dash when there is no value', () => {
    expect(formatMs(null)).toBe('—')
    expect(formatMs(undefined)).toBe('—')
  })
  it('keeps zero (zero is a real value, not "missing")', () => {
    expect(formatMs(0)).toBe('0 ms')
  })
})

describe('formatPercent', () => {
  it('shows one decimal place', () => {
    expect(formatPercent(75)).toBe('75.0%')
    expect(formatPercent(99.95)).toBe('100.0%')
  })
  it('shows a dash when there is no value', () => {
    expect(formatPercent(null)).toBe('—')
  })
})

describe('formatDuration', () => {
  it.each([
    [60, '1 min'],
    [900, '15 min'],
    [3600, '1 hour'],
    [7200, '2 hours'],
  ])('%i seconds -> %s', (seconds, text) => {
    expect(formatDuration(seconds)).toBe(text)
  })
})
