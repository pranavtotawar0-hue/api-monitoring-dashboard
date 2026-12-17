export const formatMs = (value) =>
  value == null ? 'No data' : `${Math.round(value).toLocaleString()} ms`

export const formatPercent = (value) =>
  value == null ? 'No data' : `${Number(value.toFixed(2))}%`

export const formatTime = (value) =>
  new Date(value).toLocaleString([], {
    day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
  })

export function formatAgo(value) {
  if (!value) return 'never'
  const seconds = Math.max(0, Math.round((Date.now() - new Date(value)) / 1000))
  if (seconds < 60) return `${seconds}s ago`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`
  return `${Math.floor(seconds / 86400)}d ago`
}

export function formatDuration(from, to) {
  const minutes = Math.round((new Date(to ?? Date.now()) - new Date(from)) / 60000)
  if (minutes < 1) return 'under a minute'
  if (minutes < 60) return `${minutes} min`
  const hours = Math.floor(minutes / 60)
  return hours < 24 ? `${hours} h ${minutes % 60} min` : `${Math.floor(hours / 24)} d ${hours % 24} h`
}
