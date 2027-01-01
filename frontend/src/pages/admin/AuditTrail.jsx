import { useState } from 'react'
import {
  Activity,
  EyeOff,
  RefreshCw,
  ScrollText,
  ShieldAlert,
  ShieldCheck,
  UserX,
} from 'lucide-react'
import { audit } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useList } from '../../hooks/useList'
import {
  Badge,
  Button,
  Card,
  ErrorState,
  Loading,
  PageHeader,
  Pagination,
  Select,
  StatCard,
  Table,
  Tabs,
  TextInput,
} from '../../components/ui'
import { dateTime, relativeTime } from '../../utils/format'

const WINDOWS = [
  { value: '1', label: 'Last 24 hours' },
  { value: '7', label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
  { value: '365', label: 'Last year' },
]

const ACTION_TONES = {
  login: 'success',
  logout: 'neutral',
  login_failed: 'danger',
  register: 'info',
  workspace_switch: 'info',
  workspace_denied: 'danger',
  role_granted: 'warning',
  role_revoked: 'danger',
}

function DetailChips({ detail }) {
  const entries = Object.entries(detail || {})
  if (!entries.length) return <span className="text-sm text-forest-300">—</span>
  return (
    <div className="flex flex-wrap gap-1.5">
      {entries.map(([key, value]) =>
        value === '[redacted]' ? (
          <span
            key={key}
            title="AgriSathi never writes credentials or a person's words into the trail"
            className="inline-flex items-center gap-1 rounded-md border border-forest-100 bg-cream-100 px-1.5 py-0.5 text-[11px] font-semibold text-forest-400"
          >
            <EyeOff size={11} aria-hidden="true" />
            {key}
          </span>
        ) : (
          <span
            key={key}
            className="rounded-md border border-forest-100 bg-white px-1.5 py-0.5 text-[11px] text-forest-600"
          >
            <span className="font-semibold text-forest-500">{key}</span> {String(value)}
          </span>
        ),
      )}
    </div>
  )
}

function TrailTab({ actions }) {
  const list = useList((p) => audit.events(p), {
    initialFilters: { days: '30' },
    pageSize: 25,
  })

  const actionOptions = [{ value: '', label: 'Any action' }, ...(actions?.actions || [])]
  const workspaceOptions = [{ value: '', label: 'Any workspace' }, ...(actions?.workspaces || [])]

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <TextInput
          aria-label="Search the trail by account name"
          placeholder="Account name…"
          value={list.search}
          onChange={(e) => list.setSearch(e.target.value)}
        />
        <Select
          aria-label="Filter by action"
          value={list.filters.action ?? ''}
          onChange={(e) => list.setFilter('action', e.target.value)}
          options={actionOptions}
        />
        <Select
          aria-label="Filter by workspace"
          value={list.filters.workspace ?? ''}
          onChange={(e) => list.setFilter('workspace', e.target.value)}
          options={workspaceOptions}
        />
        <Select
          aria-label="Filter by time window"
          value={list.filters.days ?? '30'}
          onChange={(e) => list.setFilter('days', e.target.value)}
          options={WINDOWS}
        />
      </div>

      {list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : list.loading ? (
        <Loading label="Reading the trail…" rows={5} />
      ) : (
        <Table
          columns={[
            {
              key: 'created_at',
              header: 'When',
              render: (row) => (
                <div>
                  <p className="font-semibold">{dateTime(row.created_at)}</p>
                  <p className="text-xs text-forest-400">{relativeTime(row.created_at)}</p>
                </div>
              ),
            },
            {
              key: 'action',
              header: 'Action',
              render: (row) => (
                <Badge tone={ACTION_TONES[row.action] || 'neutral'}>{row.action_display}</Badge>
              ),
            },
            {
              key: 'actor_name',
              header: 'Who',
              render: (row) => (
                <div>
                  <p className="font-semibold">{row.actor_name}</p>
                  {row.workspace ? (
                    <p className="text-xs text-forest-400">{row.workspace} workspace</p>
                  ) : null}
                </div>
              ),
            },
            {
              key: 'target_name',
              header: 'Whose account',
              render: (row) => row.target_name || <span className="text-forest-300">—</span>,
            },
            { key: 'via_display', header: 'Source' },
            {
              key: 'detail',
              header: 'What changed',
              render: (row) => <DetailChips detail={row.detail} />,
            },
          ]}
          rows={list.rows}
        />
      )}
      <Pagination
        page={list.page}
        next={list.next}
        previous={list.previous}
        onPage={list.setPage}
        count={list.count}
      />
    </div>
  )
}

