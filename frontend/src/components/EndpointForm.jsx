import { useState } from 'react'
import { api } from '../api.js'

const DEFAULTS = {
  name: '',
  url: '',
  interval_seconds: 60,
  latency_threshold_ms: 1500,
  error_rate_threshold: 20,
}

// Used for both adding and editing. Pass `endpoint` to edit it.
export default function EndpointForm({ endpoint, onSaved }) {
  const [form, setForm] = useState(
    endpoint ? { ...endpoint, name: endpoint.name ?? '' } : DEFAULTS,
  )
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const change = (event) => setForm({ ...form, [event.target.name]: event.target.value })

  async function submit(event) {
    event.preventDefault() // stop the browser from reloading the page
    setSaving(true)
    setError('')
    const settings = {
      name: form.name.trim(),
      interval_seconds: Number(form.interval_seconds),
      latency_threshold_ms: Number(form.latency_threshold_ms),
      error_rate_threshold: Number(form.error_rate_threshold),
    }
    try {
      const saved = endpoint
        ? await api.updateEndpoint(endpoint.endpoint_id, settings)
        : await api.createEndpoint({ ...settings, url: form.url.trim() })
      onSaved(saved)
    } catch (problem) {
      setError(problem.message)
      setSaving(false)
    }
  }

  return (
    <form className="panel form" onSubmit={submit}>
      <label>
        Name
        <input name="name" value={form.name} onChange={change} required maxLength={100} />
      </label>
      {!endpoint && (
        <label>
          URL
          <input name="url" type="url" value={form.url} onChange={change} required
            placeholder="https://api.example.com/health" />
        </label>
      )}
      <div className="form-row">
        <label>
          Check every (seconds)
          <input name="interval_seconds" type="number" min="10" max="86400" required
            value={form.interval_seconds} onChange={change} />
        </label>
        <label>
          Slow above (ms)
          <input name="latency_threshold_ms" type="number" min="1" max="60000" required
            value={form.latency_threshold_ms} onChange={change} />
        </label>
        <label>
          Error limit (%)
          <input name="error_rate_threshold" type="number" min="0" max="100" step="any" required
            value={form.error_rate_threshold} onChange={change} />
        </label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" disabled={saving}>
        {saving ? 'Saving…' : endpoint ? 'Save changes' : 'Add endpoint'}
      </button>
    </form>
  )
}
