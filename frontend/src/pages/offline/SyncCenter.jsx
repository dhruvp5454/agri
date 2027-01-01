import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  CircleDot,
  Clock,
  CloudUpload,
  Database,
  History,
  Inbox,
  ListChecks,
  Plus,
  RefreshCw,
  Smartphone,
  Trash2,
  Wifi,
  WifiOff,
  XCircle,
} from 'lucide-react'
import { api, buildQuery, unwrapList } from '../../services/api'
import offline from '../../services/offline'
import { useApi } from '../../hooks/useApi'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Loading,
  PageHeader,
  StatCard,
  StatusBadge,
  Table,
  TextArea,
  TextInput,
} from '../../components/ui'

/*
 * Sync center for offline farming mode.
 *
 * The queue you see here is a browser-side list of real AgriSathi API calls. Notes, tasks and
 * records you type while there is no signal are parked locally; "Sync now" replays each one
 * through the same endpoints the online pages use, then records the outcome on the server
 * ledger. This is NOT a service worker and it does NOT make the whole app work offline -
 * it makes the changes you make here survive a dropped connection and land when it returns.
 */

const DAYS_FALLBACK = 30

function isoDaysAgo(days) {
  const d = new Date()
  d.setDate(d.getDate() - days)
  return d.toISOString()
}

function fmtTime(value) {
  if (!value) return '—'
  const d = new Date(value)
  return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
}

const OUTCOME_TONES = {
  applied: 'success',
  'already-applied': 'info',
  rejected: 'warning',
  discarded: 'danger',
  retry: 'warning',
}

function outcomeLabel(outcome) {
  return {
    applied: 'applied',
    'already-applied': 'already synced elsewhere',
    rejected: 'rejected (will retry)',
    discarded: 'dropped after 2 failures',
    retry: 'network error (kept)',
  }[outcome] || outcome
}

/* ----------------------------------------------------- OfflineNotice (for the app header) */

