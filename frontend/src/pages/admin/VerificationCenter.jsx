import { useState } from 'react'
import {
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  FileQuestion,
  Hourglass,
  ShieldAlert,
  XCircle,
} from 'lucide-react'
import { adminpanel } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useList } from '../../hooks/useList'
import { useAdminAccess } from '../../hooks/useAdmin'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ErrorState,
  Field,
  Loading,
  Modal,
  PageHeader,
  Pagination,
  Select,
  StatCard,
  StatusBadge,
  Table,
  Tabs,
  TextInput,
} from '../../components/ui'
import ReasonDialog from './ReasonDialog'
import { dateTime, relativeTime } from '../../utils/format'

const QUEUE_TONES = { awaiting_decision: 'warning', recheck_expired: 'danger' }

const WAITING_WINDOWS = [
  { value: '0', label: 'Waiting any length of time' },
  { value: '7', label: 'Waiting 7 days or longer' },
  { value: '14', label: 'Waiting 14 days or longer' },
  { value: '30', label: 'Waiting 30 days or longer' },
]

function EvidenceChips({ evidence }) {
  if (!evidence?.length) {
    return <span className="text-xs text-forest-300">No work recorded in this role yet</span>
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {evidence.map((row) => (
        <span
          key={row.label}
          className="rounded-md border border-forest-100 bg-white px-1.5 py-0.5 text-[11px] text-forest-600"
        >
          <span className="font-semibold text-forest-700">{row.count}</span> {row.label.toLowerCase()}
        </span>
      ))}
    </div>
  )
}

function GrantDetail({ row, onClose }) {
  return (
    <Modal open title={`${row.username} — ${row.role_label}`} onClose={onClose} size="lg">
      <div className="space-y-4 text-sm">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Account</p>
            <p>{row.email}</p>
            <p>{row.phone || 'no phone on file'}</p>
            <p>
              {row.location || 'no village'} {row.state_name ? `· ${row.state_name}` : ''}
            </p>
            <p className="text-xs text-forest-500">
              Profile {row.profile_completion}% complete ·{' '}
              {row.last_login ? `last seen ${relativeTime(row.last_login)}` : 'never signed in'}
            </p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Grant</p>
            <p>
              Requested {dateTime(row.requested_at)}
              {row.waiting_days !== null ? ` (${row.waiting_days} days waiting)` : ''}
            </p>
            <p>
              <StatusBadge status={row.account_state} /> account state
            </p>
            {row.account_state_reason ? (
              <p className="text-xs text-forest-500">“{row.account_state_reason}”</p>
            ) : null}
            {row.note ? <p className="text-xs text-forest-500">Note: {row.note}</p> : null}
            <p className="text-xs text-forest-500">
              {row.granted_by ? `Granted by ${row.granted_by}` : 'Raised by the account itself'}
            </p>
          </div>
        </div>

        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
            Work already done in this role
          </p>
          <p className="mb-2 text-xs text-forest-500">
            AgriSathi stores no qualification documents, so these live counts are what a decision
            is actually made on. They are evidence of activity, not proof of a certificate.
          </p>
          <EvidenceChips evidence={row.evidence} />
        </div>

        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
            Decision history for this grant
          </p>
          {row.decisions?.length ? (
            <Table
              columns={[
                { key: 'created_at', header: 'When', render: (d) => dateTime(d.created_at) },
                {
                  key: 'decision',
                  header: 'Decision',
                  render: (d) => <Badge tone={d.decision === 'approved' ? 'success' : 'danger'}>{d.decision_display}</Badge>,
                },
                { key: 'reason', header: 'Reason' },
                { key: 'decided_by', header: 'By' },
                {
                  key: 'expires_on',
                  header: 'Expires',
                  render: (d) => d.expires_on || <span className="text-forest-300">no expiry</span>,
                },
              ]}
              rows={row.decisions}
            />
          ) : (
            <p className="text-sm text-forest-400">No decision recorded on this grant yet.</p>
          )}
        </div>
      </div>
    </Modal>
  )
}