function CatalogueTab() {
  const [search, setSearch] = useState('')
  const log = useApi(() => audit.adminLog({ search: search || undefined, limit: 150 }), [search])

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <TextInput
          aria-label="Search Django admin changes"
          placeholder="Object or administrator…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="max-w-xs"
        />
        <Button variant="ghost" icon={RefreshCw} onClick={log.reload}>
          Reload
        </Button>
        <p className="text-xs text-forest-400">
          Changes made in Django admin are recorded by Django itself; AgriSathi only reads them.
        </p>
      </div>
      {log.error ? (
        <ErrorState error={log.error} onRetry={log.reload} />
      ) : log.loading ? (
        <Loading label="Reading the catalogue log…" rows={5} />
      ) : (
        <Table
          columns={[
            { key: 'action_time', header: 'When', render: (row) => dateTime(row.action_time) },
            { key: 'user', header: 'Administrator' },
            {
              key: 'model',
              header: 'Record',
              render: (row) => (
                <div>
                  <p className="font-semibold">{row.model}</p>
                  <p className="text-xs text-forest-400">{row.app_label}</p>
                </div>
              ),
            },
            { key: 'object_repr', header: 'Object' },
            { key: 'action', header: 'Change' },
            {
              key: 'change_message',
              header: 'Detail',
              render: (row) =>
                row.change_message === '[content withheld]' ? (
                  <Badge tone="neutral">
                    <ShieldAlert size={12} aria-hidden="true" /> content withheld
                  </Badge>
                ) : (
                  <span className="text-xs">{row.change_message || '—'}</span>
                ),
            },
          ]}
          rows={log.data?.results || []}
          emptyMessage="No catalogue changes recorded yet."
        />
      )}
    </div>
  )
}

export default function AuditTrail() {
  const [tab, setTab] = useState('trail')
  const actions = useApi(() => audit.actions(), [])
  const summary = useApi(() => audit.summary(30), [])

  const data = summary.data || {}

  return (
    <div className="page-canvas -m-5 space-y-5 p-5 sm:-m-6 sm:space-y-6 sm:p-6">
      <PageHeader
        title="Security & audit log"
        description="Who signed in, who was refused a workspace, which privileges changed hands, and what was edited in the catalogue. Credentials and a person's own words are never stored here."
        breadcrumbs={[{ label: 'Admin' }, { label: 'Audit log' }]}
      />

      {summary.error ? <ErrorState error={summary.error} onRetry={summary.reload} compact /> : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Events in window"
          value={data.events ?? '—'}
          hint={`Last ${data.window_days ?? 30} days`}
          icon={Activity}
        />
        <StatCard
          label="Failed sign-ins"
          value={data.failed_sign_ins ?? '—'}
          hint="Wrong credential or unknown account"
          icon={UserX}
        />
        <StatCard
          label="Workspace refusals"
          value={data.workspace_denied ?? '—'}
          hint="Asked for a dashboard they do not hold"
          icon={ShieldAlert}
        />
        <StatCard
          label="Privilege changes"
          value={data.privileged_actions ?? '—'}
          hint="Grants, revokes and refusals"
          icon={ShieldCheck}
        />
      </div>

      <Card
        title="Activity trail"
        subtitle={
          actions.data
            ? `${data.sign_ins ?? 0} sign-ins, ${data.role_grants ?? 0} grants and ${
                data.report_exports ?? 0
              } report exports in the window`
            : 'Loading the filter lists from the server…'
        }
      >
        <Tabs
          tabs={[
            { value: 'trail', label: 'Platform trail' },
            { value: 'catalogue', label: 'Catalogue changes' },
          ]}
          active={tab}
          onChange={setTab}
        />
        {actions.error ? <ErrorState error={actions.error} onRetry={actions.reload} compact /> : null}
        {tab === 'trail' ? (
          actions.loading ? (
            <Loading label="Loading filter options…" rows={2} />
          ) : (
            <TrailTab actions={actions.data} />
          )
        ) : (
          <CatalogueTab />
        )}
      </Card>

      <div className="flex items-start gap-2 rounded-xl border border-forest-100 bg-cream-100/60 p-4 text-sm text-forest-600">
        <ScrollText size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
        <p>
          Rows are append-only: the Django admin surface over this table cannot add, edit or delete
          an event. An origin address is reduced to a one-way hash so a burst of attempts from one
          place is still visible without storing where any individual account logged in from.
        </p>
      </div>
    </div>
  )
}
