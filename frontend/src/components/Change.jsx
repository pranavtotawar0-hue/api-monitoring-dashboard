// Shows how a number moved compared with the period before it.
// `unit` is "%" for a relative change (latency, volume) or "points" for the
// difference between two percentages (availability, error rate).
export default function Change({ now, before, unit = '%', higherIsBetter = null }) {
  if (now == null || before == null || (unit === '%' && before === 0)) {
    return <span className="change">No earlier data</span>
  }

  const difference = unit === '%' ? ((now - before) / before) * 100 : now - before
  const size = Math.abs(difference)
  if (size < 0.05) return <span className="change">Same as before</span>

  const went = difference > 0 ? 'up' : 'down'
  let mood = ''
  if (higherIsBetter !== null) {
    mood = difference > 0 === higherIsBetter ? 'better' : 'worse'
  }
  return (
    <span className={`change ${mood}`}>
      {went === 'up' ? '▲' : '▼'} {size.toFixed(size < 10 ? 1 : 0)}
      {unit === '%' ? '%' : ' points'} {went}{mood && `, ${mood}`}
    </span>
  )
}
