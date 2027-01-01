import { useEffect, useMemo, useState } from 'react'
import { CheckCircle2, Hourglass, LogOut, Users, XCircle } from 'lucide-react'
import { memberships } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { themeFor } from '../../layouts/theme'
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  Loading,
  Modal,
  PageHeader,
  Select,
  StatCard,
  StatusBadge,
  Table,
  Tabs,
  TextArea,
} from '../../components/ui'
import { dateOnly, errorMessage, fieldErrors } from '../../utils/format'

const MEMBERSHIP_STATUSES = [
  { value: 'pending', label: 'Awaiting the manager' },
  { value: 'approved', label: 'Approved member' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'left', label: 'No longer a member' },
]

// MEMBERSHIP_DECISIONS in services.py: only a `pending` row may be approved or rejected.
const DECIDABLE = 'pending'
// LEFTABLE in services.py: a member may withdraw a pending request or leave once approved.
const LEFTABLE = ['pending', 'approved']

function DecisionModal({ target, onClose, onDone }) {
  const toast = useToast()
  const [note, setNote] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setNote('')
    setError(null)
  }, [target?.id])

  if (!target) return null
  const { membership, approve } = target
  const errors = fieldErrors(error)
  const statusError = Array.isArray(errors.status) ? errors.status.join(' ') : errors.status

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      if (approve) await memberships.approve(membership.id, note.trim())
      else await memberships.reject(membership.id, note.trim())
      toast.success(approve ? `Approved ${membership.farmer_username}.` : `Rejected ${membership.farmer_username}’s request.`)
      onDone()
    } catch (err) {
      setError(err)
      const fe = fieldErrors(err)
      const detail = Array.isArray(fe.status) ? fe.status[0] : fe.status
      toast.error(detail || errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open onClose={onClose} title={`${approve ? 'Approve' : 'Reject'} ${membership.farmer_username}`} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <div className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
          {membership.farmer_username} → <span className="font-semibold">{membership.cooperative_name}</span>
          {membership.note ? <p className="mt-1 text-xs text-forest-500">Their note: “{membership.note}”</p> : null}
        </div>
        {statusError ? (
          <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700" role="alert">
            {statusError}
          </p>
        ) : null}
        <Field label="Note for the farmer" htmlFor="dec-note" error={errors.note} hint="Optional. Appended to their request note; shown to them when you save.">
          <TextArea id="dec-note" rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        <p className="text-xs text-forest-500">
          {approve
            ? 'Approving stamps the join date as today. Only you (this society’s manager) or an AgriSathi administrator may do this — Django enforces it.'
            : 'Rejecting leaves the join date empty. The farmer is notified.'}
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant={approve ? 'primary' : 'danger'} loading={busy} icon={approve ? CheckCircle2 : XCircle}>
            {approve ? 'Approve' : 'Reject'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Members() {
  const toast = useToast()
  const { user } = useAuth()
  const theme = themeFor('cooperative')
  const [tab, setTab] = useState('review')
  const [statusFilter, setStatusFilter] = useState('')
  const [decision, setDecision] = useState(null) // { membership, approve }
  const [leaving, setLeaving] = useState(null) // membership row
  const [leaveBusy, setLeaveBusy] = useState(false)
  const [actionError, setActionError] = useState(null)

  // One list serves both sides: the backend returns rows where the viewer is the farmer
  // AND rows where the viewer manages the society. Split them by whose request it is.
  const listRes = useApi(
    () => memberships.list({ page_size: 100, status: statusFilter || undefined }),
    [statusFilter],
  )
  const allRows = listRes.data?.results ?? []
  const asManager = useMemo(() => allRows.filter((m) => user && m.farmer_username !== user.username), [allRows, user])
  const asMember = useMemo(() => allRows.filter((m) => user && m.farmer_username === user.username), [allRows, user])

  // Prefer a field-keyed 400 message (e.g. decide_membership / leave_membership raising
  // {"status": "…"}) over the generic text; a 403 already reads honestly via errorMessage.
  function actionMessage(err) {
    const fe = fieldErrors(err)
    const first = (k) => (Array.isArray(fe[k]) ? fe[k][0] : fe[k])
    return first('status') || first('membership') || errorMessage(err)
  }

  async function runLeave() {
    setLeaveBusy(true)
    setActionError(null)
    try {
      await memberships.leave(leaving.id)
      toast.success('Membership ended.')
      setLeaving(null)
      listRes.reload()
    } catch (err) {
      setActionError({ message: actionMessage(err) })
      toast.error(actionMessage(err))
    } finally {
      setLeaveBusy(false)
    }
  }

  const pendingReview = asManager.filter((m) => m.status === DECIDABLE).length

  return (
    <div>
      <PageHeader
        title="Members"
        description="Two views of the same records: requests made to societies you run, and your own memberships. Django decides who may approve, reject or leave."
        breadcrumbs={[{ label: 'Cooperative', to: '/cooperative' }, { label: 'Members' }]}
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Awaiting my decision" value={listRes.loading ? '…' : pendingReview} icon={Hourglass} tone="harvest" />
        <StatCard label="Requests across my societies" value={listRes.loading ? '…' : asManager.length} icon={Users} />
        <StatCard label="My memberships" value={listRes.loading ? '…' : asMember.length} icon={Users} tone="earth" />
        <StatCard
          label="My active memberships"
          value={listRes.loading ? '…' : asMember.filter((m) => m.status === 'approved').length}
          icon={CheckCircle2}
        />
      </div>

      <Card title="Membership records">
        <Tabs
          tabs={[
            { value: 'review', label: 'Requests to review' },
            { value: 'mine', label: 'My membership' },
          ]}
          active={tab}
          onChange={setTab}
        />

        <div className="mb-4 grid gap-3 sm:grid-cols-2">
          <Field label="Status" htmlFor="mem-status-filter">
            <Select id="mem-status-filter" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} placeholder="All statuses" options={MEMBERSHIP_STATUSES} />
          </Field>
        </div>

        {actionError ? (
          <div className="mb-4">
            <ErrorState compact error={actionError} onRetry={() => setActionError(null)} />
          </div>
        ) : null}

        {listRes.loading ? (
          <Loading label="Loading memberships…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : tab === 'review' ? (
          asManager.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No requests to review"
              message="Join requests arrive here for every society you manage. Farmers ask from the Societies page; only its manager approves or rejects."
            />
          ) : (
            <Table
              columns={[
                {
                  key: 'farmer_username',
                  header: 'Farmer',
                  render: (m) => <p className="font-semibold text-forest-900">{m.farmer_username}</p>,
                },
                { key: 'cooperative_name', header: 'Society' },
                {
                  key: 'note',
                  header: 'Their note',
                  render: (m) => (m.note ? <span className="line-clamp-2 max-w-xs text-sm text-forest-600">{m.note}</span> : <span className="text-sm text-forest-400">—</span>),
                },
                { key: 'created_at', header: 'Asked', render: (m) => dateOnly(m.created_at) },
                { key: 'status', header: 'Status', render: (m) => <StatusBadge status={m.status} label={m.status_display} /> },
              ]}
              rows={asManager}
              actions={(m) => {
                if (m.status !== DECIDABLE) return <Badge tone="neutral">Decided</Badge>
                return (
                  <span className="inline-flex flex-wrap justify-end gap-1.5">
                    <Button variant="secondary" icon={CheckCircle2} onClick={() => setDecision({ membership: m, approve: true })}>
                      Approve
                    </Button>
                    <Button variant="danger" icon={XCircle} onClick={() => setDecision({ membership: m, approve: false })}>
                      Reject
                    </Button>
                  </span>
                )
              }}
            />
          )
        ) : asMember.length === 0 ? (
          <EmptyState
            icon={Users}
            title="You have asked to join no society"
            message="Find a society on the Societies page and send a join request; its manager then approves or rejects it."
          />
        ) : (
          <Table
            columns={[
              { key: 'cooperative_name', header: 'Society', render: (m) => <p className="font-semibold text-forest-900">{m.cooperative_name}</p> },
              { key: 'status', header: 'Status', render: (m) => <StatusBadge status={m.status} label={m.status_display} /> },
              { key: 'joined_on', header: 'Member since', render: (m) => (m.joined_on ? dateOnly(m.joined_on) : '—') },
              {
                key: 'note',
                header: 'Note',
                render: (m) => (m.note ? <span className="line-clamp-2 max-w-xs text-sm text-forest-600">{m.note}</span> : <span className="text-sm text-forest-400">—</span>),
              },
              { key: 'created_at', header: 'Requested', render: (m) => dateOnly(m.created_at) },
            ]}
            rows={asMember}
            actions={(m) =>
              LEFTABLE.includes(m.status) ? (
                <Button variant="danger" icon={LogOut} onClick={() => setLeaving(m)}>
                  {m.status === 'pending' ? 'Withdraw request' : 'Leave'}
                </Button>
              ) : (
                <Badge tone="neutral">No action</Badge>
              )
            }
          />
        )}

        {tab === 'mine' && asMember.length > 0 ? (
          <p className={`mt-3 rounded-lg border px-3 py-2 text-xs ${theme.chip}`}>
            Withdrawing a pending request or leaving a society is final — re-joining is a fresh request the manager reviews again.
          </p>
        ) : null}
      </Card>

      <DecisionModal
        target={decision}
        onClose={() => setDecision(null)}
        onDone={() => {
          setDecision(null)
          listRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(leaving)}
        title={leaving?.status === 'pending' ? 'Withdraw this request?' : 'Leave this society?'}
        message={
          leaving?.status === 'pending'
            ? `Withdraw your request to join ${leaving?.cooperative_name}. Re-joining later is a fresh request.`
            : `End your membership of ${leaving?.cooperative_name}. Re-joining later is a fresh request.`
        }
        confirmLabel={leaving?.status === 'pending' ? 'Withdraw' : 'Leave'}
        loading={leaveBusy}
        onConfirm={runLeave}
        onCancel={() => setLeaving(null)}
      />
    </div>
  )
}
