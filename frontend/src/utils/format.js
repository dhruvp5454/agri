const CURRENCY = 'INR'

export function money(value, { compact = false } = {}) {
  if (value === null || value === undefined || value === '' || Number.isNaN(Number(value))) return '—'
  const num = Number(value)
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: CURRENCY,
    maximumFractionDigits: compact ? 0 : 2,
    notation: compact && Math.abs(num) >= 100000 ? 'compact' : 'standard',
  }).format(num)
}

export function num(value, digits = 2) {
  if (value === null || value === undefined || value === '' || Number.isNaN(Number(value))) return '—'
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: digits }).format(Number(value))
}

export function percent(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  return `${Number(value).toFixed(digits)}%`
}

export function dateOnly(value) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value)
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

export function dateTime(value) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value)
  return d.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
}

export function relativeTime(value) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value)
  const diff = (d.getTime() - Date.now()) / 1000
  const abs = Math.abs(diff)
  const rtf = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })
  if (abs < 60) return rtf.format(Math.round(diff), 'second')
  if (abs < 3600) return rtf.format(Math.round(diff / 60), 'minute')
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), 'hour')
  if (abs < 2592000) return rtf.format(Math.round(diff / 86400), 'day')
  return rtf.format(Math.round(diff / 2592000), 'month')
}

/** today | upcoming | overdue — used for tasks and schedules. */
export function dayStatus(dateValue, { status } = {}) {
  if (!dateValue) return 'undated'
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const d = new Date(dateValue)
  d.setHours(0, 0, 0, 0)
  if (status === 'completed') return 'completed'
  if (d.getTime() < today.getTime()) return 'overdue'
  if (d.getTime() === today.getTime()) return 'today'
  return 'upcoming'
}

export function toDateInputValue(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value).slice(0, 10)
  return d.toISOString().slice(0, 10)
}

export function labelsToOptions(labels) {
  return labels.map((l) => (typeof l === 'string' ? { value: l, label: l } : l))
}

export function errorMessage(err, fallback = 'Something went wrong.') {
  return err?.friendly?.message || err?.message || fallback
}

export function fieldErrors(err) {
  return err?.friendly?.errors || {}
}

export function downloadBlob(blob, filename) {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
}
