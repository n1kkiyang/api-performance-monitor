import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import MonitorForm from './MonitorForm.jsx'

describe('MonitorForm', () => {
  it('sends what the user typed, with empty rules as null', async () => {
    const user = userEvent.setup() // simulates a real person typing/clicking
    const onSubmit = vi.fn().mockResolvedValue() // a fake "save" we can inspect
    render(<MonitorForm title="Add" submitLabel="Add" onSubmit={onSubmit} />)

    await user.type(screen.getByLabelText('Name'), 'GitHub')
    await user.type(screen.getByLabelText('URL'), 'https://api.github.com')
    await user.selectOptions(screen.getByLabelText('Check every'), '300')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    expect(onSubmit).toHaveBeenCalledWith({
      name: 'GitHub',
      url: 'https://api.github.com',
      interval_seconds: 300,
      expected_status_code: null,
      degraded_threshold_ms: null,
    })
  })

  it('sends success rules as numbers', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn().mockResolvedValue()
    render(<MonitorForm title="Add" submitLabel="Add" onSubmit={onSubmit} />)

    await user.type(screen.getByLabelText('Name'), 'x')
    await user.type(screen.getByLabelText('URL'), 'https://example.com')
    await user.click(screen.getByRole('button', { name: /Success rules/ }))
    await user.type(screen.getByLabelText('Expected status code'), '204')
    await user.type(screen.getByLabelText('Slow if slower than (ms)'), '800')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({ expected_status_code: 204, degraded_threshold_ms: 800 }),
    )
  })

  it('shows the error message when saving fails', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn().mockRejectedValue(new Error('Input should be a valid URL'))
    render(<MonitorForm title="Add" submitLabel="Add" onSubmit={onSubmit} />)

    await user.type(screen.getByLabelText('Name'), 'x')
    await user.type(screen.getByLabelText('URL'), 'nope')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    expect(await screen.findByText('Input should be a valid URL')).toBeInTheDocument()
  })

  it('starts with the monitor values when editing', () => {
    const monitor = {
      name: 'Shop',
      url: 'https://shop.example.com/',
      interval_seconds: 90, // not in the usual list: must still be selectable
      expected_status_code: 204,
      degraded_threshold_ms: null,
    }
    render(<MonitorForm title="Edit" submitLabel="Save" initial={monitor} onSubmit={vi.fn()} />)

    expect(screen.getByLabelText('Name')).toHaveValue('Shop')
    expect(screen.getByLabelText('Check every')).toHaveValue('90')
    // Rules are shown automatically because this monitor uses one.
    expect(screen.getByLabelText('Expected status code')).toHaveValue(204)
  })
})
