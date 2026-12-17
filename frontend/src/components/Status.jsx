// Status is always an icon plus a word, so it never depends on colour alone.
const STATUS = {
  up: { icon: '●', label: 'Up' },
  degraded: { icon: '▲', label: 'Degraded' },
  down: { icon: '✕', label: 'Down' },
  pending: { icon: '○', label: 'Waiting' },
  paused: { icon: 'Ⅱ', label: 'Paused' },
}

export function StatusBadge({ status }) {
  const { icon, label } = STATUS[status]
  return (
    <span className={`status status-${status}`}>
      <span aria-hidden="true">{icon}</span> {label}
    </span>
  )
}

const tickState = (check) =>
  !check.success ? 'down' : check.latency_status === 'Slow' ? 'degraded' : 'up'

// The last 30 checks, oldest to newest. Failed ticks are full height, slow ones
// three quarters and normal ones half, so the pattern can be read without colour.
export function CheckStrip({ checks }) {
  const failed = checks.filter((check) => !check.success).length
  return (
    <div
      className="strip"
      role="img"
      aria-label={`${failed} of the last ${checks.length} checks failed`}
    >
      {checks.map((check) => (
        <span
          key={check.checked_at}
          className={`tick tick-${tickState(check)}`}
          title={new Date(check.checked_at).toLocaleString()}
        />
      ))}
    </div>
  )
}
