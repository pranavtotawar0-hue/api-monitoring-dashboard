import { useCallback, useState } from 'react'
import { api } from '../api.js'
import { useApi } from '../useApi.js'
import { formatMs, formatPercent } from '../format.js'
import Change from './Change.jsx'
import { ChecksChart, LatencyChart } from './Charts.jsx'
import EndpointForm from './EndpointForm.jsx'
import ResultsTable from './ResultsTable.jsx'

const ROWS = [
  { key: 'availability', label: 'Availability', format: formatPercent, unit: 'points', better: true },
  { key: 'error_rate', label: 'Error rate', format: formatPercent, unit: 'points', better: false },
  { key: 'average_latency_ms', label: 'Average latency', format: formatMs, better: false },
  { key: 'p95_latency_ms', label: 'P95 latency', format: formatMs, better: false },
  { key: 'minimum_latency_ms', label: 'Fastest', format: formatMs, better: false },
  { key: 'maximum_latency_ms', label: 'Slowest', format: formatMs, better: false },
  { key: 'total_checks', label: 'Checks made', format: (n) => n.toLocaleString(), better: null },
]

export default function EndpointDetail({ endpoint, hours, onChanged }) {
  const id = endpoint.endpoint_id
  const [editing, setEditing] = useState(false)
  const [limit, setLimit] = useState(10)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  const metrics = useApi(useCallback(() => api.metrics(id, hours), [id, hours]))
  const history = useApi(useCallback(() => api.history(endpoint.url, limit), [endpoint.url, limit]))

  async function run(action) {
    setBusy(true)
    setActionError('')
    try {
      await action()
      onChanged()
      metrics.reload()
      history.reload()
    } catch (problem) {
      setActionError(problem.message)
    }
    setBusy(false)
  }

  function remove() {
    const name = endpoint.name ?? endpoint.url
    if (window.confirm(`Delete "${name}" and all of its history?`)) {
      setBusy(true)
      // Nothing to reload here: this panel disappears with its endpoint
      api.deleteEndpoint(id).then(onChanged, (problem) => {
        setActionError(problem.message)
        setBusy(false)
      })
    }
  }

  const data = metrics.data
  const error = actionError || metrics.error || history.error

  return (
    <section className="detail" aria-label="Endpoint details">
      <div className="section-head">
        <div>
          <h2>{endpoint.name ?? 'Unnamed endpoint'}</h2>
          <p className="muted url">{endpoint.url}</p>
        </div>
        <div className="actions">
          <button disabled={busy} onClick={() => run(() => api.checkNow(id))}>
            {busy ? 'Working…' : 'Check now'}
          </button>
          <button disabled={busy}
            onClick={() => run(() => api.updateEndpoint(id, { is_active: !endpoint.is_active }))}>
            {endpoint.is_active ? 'Pause' : 'Resume'}
          </button>
          <button onClick={() => setEditing(!editing)}>{editing ? 'Close' : 'Edit'}</button>
          <button className="danger" disabled={busy} onClick={remove}>Delete</button>
        </div>
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {editing && (
        <EndpointForm endpoint={endpoint} onSaved={() => { setEditing(false); onChanged() }} />
      )}

      {!data && !metrics.error && <p className="muted">Loading…</p>}
      {data && data.current.total_checks === 0 && (
        <p className="empty">No checks in this time range. Choose a longer range or press “Check now”.</p>
      )}
      {data && data.current.total_checks > 0 && (
        <div className="charts">
          <LatencyChart series={data.series} hours={data.hours} limit={endpoint.latency_threshold_ms} />
          <ChecksChart series={data.series} hours={data.hours} />
        </div>
      )}

      {data && (
        <>
          <h3>Compared with the period before</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Measure</th>
                  <th className="number">This period</th>
                  <th className="number">Period before</th>
                  <th>Change</th>
                </tr>
              </thead>
              <tbody>
                {ROWS.map(({ key, label, format, unit, better }) => (
                  <tr key={key}>
                    <td>{label}</td>
                    <td className="number">{format(data.current[key])}</td>
                    <td className="number">{format(data.previous[key])}</td>
                    <td>
                      <Change now={data.current[key]} before={data.previous[key]}
                        unit={unit} higherIsBetter={better} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <div className="section-head">
        <h3>Latest checks</h3>
        <label className="inline">
          Show
          <select value={limit} onChange={(event) => setLimit(Number(event.target.value))}>
            {[10, 25, 50, 100].map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
      </div>
      {history.data?.history.length > 0
        ? <ResultsTable results={history.data.history} />
        : <p className="muted">No checks stored yet.</p>}
    </section>
  )
}
