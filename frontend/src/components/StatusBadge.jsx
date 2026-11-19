// Shows Up / Down / Pending / Paused. Color is never the only signal:
// each state also has its own symbol and word.
const STATES = {
  up: { icon: '●', label: 'Up', className: 'status-up' },
  down: { icon: '✕', label: 'Down', className: 'status-down' },
  pending: { icon: '○', label: 'Pending', className: 'status-pending' },
  paused: { icon: '❚❚', label: 'Paused', className: 'status-pending' },
}

function StatusBadge({ isSuccess, paused = false }) {
  const key = paused ? 'paused' : isSuccess == null ? 'pending' : isSuccess ? 'up' : 'down'
  const { icon, label, className } = STATES[key]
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