export function OfflineNotice({ pending = 0, online = true, onClick, className = '' }) {
  if (online && !pending) return null
  const Icon = !online ? WifiOff : CloudUpload
  const text = !online
    ? pending > 0
      ? `Offline · ${pending} change${pending === 1 ? '' : 's'} waiting`
      : 'Offline'
    : `${pending} change${pending === 1 ? '' : 's'} to sync`
  const chip = (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold ${!online ? 'border-forest-200 bg-forest-50 text-forest-700' : 'border-harvest-400/40 bg-cream-100 text-harvest-600'}`}>
      <Icon size={14} aria-hidden="true" />
      {text}
    </span>
  )
  if (typeof onClick !== 'function') return chip
  return (
    <button type="button" onClick={onClick} aria-label={text} className={`rounded-full transition hover:opacity-80 ${className}`}>
      {chip}
    </button>
  )
}

/* --------------------------------------------------------------- composer (offline notes) */

function NoteComposer({ onQueued }) {
  const [note, setNote] = useState('')
  const [dueDate, setDueDate] = useState('')

  const canQueue = note.trim().length > 1

  function queueNote(event) {
    event.preventDefault()
    if (!canQueue) return
    const title = note.trim()
    // Park a real POST /tasks/ call. When connectivity returns, "Sync now" fires exactly this
    // request to the same endpoint the Tasks page uses.
    offline.enqueue({
      resource: 'tasks',
      method: 'POST',
      path: '/tasks/',
      label: title,
      payload: {
        title,
        task_type: 'other',
        priority: 'medium',
        due_date: dueDate || isoDaysAgo(0).slice(0, 10),
      },
    })
    setNote('')
    setDueDate('')
    onQueued()
  }

  return (
    <form className="grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end" onSubmit={queueNote}>
      <Field label="Add a note or task to do later" htmlFor="offline-note" hint="Saved on this device. It is only sent to the farm records when you sync.">
        <TextInput id="offline-note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Tie up tomato stakes in plot 2" />
      </Field>
      <Field label="Due (optional)" htmlFor="offline-due" className="w-40">
        <TextInput id="offline-due" type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
      </Field>
      <Button type="submit" icon={Plus} disabled={!canQueue}>Queue locally</Button>
    </form>
  )
}

/* --------------------------------------------------------------------- main page */

export default function SyncCenter() {
  const toast = useToast()
  const [online, setOnline] = useState(() => offline.isOnline())
  const [queue, setQueue] = useState(() => offline.list())
  const [syncing, setSyncing] = useState(false)
  const [syncReport, setSyncReport] = useState(null)

  const refreshQueue = useCallback(() => setQueue(offline.list()), [setQueue])

  useEffect(() => {
    // navigator.onLine flips with the connection; the browser fires online/offline on us.
    setOnline(offline.isOnline())
    const unsubscribe = offline.subscribeConnection(setOnline)
    return unsubscribe
  }, [])

  const stats = useMemo(() => offline.getStats(), [queue])

  const summaryRes = useApi(() => api.get('/offline/summary/').then((r) => r.data), [])
  const batchesRes = useApi(() => api.get(`/offline/batches/?${buildQuery({ page_size: 20 })}`).then((r) => unwrapList(r.data)), [])

  const since = offline.getLastSyncAt() || isoDaysAgo(DAYS_FALLBACK)
  const changesRes = useApi(
    () => api.get(`/offline/changes/?${buildQuery({ since })}`).then((r) => r.data),
    [since],
  )

  async function syncNow() {
    if (syncing) return
    if (offline.pendingCount() === 0) {
      toast.info('Nothing queued to sync.')
      return
    }
    setSyncing(true)
    setSyncReport(null)
    try {
      const report = await offline.flush(api)
      setSyncReport(report)
      if (report.offline) {
        toast.error(report.error || 'Still offline — nothing was sent.')
      } else {
        toast.success(`Synced: ${report.applied} applied, ${report.failed} failed.`)
      }
      refreshQueue()
      summaryRes.reload()
      batchesRes.reload()
      changesRes.reload()
    } catch (err) {
      toast.error((err && err.friendly && err.friendly.message) || 'Sync failed.')
    } finally {
      setSyncing(false)
    }
  }

  function discard(id, label) {
    offline.discard(id)
    refreshQueue()
    toast.info(`Discarded “${label}”.`)
  }

  function discardAll() {
    offline.clearQueue()
    refreshQueue()
    setSyncReport(null)
    toast.info('Queue cleared on this device. Nothing was sent.')
  }

  const batches = batchesRes.data?.results ?? []
  const changes = changesRes.data?.results ?? []

  return (
    <div>
      <PageHeader
        title="Offline sync center"
        description="Notes, tasks and records you type keep working without a signal and sync when it returns. The queue lives on this device; the server keeps a ledger so a replay never applies twice."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Offline' }]}
        actions={
          <Button icon={CloudUpload} onClick={syncNow} loading={syncing} disabled={stats.pending === 0}>
            Sync now{stats.pending > 0 ? ` (${stats.pending})` : ''}
          </Button>
        }
      />

      <div className="mb-6 flex flex-wrap items-center gap-3 rounded-xl2 border border-forest-100 bg-cream-50 px-4 py-3">
        <span className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-sm font-semibold ${online ? 'bg-forest-100 text-forest-800' : 'bg-cream-100 text-harvest-600'}`}>
          {online ? <Wifi size={16} aria-hidden="true" /> : <WifiOff size={16} aria-hidden="true" />}
          {online ? 'Connected' : 'Offline right now'}
        </span>
        <p className="text-sm text-forest-600">
          {online
            ? 'You can sync queued changes to your farm records.'
            : 'Keep typing — changes queue here and are sent automatically when you sync after reconnecting.'}
        </p>
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Waiting to sync" value={stats.pending} hint={stats.discarded ? `${stats.discarded} dropped locally` : 'Queued on this device'} icon={ListChecks} tone={stats.pending ? 'harvest' : 'forest'} />
        <StatCard label="Batches on record" value={summaryRes.data ? summaryRes.data.batches : '—'} icon={Database} hint="Ledger rows the server kept" />
        <StatCard label="Applied so far" value={summaryRes.data ? summaryRes.data.applied : '—'} icon={CheckCircle2} tone="earth" />
        <StatCard label="Last successful sync" value={summaryRes.data && summaryRes.data.last_sync ? fmtTime(summaryRes.data.last_sync) : '—'} hint={summaryRes.data ? summaryRes.data.reason || undefined : undefined} icon={Clock} tone="forest" />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Queue a change on this device" subtitle="Parks a real farm-record request locally; it is only sent when you sync.">
          <NoteComposer onQueued={() => { refreshQueue(); summaryRes.reload() }} />
          <p className="mt-3 text-xs text-forest-500">
            A queued note is a call to the task endpoint. It cannot apply itself — you press Sync now (or the queue waits) until there is a connection.
          </p>
        </Card>

        <Card
          title="This device’s queue"
          subtitle={`${stats.total} item${stats.total === 1 ? '' : 's'} stored locally, ${stats.pending} still owed`}
          action={stats.total > 0 ? <Button variant="ghost" icon={Trash2} onClick={discardAll}>Clear queue</Button> : undefined}
        >
          {queue.length === 0 ? (
            <EmptyState icon={Inbox} title="No queued changes" message="Anything you queue while offline shows up here until it is synced or discarded." />
          ) : (
            <Table
              columns={[
                {
                  key: 'label',
                  header: 'Queued change',
                  render: (i) => (
                    <div>
                      <p className="font-semibold text-forest-900">{i.label}</p>
                      <p className="text-xs text-forest-500">
                        {i.method} {i.path} · queued {fmtTime(i.createdAt)}
                      </p>
                    </div>
                  ),
                },
                {
                  key: 'state',
                  header: 'State',
                  render: (i) =>
                    i.discarded ? (
                      <Badge tone="danger">dropped after {i.failCount} failures</Badge>
                    ) : i.lastStatus && i.lastStatus >= 400 ? (
                      <Badge tone="warning">retry {i.attempts} · last {i.lastStatus}</Badge>
                    ) : (
                      <Badge tone="neutral">waiting</Badge>
                    ),
                },
              ]}
              rows={queue}
              rowKey={(i) => i.id}
              actions={(i) => (
                <button type="button" onClick={() => discard(i.id, i.label)} aria-label={`Discard ${i.label}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={16} />
                </button>
              )}
            />
          )}
        </Card>
      </div>

      {syncReport && (
        <Card className="mt-6" title="Last sync result" subtitle={syncReport.offline ? 'Still offline — nothing was sent.' : `Batch #${syncReport.batchId} · ${syncReport.applied} applied, ${syncReport.failed} failed`}>
          <ul className="divide-y divide-forest-50">
            {syncReport.results.map((r) => (
              <li key={r.id} className="flex items-start justify-between gap-3 py-2">
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium text-forest-900">{r.label}</span>
                  <span className="text-xs text-forest-500">{r.status ? `HTTP ${r.status}` : 'not sent'}{r.error ? ` — ${r.error}` : ''}</span>
                </span>
                <Badge tone={OUTCOME_TONES[r.outcome] || 'neutral'}>{outcomeLabel(r.outcome)}</Badge>
              </li>
            ))}
          </ul>
          {syncReport.results.length === 0 && <p className="text-sm text-forest-500">The queue was empty.</p>}
        </Card>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Server batch history" subtitle="Every queue this account has registered, with the outcomes the server actually recorded.">
          {batchesRes.loading ? (
            <Loading label="Loading batches…" />
          ) : batchesRes.error ? (
            <ErrorState error={batchesRes.error} onRetry={batchesRes.reload} />
          ) : batches.length === 0 ? (
            <EmptyState icon={History} title="No batches yet" message="Once you sync, your device’s queue is recorded on the server here." />
          ) : (
            <Table
              columns={[
                {
                  key: 'device_label',
                  header: 'Batch',
                  render: (b) => (
                    <div>
                      <p className="flex items-center gap-2 font-semibold text-forest-900">
                        <Smartphone size={14} className="text-forest-500" aria-hidden="true" />
                        {b.device_label || 'device'}
                      </p>
                      <p className="text-xs text-forest-500">
                        {b.applied_count}/{b.mutation_count} applied{b.failed_count ? ` · ${b.failed_count} failed` : ''} · {fmtTime(b.requested_at)}
                      </p>
                    </div>
                  ),
                },
                { key: 'status', header: 'Status', render: (b) => <StatusBadge status={b.status} label={b.status_display} /> },
              ]}
              rows={batches}
              rowKey={(b) => b.id}
            />
          )}
        </Card>

        <Card
          title="Changes on your records"
          subtitle={offline.getLastSyncAt() ? `Updated on the server since your last sync (${fmtTime(since)})` : `Recent updates (no sync on this device yet — showing the last ${DAYS_FALLBACK} days)`}
          action={<Button variant="secondary" icon={RefreshCw} onClick={changesRes.reload} loading={changesRes.loading}>Refresh</Button>}
        >
          {changesRes.loading ? (
            <Loading label="Loading changes…" />
          ) : changesRes.error ? (
            <ErrorState error={changesRes.error} onRetry={changesRes.reload} />
          ) : changes.length === 0 ? (
            <EmptyState icon={CircleDot} title="Nothing changed recently" message="Your own tasks, crops, farms and ledger rows that moved since the shown date appear here." />
          ) : (
            <ul className="max-h-80 divide-y divide-forest-50 overflow-y-auto">
              {changes.map((c) => (
                <li key={`${c.resource}-${c.id}`} className="flex items-center justify-between gap-3 py-2">
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium text-forest-900">{c.label || 'Record removed'}</span>
                    <span className="text-xs text-forest-500">
                      {c.resource} #{c.id}{c.updated_at ? ` · ${fmtTime(c.updated_at)}` : ''}
                    </span>
                  </span>
                  {c.deleted ? (
                    <Badge tone="danger"><XCircle size={12} aria-hidden="true" /> removed</Badge>
                  ) : (
                    <Badge tone="info">updated</Badge>
                  )}
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 flex items-center gap-2 text-xs text-forest-500">
            <AlertTriangle size={13} aria-hidden="true" />
            Read-only feed of your own rows, capped at {changesRes.data?.limit ?? 200}. It never shows another farm’s data or your queued note text.
          </p>
        </Card>
      </div>
    </div>
  )
}
