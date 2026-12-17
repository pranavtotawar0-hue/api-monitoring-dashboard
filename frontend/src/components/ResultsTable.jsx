import { formatMs, formatTime } from '../format.js'

// Used for the stored history of one endpoint and for quick-check results.
export default function ResultsTable({ results, showUrl = false }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {showUrl ? <th>URL</th> : <th>Time</th>}
            <th>Result</th>
            <th>Status code</th>
            <th className="number">Latency</th>
            <th>Speed</th>
            <th>Error</th>
          </tr>
        </thead>
        <tbody>
          {results.map((result, index) => (
            <tr key={result.checked_at ?? index}>
              <td className={showUrl ? 'url' : ''}>
                {showUrl ? result.url : formatTime(result.checked_at)}
              </td>
              <td>{result.success ? '● Success' : '✕ Failed'}</td>
              <td>{result.status_code ?? 'No response'}</td>
              <td className="number">{formatMs(result.latency_ms)}</td>
              <td>{result.latency_status}</td>
              <td>{result.error ?? 'None'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
