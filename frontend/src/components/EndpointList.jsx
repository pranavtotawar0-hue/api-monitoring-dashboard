import { CheckStrip, StatusBadge } from './Status.jsx'
import { formatAgo, formatMs } from '../format.js'

export default function EndpointList({ endpoints, selectedId, onSelect }) {
  if (endpoints.length === 0) {
    return <p className="empty">Add an endpoint to start checking it automatically.</p>
  }

  return (
    <ul className="endpoint-list">
      {endpoints.map((endpoint) => (
        <li key={endpoint.endpoint_id}>
          <button
            className="endpoint"
            aria-pressed={endpoint.endpoint_id === selectedId}
            onClick={() => onSelect(endpoint.endpoint_id)}
          >
            <span className="endpoint-name">{endpoint.name ?? endpoint.url}</span>
            <StatusBadge status={endpoint.is_active ? endpoint.status : 'paused'} />
            <CheckStrip checks={endpoint.recent} />
            <span className="muted">
              {endpoint.checked_at
                ? `${endpoint.status_code ? formatMs(endpoint.latency_ms) : endpoint.error}, ${formatAgo(endpoint.checked_at)}`
                : 'Not checked yet'}
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}
