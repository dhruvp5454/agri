import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Inbox,
  Loader2,
  RefreshCw,
  ServerCrash,
  X,
} from 'lucide-react'
import { useLanguage } from '../i18n/LanguageContext'

/**
 * Chrome-level translation. The glossary holds UI labels (card headings, buttons,
 * statuses), so a plain string that is not in it - a farm name, a number, a sentence
 * from the API - renders exactly as written. Pages opt in by using these components.
 */
function useChrome() {
  const { t } = useLanguage()
  return (value) => (typeof value === 'string' ? t(value) : value)
}

/* ------------------------------------------------------------------ Buttons */

const VARIANTS = {
  primary: 'btn-primary',
  secondary: 'btn-secondary',
  ghost: 'btn-ghost',
  danger: 'btn-danger',
}

export function Button({ variant = 'primary', loading = false, icon: Icon, children, className = '', disabled, ...rest }) {
  const tr = useChrome()
  return (
    <button
      type="button"
      disabled={disabled || loading}
      className={`${VARIANTS[variant] || VARIANTS.primary} ${className}`}
      {...rest}
    >
      {loading ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : Icon ? <Icon size={16} aria-hidden="true" /> : null}
      {tr(children)}
    </button>
  )
}

export function LinkButton({ to, variant = 'primary', icon: Icon, children, className = '', ...rest }) {
  const tr = useChrome()
  return (
    <Link to={to} className={`${VARIANTS[variant] || VARIANTS.primary} ${className}`} {...rest}>
      {Icon ? <Icon size={16} aria-hidden="true" /> : null}
      {tr(children)}
    </Link>
  )
}

/* -------------------------------------------------------------------- Cards */

export function Card({ title, subtitle, action, children, className = '', bodyClassName = '' }) {
  const tr = useChrome()
  return (
    <section className={`card ${className}`}>
      {(title || action) && (
        <header className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div>
            {title && <h2 className="card-title">{tr(title)}</h2>}
            {subtitle && <p className="card-subtitle">{tr(subtitle)}</p>}
          </div>
          {action}
        </header>
      )}
      <div className={bodyClassName}>{children}</div>
    </section>
  )
}

const STAT_TONES = {
  forest: { wrap: 'bg-forest-50 text-forest-700', accent: 'text-forest-500' },
  earth: { wrap: 'bg-earth-100 text-earth-700', accent: 'text-earth-500' },
  harvest: { wrap: 'bg-cream-100 text-harvest-600', accent: 'text-harvest-500' },
  danger: { wrap: 'bg-red-50 text-red-700', accent: 'text-red-500' },
}

export function StatCard({ label, value, hint, icon: Icon, tone = 'forest', to }) {
  const tr = useChrome()
  const colours = STAT_TONES[tone] || STAT_TONES.forest
  const body = (
    // The root carries the accent colour because .tile::after draws its rule with currentColor.
    <div className={`tile ${colours.accent}`}>
      <div className="flex items-start gap-3">
        {Icon && (
          <span className={`tile-icon ${colours.wrap}`}>
            <Icon size={18} aria-hidden="true" />
          </span>
        )}
        <div className="min-w-0 flex-1">
          <p className="tile-label">{tr(label)}</p>
          <p className="tile-value">{value ?? '—'}</p>
          {hint && <p className="tile-hint">{tr(hint)}</p>}
        </div>
      </div>
    </div>
  )
  return to ? (
    <Link to={to} className="block rounded-xl2">
      {body}
    </Link>
  ) : (
    body
  )
}

/* ------------------------------------------------------------------- Badges */

const BADGE_TONES = {
  neutral: 'bg-cream-100 text-forest-700 border-cream-300',
  success: 'bg-forest-100 text-forest-800 border-forest-200',
  warning: 'bg-cream-100 text-harvest-600 border-harvest-400/40',
  danger: 'bg-red-50 text-red-700 border-red-200',
  info: 'bg-forest-50 text-forest-700 border-forest-200',
}

