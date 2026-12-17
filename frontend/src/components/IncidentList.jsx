import { useCallback, useState } from 'react'
import { api } from '../api.js'
import { useApi } from '../useApi.js'
import { formatDuration, formatTime } from '../format.js'

const TYPES = { downtime: 'Downtime', latency: 'High latency', error_rate: 'High error rate' }

export default function IncidentList({ endpoints }) {
  const [status, setStatus] = useState('all')
  const [endpointId, setEndpointId] = useState('')
  const { data, error } = useApi(
    useCallback(() => api.incidents(status, endpointId), [status, endpointId]),
  )

  return (
    <section>
      <div className="section-head">
        <h2>Incident history</h2>
        <div className="actions">
          <select aria-label="Incident status" value={status}
            onChange={(event) => setStatus(event.target.value)}>
            <option value="all">Open and cleared</option>
            <option value="open">Open only</option>
            <option value="cleared">Cleared only</option>
          </select>
          <select aria-label="Endpoint" value={endpointId}
            onChange={(event) => setEndpointId(event.target.value)}>
            <option value="">All endpoints</option>
            {endpoints.map((item) => (
              <option key={item.endpoint_id} value={item.endpoint_id}>{item.name ?? item.url}</option>
            ))}
          </select>
        </div>
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {data?.length === 0 && <p className="empty">No incidents match. That is good news.</p>}
      {data?.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>State</th><th>Endpoint</th><th>Problem</th><th>Details</th>
                <th>Detected</th><th>Cleared</th><th>Lasted</th>
              </tr>
            </thead>
            <tbody>
              {data.map((incident) => (
                <tr key={incident.incident_id}>
                  <td>
                    {incident.cleared_at
                      ? <span className="status">✓ Cleared</span>
                      : <span className="status status-down">✕ Open</span>}
                  </td>
                  <td>{incident.name ?? incident.url}</td>
                  <td>{TYPES[incident.incident_type]}</td>
                  <td>{incident.message}</td>
                  <td>{formatTime(incident.detected_at)}</td>
                  <td>{incident.cleared_at ? formatTime(incident.cleared_at) : 'Not yet'}</td>
                  <td>{formatDuration(incident.detected_at, incident.cleared_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
