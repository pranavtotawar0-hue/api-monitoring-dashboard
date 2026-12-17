import { useState } from 'react'
import { api } from '../api.js'
import { formatMs, formatPercent } from '../format.js'
import ResultsTable from './ResultsTable.jsx'

// Checks URLs one time. One URL uses POST /monitor, several use POST /monitor/batch.
export default function QuickCheck({ onChecked }) {
  const [text, setText] = useState('')
  const [answer, setAnswer] = useState(null)
  const [error, setError] = useState('')
  const [checking, setChecking] = useState(false)

  const urls = text.split('\n').map((line) => line.trim()).filter(Boolean)

  async function submit(event) {
    event.preventDefault()
    setChecking(true)
    setError('')
    setAnswer(null)
    try {
      setAnswer(
        urls.length === 1
          ? { results: [await api.checkOnce(urls[0])] }
          : await api.checkBatch(urls),
      )
      onChecked()
    } catch (problem) {
      setError(problem.message)
    }
    setChecking(false)
  }

  return (
    <section>
      <h2>Quick check</h2>
      <p className="muted">
        Checks each URL once and saves the result. It does not start automatic monitoring.
      </p>
      <form className="form" onSubmit={submit}>
        <label>
          URLs, one per line
          <textarea rows={5} value={text} onChange={(event) => setText(event.target.value)}
            placeholder={'https://api.github.com\nhttps://example.com'} />
        </label>
        <button className="primary" disabled={checking || urls.length === 0}>
          {checking ? 'Checking…' : urls.length > 1 ? `Check ${urls.length} URLs` : 'Check URL'}
        </button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}
      {answer?.summary && (
        <p className="headline">
          {answer.summary.successful} of {answer.summary.total} succeeded
          {' '}({formatPercent(answer.summary.success_rate)}), average{' '}
          {formatMs(answer.summary.average_latency_ms)}, P95 {formatMs(answer.summary.p95_latency_ms)}
        </p>
      )}
      {answer && <ResultsTable results={answer.results} showUrl />}
    </section>
  )
}
