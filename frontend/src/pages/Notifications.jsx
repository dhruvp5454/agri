import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Bell, BellRing, CheckCheck, CheckCircle2, ExternalLink, Trash2 } from 'lucide-react'
import { notifications } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  Loading,
  PageHeader,
  Select,
} from '../components/ui'
import { NOTIFICATION_CATEGORIES } from '../utils/constants'
import { dateTime, errorMessage, relativeTime } from '../utils/format'

const CATEGORY_TONES = {
  task: 'info',
  order: 'success',
  booking: 'warning',
  weather: 'warning',
  planner: 'info',
  system: 'neutral',
  general: 'neutral',
}

export default function Notifications() {
  const toast = useToast()
  const navigate = useNavigate()
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [category, setCategory] = useState('')
  const [clearConfirmOpen, setClearConfirmOpen] = useState(false)
  const [busyId, setBusyId] = useState(null)
  const [bulkBusy, setBulkBusy] = useState(false)
  const [clearBusy, setClearBusy] = useState(false)

  const params = useMemo(
    () => ({ unread_only: unreadOnly ? 'true' : undefined, category: category || undefined, page_size: 100 }),
    [unreadOnly, category],
  )

  const listRes = useApi(() => notifications.list(params), [params])
  const countRes = useApi(() => notifications.unreadCount(), [])
  const unread = countRes.data?.count ?? 0

  const rows = listRes.data?.results ?? []

  function refresh() {
    listRes.reload()
    countRes.reload()
  }

  async function markRead(id) {
    setBusyId(id)
    try {
      await notifications.markRead(id)
      refresh()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function openNotification(notification) {
    if (!notification.is_read) markRead(notification.id)
    const link = notification.link
    if (!link) return
    if (link.startsWith('http')) {
      window.open(link, '_blank', 'noopener,noreferrer')
    } else {
      navigate(link)
    }
  }

  async function markAllRead() {
    setBulkBusy(true)
    try {
      const result = await notifications.markAllRead()
      toast.success(`Marked ${result?.updated ?? 0} notification${result?.updated === 1 ? '' : 's'} as read.`)
      refresh()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBulkBusy(false)
    }
  }

  async function clearRead() {
    setClearBusy(true)
    try {
      const result = await notifications.clearRead()
      toast.success(`Removed ${result?.deleted ?? 0} read notification${result?.deleted === 1 ? '' : 's'}.`)
      setClearConfirmOpen(false)
      refresh()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setClearBusy(false)
    }
  }

  const filtersActive = unreadOnly || Boolean(category)

  return (
    <div>
      <PageHeader
        title="Notifications"
        description="Task, order, booking, weather and system alerts in one place."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Notifications' }]}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" icon={CheckCheck} onClick={markAllRead} loading={bulkBusy} disabled={unread === 0}>
              Mark all read
            </Button>
            <Button variant="danger" icon={Trash2} onClick={() => setClearConfirmOpen(true)}>
              Clear read
            </Button>
          </div>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card>
          <div className="flex items-center gap-3">
            <span className="grid h-11 w-11 place-items-center rounded-xl bg-forest-50 text-forest-700">
              <BellRing size={20} aria-hidden="true" />
            </span>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Unread</p>
              <p className="mt-1 text-2xl font-bold text-forest-900">{countRes.loading ? '…' : unread}</p>
            </div>
          </div>
        </Card>
      </div>

      <Card title="Inbox">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <div
            role="group"
            aria-label="Read filter"
            className="flex rounded-xl bg-cream-100 p-1"
          >
            <button
              type="button"
              aria-pressed={!unreadOnly}
              onClick={() => setUnreadOnly(false)}
              className={`rounded-lg px-3.5 py-1.5 text-sm font-semibold transition ${!unreadOnly ? 'bg-white text-forest-800 shadow-card' : 'text-forest-500 hover:text-forest-700'}`}
            >
              All
            </button>
            <button
              type="button"
              aria-pressed={unreadOnly}
              onClick={() => setUnreadOnly(true)}
              className={`rounded-lg px-3.5 py-1.5 text-sm font-semibold transition ${unreadOnly ? 'bg-white text-forest-800 shadow-card' : 'text-forest-500 hover:text-forest-700'}`}
            >
              Unread{unread > 0 ? ` (${unread})` : ''}
            </button>
          </div>
          <Field label="Category" className="w-48">
            <Select value={category} onChange={(e) => setCategory(e.target.value)} placeholder="All categories" options={NOTIFICATION_CATEGORIES} />
          </Field>
        </div>

        {listRes.loading ? (
          <Loading label="Loading notifications…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Bell}
            title={filtersActive ? 'Nothing matches these filters' : 'You are all caught up'}
            message={
              filtersActive
                ? 'Try switching to All or clearing the category filter.'
                : 'New tasks, orders, bookings and weather alerts will show up here.'
            }
            action={filtersActive ? <Button variant="secondary" onClick={() => { setUnreadOnly(false); setCategory('') }}>Clear filters</Button> : undefined}
          />
        ) : (
          <ul className="divide-y divide-forest-100">
            {rows.map((n) => {
              const clickable = Boolean(n.link)
              return (
                <li key={n.id} className={`flex flex-wrap items-start gap-3 py-3 ${!n.is_read ? 'bg-cream-50' : ''}`}>
                  <span
                    className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${n.is_read ? 'bg-forest-200' : 'bg-harvest-500'}`}
                    aria-hidden="true"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className={`font-semibold text-forest-900 ${clickable ? 'cursor-pointer hover:underline' : ''}`} onClick={() => openNotification(n)}>
                        {n.title}
                      </p>
                      <Badge tone={CATEGORY_TONES[n.category] || 'neutral'}>{n.category_display || n.category}</Badge>
                    </div>
                    {n.message && <p className="mt-1 whitespace-pre-line text-sm text-forest-600">{n.message}</p>}
                    <p className="mt-1 text-xs text-forest-500" title={dateTime(n.created_at)}>
                      {relativeTime(n.created_at)}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    {clickable && (
                      <Button variant="ghost" icon={ExternalLink} onClick={() => openNotification(n)} aria-label={`Open ${n.title}`}>
                        Open
                      </Button>
                    )}
                    {!n.is_read && (
                      <Button variant="ghost" icon={CheckCircle2} onClick={() => markRead(n.id)} loading={busyId === n.id} aria-label={`Mark ${n.title} as read`}>
                        Mark read
                      </Button>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </Card>

      <ConfirmDialog
        open={clearConfirmOpen}
        title="Clear all read notifications?"
        message="Every notification you have already read will be permanently deleted. Unread notifications are kept. This cannot be undone."
        confirmLabel="Clear read"
        loading={clearBusy}
        onConfirm={clearRead}
        onCancel={() => setClearConfirmOpen(false)}
      />
    </div>
  )
}
