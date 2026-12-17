// Every call to the backend goes through this file.

const API_URL = import.meta.env.VITE_API_URL ?? ''

async function request(path, options = {}) {
  let response
  try {
    response = await fetch(API_URL + path, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    // fetch only throws when no answer came back at all
    throw new Error('Cannot reach the server. Is the backend running?')
  }

  if (response.status === 204) return null

  const body = await response.json().catch(() => null)
  if (!response.ok) throw new Error(readError(body, response.status))
  return body
}

// FastAPI sends { detail: "text" } for our own errors,
// and { detail: [{ loc, msg }] } when validation fails.
function readError(body, status) {
  if (typeof body?.detail === 'string') return body.detail
  if (Array.isArray(body?.detail)) {
    return body.detail
      .map((item) => `${item.loc.slice(1).join(' ')}: ${item.msg}`)
      .join('. ')
  }
  return `The server answered with status ${status}`
}

const send = (method, body) => ({ method, body: JSON.stringify(body) })

export const api = {
  overview: (hours) => request(`/overview?hours=${hours}`),
  endpoints: () => request('/endpoints'),
  createEndpoint: (data) => request('/endpoints', send('POST', data)),
  updateEndpoint: (id, changes) => request(`/endpoints/${id}`, send('PATCH', changes)),
  deleteEndpoint: (id) => request(`/endpoints/${id}`, { method: 'DELETE' }),
  checkNow: (id) => request(`/endpoints/${id}/check`, { method: 'POST' }),
  metrics: (id, hours) => request(`/endpoints/${id}/metrics?hours=${hours}`),
  history: (url, limit) =>
    request(`/monitor/history?url=${encodeURIComponent(url)}&limit=${limit}`),
  incidents: (status, endpointId) =>
    request(`/incidents?status=${status}${endpointId ? `&endpoint_id=${endpointId}` : ''}`),
  checkOnce: (url) => request('/monitor', send('POST', { url })),
  checkBatch: (urls) => request('/monitor/batch', send('POST', { urls })),
}
