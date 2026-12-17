import { useCallback, useState } from 'react'
import { api } from './api.js'
import { useApi } from './useApi.js'
import Summary from './components/Summary.jsx'
import EndpointList from './components/EndpointList.jsx'
import EndpointForm from './components/EndpointForm.jsx'
import EndpointDetail from './components/EndpointDetail.jsx'
import IncidentList from './components/IncidentList.jsx'
import QuickCheck from './components/QuickCheck.jsx'

const RANGES = [
  { hours: 1, label: 'Last hour' },
  { hours: 6, label: 'Last 6 hours' },
  { hours: 24, label: 'Last 24 hours' },
  { hours: 168, label: 'Last 7 days' },
  { hours: 720, label: 'Last 30 days' },
]

const VIEWS = { endpoints: 'Endpoints', incidents: 'Incidents', check: 'Quick check' }

export default function App() {
  const [view, setView] = useState('endpoints')
  const [hours, setHours] = useState(24)
  const [selectedId, setSelectedId] = useState(null)
  const [adding, setAdding] = useState(false)

  const endpoints = useApi(api.endpoints)
  const overview = useApi(useCallback(() => api.overview(hours), [hours]))

  const list = endpoints.data ?? []
  const selected = list.find((item) => item.endpoint_id === selectedId) ?? list[0]
  const openIncidents = list.reduce((sum, item) => sum + item.open_incidents, 0)

  function refresh() {
    endpoints.reload()
    overview.reload()
  }

  return (
    <div className="page">
      <header className="topbar">
        <h1>API Monitoring Dashboard</h1>
        <nav aria-label="Views">
          {Object.entries(VIEWS).map(([key, label]) => (
            <button
              key={key}
              className="tab"
              aria-current={view === key ? 'page' : undefined}
              onClick={() => setView(key)}
            >
              {label}
              {key === 'incidents' && openIncidents > 0 && (
                <span className="count">{openIncidents} open</span>
              )}
            </button>
          ))}
        </nav>
        <select
          aria-label="Time range"
          value={hours}
          onChange={(event) => setHours(Number(event.target.value))}
        >
          {RANGES.map((range) => (
            <option key={range.hours} value={range.hours}>{range.label}</option>
          ))}
        </select>
      </header>

      {endpoints.error && <p className="error" role="alert">{endpoints.error}</p>}

      <main>
        {view === 'endpoints' && (
          <>
            <Summary data={overview.data} endpoints={list} />
            <div className="columns">
              <section aria-label="Monitored endpoints">
                <div className="section-head">
                  <h2>Endpoints</h2>
                  <button onClick={() => setAdding(!adding)}>
                    {adding ? 'Close' : 'Add endpoint'}
                  </button>
                </div>
                {adding && (
                  <EndpointForm
                    onSaved={(endpoint) => {
                      setAdding(false)
                      setSelectedId(endpoint.endpoint_id)
                      refresh()
                    }}
                  />
                )}
                {endpoints.data && (
                  <EndpointList
                    endpoints={list}
                    selectedId={selected?.endpoint_id}
                    onSelect={setSelectedId}
                  />
                )}
                {!endpoints.data && !endpoints.error && <p className="muted">Loading…</p>}
              </section>
              {selected && (
                <EndpointDetail
                  // A new key resets the panel when another endpoint is chosen
                  key={selected.endpoint_id}
                  endpoint={selected}
                  hours={hours}
                  onChanged={refresh}
                />
              )}
            </div>
          </>
        )}
        {view === 'incidents' && <IncidentList endpoints={list} />}
        {view === 'check' && <QuickCheck onChecked={refresh} />}
      </main>
    </div>
  )
}
