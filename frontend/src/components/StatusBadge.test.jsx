import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import StatusBadge from './StatusBadge.jsx'

describe('StatusBadge', () => {
  it.each([
    [{ isSuccess: true }, 'Up'],
    [{ isSuccess: true, isDegraded: true }, 'Slow'],
    [{ isSuccess: false }, 'Down'],
    [{ isSuccess: false, isDegraded: true }, 'Down'], // a failure is never "slow"
    [{ isSuccess: null }, 'Pending'],
    [{ isSuccess: true, paused: true }, 'Paused'], // paused wins over everything
  ])('%o shows "%s"', (props, label) => {
    render(<StatusBadge {...props} />)
    expect(screen.getByText(label)).toBeInTheDocument()
  })

  it('hides the symbol from screen readers (the word is enough)', () => {
    const { container } = render(<StatusBadge isSuccess={false} />)
    expect(container.querySelector('[aria-hidden="true"]')).toHaveTextContent('✕')
  })
})