export function Badge({ tone = 'neutral', children, className = '' }) {
  const tr = useChrome()
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${BADGE_TONES[tone] || BADGE_TONES.neutral} ${className}`}
    >
      {tr(children)}
    </span>
  )
}

/** Maps common AgriSathi statuses to a colour without each page repeating it. */
const STATUS_TONES = {
  active: 'success',
  available: 'success',
  approved: 'success',
  completed: 'success',
  accepted: 'success',
  published: 'success',
  scheduled: 'info',
  in_progress: 'info',
  planned: 'info',
  pending: 'warning',
  requested: 'warning',
  partially_sold: 'warning',
  in_transit: 'info',
  delivered: 'success',
  stored: 'info',
  released: 'success',
  quoted: 'info',
  reserved: 'warning',
  sold: 'success',
  done: 'success',
  open: 'warning',
  resolved: 'success',
  pending_user: 'warning',
  closed: 'neutral',
  left: 'neutral',
  overdue: 'danger',
  cancelled: 'danger',
  rejected: 'danger',
  sold_out: 'danger',
  removed: 'danger',
  maintenance: 'warning',
  harvested: 'neutral',
  cancelled_crop: 'neutral',
  partial: 'warning',
  registered: 'info',
  unavailable: 'warning',
  draft: 'neutral',
  acknowledged: 'info',
  submitted: 'info',
  under_review: 'warning',
  settled: 'success',
  declined: 'danger',
  withdrawn: 'neutral',
  renewal_due: 'warning',
  lapsed: 'danger',
}

export function StatusBadge({ status, label }) {
  if (!status) return <span className="text-sm text-forest-400">—</span>
  return <Badge tone={STATUS_TONES[status] || 'neutral'}>{(label || status).replace(/_/g, ' ')}</Badge>
}

/* -------------------------------------------------------------------- Forms */

export function Field({ label, htmlFor, error, hint, required, children, className = '' }) {
  const tr = useChrome()
  return (
    <div className={className}>
      {label && (
        <label className="label" htmlFor={htmlFor}>
          {tr(label)}
          {required && <span className="ml-0.5 text-red-600">*</span>}
        </label>
      )}
      {children}
      {hint && !error && <p className="field-hint">{tr(hint)}</p>}
      {error && (
        <p className="mt-1 text-xs font-medium text-red-600" role="alert">
          {Array.isArray(error) ? error.join(', ') : String(error)}
        </p>
      )}
    </div>
  )
}

export function TextInput({ id, error, className = '', placeholder, ...rest }) {
  const tr = useChrome()
  return (
    <input
      id={id}
      className={`input ${error ? 'border-red-400' : ''} ${className}`}
      aria-invalid={Boolean(error)}
      placeholder={tr(placeholder)}
      {...rest}
    />
  )
}

export function TextArea({ id, error, rows = 4, className = '', placeholder, ...rest }) {
  const tr = useChrome()
  return (
    <textarea
      id={id}
      rows={rows}
      className={`input ${error ? 'border-red-400' : ''} ${className}`}
      aria-invalid={Boolean(error)}
      placeholder={tr(placeholder)}
      {...rest}
    />
  )
}

export function Select({ id, error, options = [], placeholder, className = '', ...rest }) {
  const tr = useChrome()
  return (
    <select
      id={id}
      className={`input ${error ? 'border-red-400' : ''} ${className}`}
      aria-invalid={Boolean(error)}
      {...rest}
    >
      {placeholder && <option value="">{tr(placeholder)}</option>}
      {options.map((opt) => {
        const value = typeof opt === 'object' ? opt.value : opt
        const label = typeof opt === 'object' ? opt.label : opt
        return (
          <option key={value} value={value}>
            {tr(label)}
          </option>
        )
      })}
    </select>
  )
}

export function Checkbox({ id, label, className = '', ...rest }) {
  const tr = useChrome()
  return (
    <label className={`flex items-center gap-2 text-sm text-forest-700 ${className}`}>
      <input id={id} type="checkbox" className="h-4 w-4 rounded border-forest-300 text-forest-700" {...rest} />
      {tr(label)}
    </label>
  )
}

export function FormErrors({ errors }) {
  const general = errors?.non_field_errors || errors?.detail
  if (!general) return null
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
      {Array.isArray(general) ? general.join(' ') : String(general)}
    </div>
  )
}

/* -------------------------------------------------------------------- Table */

export function Table({ columns, rows, rowKey = (row, i) => row.id ?? i, actions, emptyMessage = 'No records yet.' }) {
  const tr = useChrome()
  if (!rows?.length) return <EmptyState icon={Inbox} title="Nothing here yet" message={emptyMessage} />
  return (
    <div className="table-wrap">
      <table className="min-w-full divide-y divide-forest-100">
        <caption className="sr-only">{tr('Data table')}</caption>
        <thead className="bg-cream-50">
          <tr>
            {columns.map((col) => (
              <th key={col.key} scope="col" className={`th ${col.align === 'right' ? 'text-right' : ''}`}>
                {tr(col.header)}
              </th>
            ))}
            {actions && <th scope="col" className="th text-right">{tr('Actions')}</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-forest-100 bg-white">
          {rows.map((row, i) => (
            <tr key={rowKey(row, i)} className="hover:bg-forest-50/50">
              {columns.map((col) => (
                <td key={col.key} className={`td ${col.align === 'right' ? 'text-right' : ''}`}>
                  {col.render ? col.render(row, i) : String(row[col.key] ?? '—')}
                </td>
              ))}
              {actions && <td className="td text-right">{actions(row, i)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/* ------------------------------------------------------------------- States */

export function Loading({ label = 'Loading…', rows = 3 }) {
  const tr = useChrome()
  return (
    <div className="space-y-3" role="status" aria-live="polite">
      <div className="flex items-center gap-2 text-sm text-forest-500">
        <Loader2 size={16} className="animate-spin" aria-hidden="true" />
        {tr(label)}
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="skeleton h-14" />
      ))}
    </div>
  )
}

export function EmptyState({ icon: Icon = Inbox, title = 'No data yet', message, action }) {
  const tr = useChrome()
  return (
    <div className="flex flex-col items-center gap-3 rounded-xl2 border border-dashed border-forest-200 bg-cream-50 px-6 py-12 text-center">
      <span className="grid h-12 w-12 place-items-center rounded-full bg-forest-50 text-forest-500">
        <Icon size={22} aria-hidden="true" />
      </span>
      <div>
        <h3 className="text-sm font-semibold text-forest-800">{tr(title)}</h3>
        {message && <p className="mx-auto mt-1 max-w-md text-sm text-forest-500">{tr(message)}</p>}
      </div>
      {action}
    </div>
  )
}

export function ErrorState({ error, onRetry, compact = false }) {
  const unavailable = error?.status === 503 || error?.kind === 'unavailable'
  const Icon = unavailable ? ServerCrash : AlertTriangle
  return (
    <div
      role="alert"
      className={`flex flex-wrap items-center gap-3 rounded-xl2 border px-4 py-3 text-sm ${
        unavailable ? 'border-cream-300 bg-cream-50 text-forest-800' : 'border-red-200 bg-red-50 text-red-800'
      } ${compact ? '' : 'mt-2'}`}
    >
      <Icon size={18} className="shrink-0" aria-hidden="true" />
      <p className="flex-1">
        <span className="font-semibold">{unavailable ? 'Not available right now: ' : ''}</span>
        {error?.message || 'Something went wrong.'}
      </p>
      {onRetry && (
        <Button variant="secondary" icon={RefreshCw} onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  )
}

/* -------------------------------------------------------------------- Modal */

export function Modal({ open, title, onClose, children, footer, size = 'md' }) {
  const panelRef = useRef(null)
  const tr = useChrome()
  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => e.key === 'Escape' && onClose?.()
    document.addEventListener('keydown', onKey)
    panelRef.current?.focus()
    return () => document.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null
  const widths = { sm: 'max-w-sm', md: 'max-w-lg', lg: 'max-w-3xl' }
  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose?.()}>
      <div
        ref={panelRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={title || 'Dialog'}
        className={`modal-panel ${widths[size] || widths.md}`}
      >
        <header className="modal-head">
          <h2 className="card-title">{tr(title)}</h2>
          <button type="button" onClick={onClose} aria-label="Close dialog" className="rounded-lg p-1.5 text-forest-400 transition hover:bg-forest-50 hover:text-forest-700">
            <X size={18} />
          </button>
        </header>
        <div className="modal-body">{children}</div>
        {footer && <footer className="modal-foot">{footer}</footer>}
      </div>
    </div>
  )
}

export function ConfirmDialog({ open, title = 'Are you sure?', message, confirmLabel = 'Delete', loading, onConfirm, onCancel }) {
  return (
    <Modal
      open={open}
      title={title}
      onClose={onCancel}
      size="sm"
      footer={
        <>
          <Button variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
          <Button variant="danger" onClick={onConfirm} loading={loading}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <p className="text-sm text-forest-600">{message}</p>
    </Modal>
  )
}

/* ------------------------------------------------------------------ Page kit */

export function PageHeader({ title, description, breadcrumbs = [], actions }) {
  const tr = useChrome()
  return (
    <header className="page-header">
      {breadcrumbs.length > 0 && (
        <nav aria-label="Breadcrumb" className="breadcrumb mb-2.5">
          {breadcrumbs.map((crumb, i) => (
            <span key={`${crumb.label}-${i}`} className="flex items-center gap-1">
              {crumb.to ? (
                <Link to={crumb.to} className="transition hover:text-forest-700">
                  {tr(crumb.label)}
                </Link>
              ) : (
                <span aria-current="page" className="font-semibold text-forest-700">
                  {tr(crumb.label)}
                </span>
              )}
              {i < breadcrumbs.length - 1 && <ChevronRight size={12} aria-hidden="true" />}
            </span>
          ))}
        </nav>
      )}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="page-title">{tr(title)}</h1>
          {description && <p className="page-lede">{tr(description)}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
    </header>
  )
}

export function Pagination({ page, next, previous, onPage, count }) {
  const tr = useChrome()
  if (count === undefined && !next && !previous) return null
  return (
    <nav aria-label="Pagination" className="mt-4 flex items-center justify-between gap-3 text-sm text-forest-600">
      <span>
        {count !== undefined ? `${count} ${tr(count === 1 ? 'record' : 'records')}` : ''}
      </span>
      <span className="flex items-center gap-2">
        <Button variant="secondary" icon={ChevronLeft} disabled={!previous} onClick={() => onPage(page - 1)}>
          Prev
        </Button>
        <span className="tabular-nums">{tr('Page')} {page}</span>
        <Button variant="secondary" onClick={() => onPage(page + 1)} disabled={!next}>
          Next <ChevronRight size={16} aria-hidden="true" />
        </Button>
      </span>
    </nav>
  )
}

export function Tabs({ tabs, active, onChange }) {
  const tr = useChrome()
  return (
    <div role="tablist" className="tabs mb-5">
      {tabs.map((tab) => {
        const key = tab.value ?? tab.key
        const selected = key === active
        return (
          <button
            key={key}
            role="tab"
            type="button"
            aria-selected={selected}
            onClick={() => onChange(key)}
            className={`tab ${selected ? 'is-active' : ''}`}
          >
            {tr(tab.label)}
          </button>
        )
      })}
    </div>
  )
}
