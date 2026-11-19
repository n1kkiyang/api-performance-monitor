// Shows Up / Slow / Down / Pending / Paused. Color is never the only
// signal: each state also has its own symbol and word.
const STATES = {
  up: { icon: '●', label: 'Up', className: 'status-up' },
  degraded: { icon: '▲', label: 'Slow', className: 'status-degraded' },
  down: { icon: '✕', label: 'Down', className: 'status-down' },
  pending: { icon: '○', label: 'Pending', className: 'status-pending' },
  paused: { icon: '❚❚', label: 'Paused', className: 'status-pending' },
}

function stateKey({ isSuccess, isDegraded, paused }) {
  if (paused) return 'paused'
  if (isSuccess == null) return 'pending'
  if (!isSuccess) return 'down'
  return isDegraded ? 'degraded' : 'up'
}

function StatusBadge({ isSuccess, isDegraded = false, paused = false }) {
  const { icon, label, className } = STATES[stateKey({ isSuccess, isDegraded, paused })]
  return (
    <span className="status-badge">
      <span className={className} aria-hidden="true">
        {icon}
      </span>
      {label}
    </span>
  )
}

export default StatusBadge
