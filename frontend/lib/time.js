/**
 * The API sends UTC times without a zone ("2026-12-23T14:49:09"). A browser
 * would read those as local time, so a zone is added before parsing.
 */
export function parseTime(value) {
  if (!value) return null
  const text = String(value)
  const d = new Date(/T/.test(text) && !/(Z|[+-]\d\d:?\d\d)$/i.test(text) ? `${text}Z` : text)
  return Number.isNaN(d.getTime()) ? null : d
}

/** "23 Dec 2026" */
export function formatDate(value) {
  return parseTime(value)?.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) || ''
}

/** "23 Dec 2026, 8:19 pm" */
export function formatDateTime(value) {
  return parseTime(value)?.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) || ''
}

/** "Just now", "5m ago", "1h ago", "Yesterday", "3d ago", then "12 Jul". */
export function formatRelativeTime(value) {
  const d = parseTime(value)
  if (!d) return ''
  const minutes = Math.floor((Date.now() - d) / 60000)
  if (minutes < 1) return 'Just now'
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  if (days === 1) return 'Yesterday'
  if (days < 7) return `${days}d ago`
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
}