function QueueTab({ options }) {
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const [waiting, setWaiting] = useState('0')
  const [dialog, setDialog] = useState(null)
  const [expiry, setExpiry] = useState('')
  const [open, setOpen] = useState(null)

  const queue = useApi(
    () => adminpanel.verifications({ search: search || undefined, role: role || undefined, waiting_at_least: waiting }),
    [search, role, waiting],
  )
  const counts = queue.data?.counts || {}

  async function decide(reason) {
    const { row, decision } = dialog
    const result = await adminpanel.decide(row.id, {
      decision,
      reason,
      expires_at: decision === 'approved' ? expiry || undefined : undefined,
    })
    toast.success(`${row.username} — ${result.decision.decision_display.toLowerCase()}.`)
    setDialog(null)
    setExpiry('')
    queue.reload()
  }

  const rows = queue.data?.results || []

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Awaiting a first decision" value={counts.awaiting_decision ?? '—'} icon={Hourglass} />
        <StatCard label="Credential lapsed" value={counts.recheck_expired ?? '—'} icon={ShieldAlert} />
        <StatCard label="Approved but never reviewed" value={counts.never_reviewed ?? '—'} icon={FileQuestion} />
        <StatCard label="Decisions recorded" value={counts.decisions_recorded ?? '—'} icon={ClipboardCheck} />
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <TextInput
          aria-label="Search the queue by account name"
          placeholder="Account name…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Select
          aria-label="Filter by workspace"
          value={role}
          onChange={(e) => setRole(e.target.value)}
          placeholder="Any workspace"
          options={[{ value: '', label: 'Any workspace' }, ...(options?.verification_workspaces || []).map((w) => ({ value: w.value, label: w.label }))]}
        />
        <Select
          aria-label="Filter by how long the request has waited"
          value={waiting}
          onChange={(e) => setWaiting(e.target.value)}
          options={WAITING_WINDOWS}
        />
      </div>

      {queue.loading ? (
        <Loading label="Reading the approval queue…" rows={5} />
      ) : queue.error ? (
        <ErrorState error={queue.error} onRetry={queue.reload} />
      ) : (
        <Table
          columns={[
            {
              key: 'queue',
              header: 'Queue',
              render: (row) => (
                <Badge tone={QUEUE_TONES[row.queue] || 'neutral'}>
                  {row.queue === 'recheck_expired' ? 'recheck — credential lapsed' : 'awaiting decision'}
                </Badge>
              ),
            },
            {
              key: 'username',
              header: 'Account',
              render: (row) => (
                <div>
                  <p className="font-semibold">{row.username}</p>
                  <p className="text-xs text-forest-400">{row.email}</p>
                </div>
              ),
            },
            {
              key: 'role_label',
              header: 'Workspace asked for',
              render: (row) => (
                <div>
                  <p>{row.role_label.replace(/_/g, ' ')}</p>
                  <p className="text-xs text-forest-400">
                    {row.location || 'village not given'} · profile {row.profile_completion}%
                  </p>
                </div>
              ),
            },
            {
              key: 'waiting_days',
              header: 'Waiting',
              render: (row) => (
                <div>
                  <p className={row.waiting_days >= 14 ? 'font-semibold text-red-700' : 'font-semibold'}>
                    {row.waiting_days ?? '—'} days
                  </p>
                  <p className="text-xs text-forest-400">{relativeTime(row.requested_at)}</p>
                </div>
              ),
            },
            { key: 'evidence', header: 'Evidence on the platform', render: (row) => <EvidenceChips evidence={row.evidence} /> },
            {
              key: 'latest_decision',
              header: 'Last decision',
              render: (row) =>
                row.latest_decision ? (
                  <div>
                    <Badge tone={row.latest_decision.decision === 'approved' ? 'success' : 'danger'}>
                      {row.latest_decision.decision_display}
                    </Badge>
                    <p className="mt-1 text-xs text-forest-400">
                      {row.latest_decision.decided_by} · {relativeTime(row.latest_decision.created_at)}
                    </p>
                  </div>
                ) : (
                  <span className="text-forest-300">never decided</span>
                ),
            },
          ]}
          rows={rows}
          emptyMessage="Nothing is waiting for a decision. Every workspace grant is approved and in date."
          actions={(row) => (
            <div className="flex flex-wrap justify-end gap-1.5">
              <Button variant="ghost" icon={ClipboardCheck} onClick={() => setOpen(row)}>
                Open
              </Button>
              <Button
                variant="secondary"
                icon={CheckCircle2}
                onClick={() => setDialog({ row, decision: 'approved', title: `Approve ${row.username} as ${row.role_label.toLowerCase()}` })}
              >
                Approve
              </Button>
              <Button
                variant="danger"
                icon={XCircle}
                onClick={() => setDialog({ row, decision: 'rejected', title: `Reject ${row.username} for ${row.role_label.toLowerCase()}` })}
              >
                Reject
              </Button>
              <Button
                variant="ghost"
                icon={CalendarClock}
                onClick={() => setDialog({ row, decision: 'recheck_required', title: `Ask ${row.username} for a recheck` })}
              >
                Recheck
              </Button>
            </div>
          )}
        />
      )}

      {open ? <GrantDetail row={open} onClose={() => setOpen(null)} /> : null}

      {dialog ? (
        <ReasonDialog
          open
          title={dialog.title}
          hint={
            dialog.decision === 'approved'
              ? 'An approval opens the workspace for this account. Leave the expiry blank for no time limit, or set a date to require a recheck afterwards.'
              : dialog.decision === 'rejected'
                ? 'The account keeps its other workspaces; it only loses this one. The reason is what the person can be told later.'
                : 'Sends the grant back to the queue so it must be looked at again.'
          }
          confirmLabel={
            dialog.decision === 'approved' ? 'Approve' : dialog.decision === 'rejected' ? 'Reject' : 'Send for recheck'
          }
          tone={dialog.decision === 'approved' ? 'primary' : 'danger'}
          onCancel={() => setDialog(null)}
          onSubmit={decide}
        >
          {dialog.decision === 'approved' ? (
            <Field label="Credentials expire on" htmlFor="expiry" hint="Optional. Any future date.">
              <TextInput
                id="expiry"
                type="date"
                value={expiry}
                min={new Date().toISOString().slice(0, 10)}
                onChange={(e) => setExpiry(e.target.value)}
              />
            </Field>
          ) : null}
        </ReasonDialog>
      ) : null}

    </div>
  )
}

