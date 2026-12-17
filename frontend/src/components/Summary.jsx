import Change from './Change.jsx'
import { formatMs, formatPercent } from '../format.js'

export default function Summary({ data, endpoints }) {
  const { current, previous } = data ?? {}
  const active = endpoints.filter((item) => item.is_active)
  const problems = active.filter((item) => ['down', 'degraded'].includes(item.status))

  let headline = 'No endpoints are being monitored'
  if (active.length > 0) {
    headline = problems.length === 0
      ? `All ${active.length} monitored endpoints are healthy`
      : `${problems.length} of ${active.length} monitored endpoints need attention`
    if (active.length === 1 && problems.length === 0) headline = 'Your monitored endpoint is healthy'
  }

  return (
    <section className="summary" aria-label="Summary of all endpoints">
      <p className="headline">{headline}</p>
      <dl>
        <div>
          <dt>Availability</dt>
          <dd>{formatPercent(current?.availability)}</dd>
          <Change now={current?.availability} before={previous?.availability} unit="points" higherIsBetter />
        </div>
        <div>
          <dt>Average latency</dt>
          <dd>{formatMs(current?.average_latency_ms)}</dd>
          <Change now={current?.average_latency_ms} before={previous?.average_latency_ms} higherIsBetter={false} />
        </div>
        <div>
          <dt>P95 latency</dt>
          <dd>{formatMs(current?.p95_latency_ms)}</dd>
          <Change now={current?.p95_latency_ms} before={previous?.p95_latency_ms} higherIsBetter={false} />
        </div>
        <div>
          <dt>Checks made</dt>
          <dd>{(current?.total_checks ?? 0).toLocaleString()}</dd>
          <Change now={current?.total_checks} before={previous?.total_checks} />
        </div>
      </dl>
    </section>
  )
}