function HistoryTab({ options }) {
  const list = useList((p) => adminpanel.decisionHistory(p), { pageSize: 25 })
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <TextInput
          aria-label="Search decisions by account name"
          placeholder="Account name…"
          value={list.search}
          onChange={(e) => list.setSearch(e.target.value)}
        />
        <Select
          aria-label="Filter decisions"
          value={list.filters.decision ?? ''}
          onChange={(e) => list.setFilter('decision', e.target.value)}
          placeholder="Any decision"
          options={[{ value: '', label: 'Any decision' }, ...(options?.decisions || [])]}
        />
        <Select
          aria-label="Filter decisions by workspace"
          value={list.filters.role ?? ''}
          onChange={(e) => list.setFilter('role', e.target.value)}
          placeholder="Any workspace"
          options={[
            { value: '', label: 'Any workspace' },
            ...(options?.verification_workspaces || []).map((w) => ({ value: w.value, label: w.label })),
          ]}
        />
      </div>

      {list.loading ? (
        <Loading label="Reading the decision history…" rows={5} />
      ) : list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : (
        <Table
          columns={[
            { key: 'created_at', header: 'When', render: (row) => dateTime(row.created_at) },
            { key: 'username_snapshot', header: 'Account' },
            {
              key: 'role_snapshot',
              header: 'Workspace',
              render: (row) => (options?.verification_workspaces || []).find((w) => w.value === row.role_snapshot)?.label || row.role_snapshot,
            },
            {
              key: 'decision',
              header: 'Decision',
              render: (row) => (
                <Badge tone={row.decision === 'approved' ? 'success' : 'danger'}>{row.decision_display}</Badge>
              ),
            },
            { key: 'reason', header: 'Reason given' },
            { key: 'decided_by_label', header: 'Decided by' },
            {
              key: 'expires_on',
              header: 'Expires',
              render: (row) => row.expires_on || <span className="text-forest-300">—</span>,
            },
          ]}
          rows={list.rows}
          emptyMessage="No verification decision has been recorded yet."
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

export default function VerificationCenter() {
  const [tab, setTab] = useState('queue')
  const { options, me, can } = useAdminAccess()

  if (me.loading) return <Loading label="Checking your administrator remits…" rows={4} />
  if (me.error) return <ErrorState error={me.error} onRetry={me.reload} />

  if (!can('can_decide_verifications')) {
    return (
      <div className="page-canvas -m-5 space-y-4 p-5 sm:-m-6 sm:p-6">
        <PageHeader
          title="Verification & approvals"
          description="Approve or reject expert, provider and cooperative accounts."
          breadcrumbs={[{ label: 'Admin' }, { label: 'Verifications' }]}
        />
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          Deciding a verification needs the Operations or Super Admin remit. Your account holds{' '}
          {(me.data?.remit?.tiers || []).map((t) => t.label).join(', ') || 'none'}, so the queue is
          closed here and the server refuses it (HTTP 403) however this page is opened.
        </div>
      </div>
    )
  }

  return (
    <div className="page-canvas -m-5 space-y-5 p-5 sm:-m-6 sm:space-y-6 sm:p-6">
      <PageHeader
        title="Verification & approvals"
        description="Every workspace grant that needs a first decision, plus approved grants whose credentials have lapsed. Rejections, reasons and expiry dates are kept permanently."
        breadcrumbs={[{ label: 'Admin' }, { label: 'Verifications' }]}
      />

      {options.data?.documents_note ? (
        <div className="flex items-start gap-2 rounded-xl border border-forest-100 bg-cream-100/60 p-4 text-sm text-forest-600">
          <FileQuestion size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
          <p>{options.data.documents_note}</p>
        </div>
      ) : null}

      <Card title="Approval centre" subtitle="Approving opens a workspace; rejecting closes that one grant only.">
        <Tabs
          tabs={[
            { value: 'queue', label: 'Queue' },
            { value: 'history', label: 'Decision history' },
          ]}
          active={tab}
          onChange={setTab}
        />
        {tab === 'queue' ? (
          options.loading ? (
            <Loading label="Loading the workspace list from the server…" rows={2} />
          ) : (
            <QueueTab options={options.data} />
          )
        ) : (
          <HistoryTab options={options.data} />
        )}
      </Card>
    </div>
  )
}
