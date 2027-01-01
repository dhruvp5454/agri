import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  CheckCircle2,
  Hourglass,
  Inbox,
  LifeBuoy,
  Lock,
  MessageSquare,
  RefreshCw,
  Search,
  Send,
  UserCheck,
  XCircle,
} from 'lucide-react'
import { tickets } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  Checkbox,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  Loading,
  Modal,
  PageHeader,
  Select,
  StatCard,
  Table,
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateTime, errorMessage, fieldErrors, num, relativeTime } from '../../utils/format'

const TICKET_STATUSES = [
  { value: 'open', label: 'Open' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'pending_user', label: 'Awaiting the user' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'closed', label: 'Closed' },
]

const PRIORITIES = [
  { value: 'low', label: 'Low' },
  { value: 'normal', label: 'Normal' },
  { value: 'high', label: 'High' },
  { value: 'urgent', label: 'Urgent' },
]

// Mirrors Ticket.category TextChoices.
const CATEGORIES = [
  { value: 'general', label: 'General' },
  { value: 'order', label: 'Order' },
  { value: 'booking', label: 'Booking' },
  { value: 'payment', label: 'Payment' },
  { value: 'account', label: 'Account' },
  { value: 'technical', label: 'Technical' },
  { value: 'other', label: 'Other' },
]

const STATUS_TONES = {
  open: 'warning',
  in_progress: 'info',
  pending_user: 'warning',
  resolved: 'success',
  closed: 'neutral',
}

const PRIORITY_TONES = { low: 'neutral', normal: 'neutral', high: 'warning', urgent: 'danger' }

const isDone = (status) => status === 'resolved' || status === 'closed'

function TicketWorkbench({ ticketId, onClose, onChanged }) {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const isStaff = hasWorkspace('support') || hasWorkspace('admin')

  const [reply, setReply] = useState('')
  const [internal, setInternal] = useState(false)
  const [assigneeId, setAssigneeId] = useState('')
  const [resolution, setResolution] = useState('')
  const [note, setNote] = useState('')
  const [panel, setPanel] = useState(null)
  const [busyKey, setBusyKey] = useState(null)
  const [formError, setFormError] = useState(null)

  const detailRes = useApi(() => (ticketId ? tickets.get(ticketId) : Promise.resolve(null)), [ticketId], {
    skip: !ticketId,
  })
  const threadRes = useApi(
    () => (ticketId ? tickets.messages(ticketId) : Promise.resolve({ results: [] })),
    [ticketId],
    { skip: !ticketId },
  )

  const ticket = detailRes.data
  const messages = useMemo(() => threadRes.data?.results ?? [], [threadRes.data])
  // Non-staff must not even be offered an internal note; the viewset strips it anyway.
  const canModerate = Boolean(ticket?.can_moderate) && isStaff

  useEffect(() => {
    setReply('')
    setInternal(false)
    setAssigneeId('')
    setResolution('')
    setNote('')
    setPanel(null)
    setFormError(null)
  }, [ticketId])

  async function run(kind, call, successMessage) {
    setBusyKey(kind)
    setFormError(null)
    try {
      await call()
      toast.success(successMessage)
      detailRes.reload()
      threadRes.reload()
      onChanged()
      return true
    } catch (err) {
      setFormError(err.friendly || { message: errorMessage(err, 'That action could not be completed.') })
      toast.error(errorMessage(err))
      return false
    } finally {
      setBusyKey(null)
    }
  }

  async function sendReply() {
    const body = reply.trim()
    if (body.length < 2) {
      setFormError({ message: 'Write at least a couple of words — the server rejects a message under 2 characters.' })
      return
    }
    // Internal notes go to the messages route (they never change the ticket status);
    // a reply to the requester goes through respond, which moves the ticket to in_progress.
    const ok = internal
      ? await run(
          'note',
          () => tickets.addMessage(ticket.id, { body, is_internal: true }),
          'Internal note saved. The requester cannot see it.',
        )
      : await run(
          'reply',
          () => tickets.respond(ticket.id, { message: body, internal: false }),
          'Reply sent to the requester.',
        )
    if (ok) setReply('')
  }

  async function assign(idValue, label) {
    await run('assign', () => tickets.assign(ticket.id, { assignee: Number(idValue) }), label)
  }

  if (!ticketId) return null

  const errors = fieldErrors(formError)

  return (
    <Modal open onClose={onClose} title={ticket ? `${ticket.code} — ${ticket.title}` : `Ticket #${ticketId}`} size="lg">
      {detailRes.loading ? (
        <Loading label="Loading the ticket…" />
      ) : detailRes.error ? (
        <ErrorState error={detailRes.error} onRetry={detailRes.reload} />
      ) : !ticket ? (
        <EmptyState title="No ticket returned" message="The API answered without a ticket, so there is nothing to work on." />
      ) : (
        <div className="space-y-5">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={STATUS_TONES[ticket.status] || 'neutral'}>{ticket.status_display}</Badge>
              <Badge tone={PRIORITY_TONES[ticket.priority] || 'neutral'}>{ticket.priority_display}</Badge>
              <Badge tone="neutral">{ticket.category_display}</Badge>
              {ticket.channel_display ? <span className="text-xs text-forest-500">via {ticket.channel_display}</span> : null}
            </div>
            <p className="mt-2 whitespace-pre-line text-sm text-forest-700">{ticket.description}</p>
            <dl className="mt-3 grid gap-x-6 gap-y-1 text-xs text-forest-500 sm:grid-cols-2">
              <div className="flex justify-between gap-3 border-b border-forest-50 py-1">
                <dt>Raised by</dt>
                <dd className="text-right font-medium text-forest-700">
                  {ticket.requester_name}
                  {ticket.requester_role ? ` · ${ticket.requester_role}` : ''}
                </dd>
              </div>
              <div className="flex justify-between gap-3 border-b border-forest-50 py-1">
                <dt>Assignee</dt>
                <dd className="text-right font-medium text-forest-700">{ticket.assignee_name || 'Unassigned'}</dd>
              </div>
              <div className="flex justify-between gap-3 border-b border-forest-50 py-1">
                <dt>Raised</dt>
                <dd className="text-right text-forest-700">{dateTime(ticket.created_at)}</dd>
              </div>
              <div className="flex justify-between gap-3 border-b border-forest-50 py-1">
                <dt>First response</dt>
                <dd className="text-right text-forest-700">{ticket.first_response_at ? dateTime(ticket.first_response_at) : 'none yet'}</dd>
              </div>
              <div className="flex justify-between gap-3 border-b border-forest-50 py-1">
                <dt>Reference</dt>
                <dd className="text-right text-forest-700">{ticket.reference || '—'}</dd>
              </div>
              <div className="flex justify-between gap-3 border-b border-forest-50 py-1">
                <dt>Farm</dt>
                <dd className="text-right text-forest-700">{ticket.farm_name || '—'}</dd>
              </div>
              <div className="flex justify-between gap-3 border-b border-forest-50 py-1">
                <dt>Resolution time</dt>
                <dd className="text-right text-forest-700">
                  {ticket.resolution_hours != null ? `${num(ticket.resolution_hours, 1)} h` : 'not resolved'}
                </dd>
              </div>
              <div className="flex justify-between gap-3 border-b border-forest-50 py-1">
                <dt>Messages</dt>
                <dd className="text-right text-forest-700">{ticket.message_count}</dd>
              </div>
            </dl>
            {ticket.resolution ? (
              <p className="mt-3 rounded-lg border border-forest-200 bg-forest-50 px-3 py-2 text-sm text-forest-800">
                <span className="text-xs font-semibold uppercase tracking-wide text-forest-500">Resolution</span>
                <br />
                {ticket.resolution}
              </p>
            ) : null}
          </div>

          <FormErrors errors={errors} />
          {formError && !Object.keys(errors).length ? <ErrorState compact error={formError} onRetry={() => setFormError(null)} /> : null}

          <section>
            <h3 className="text-sm font-semibold text-forest-900">Conversation</h3>
            {threadRes.loading ? (
              <Loading label="Loading the thread…" rows={2} />
            ) : threadRes.error ? (
              <ErrorState error={threadRes.error} onRetry={threadRes.reload} />
            ) : messages.length === 0 ? (
              <EmptyState
                icon={MessageSquare}
                title="No messages on this ticket yet"
                message="The description above is all there is. Reply below to open the conversation with the requester."
              />
            ) : (
              <ul className="mt-2 space-y-2">
                {messages.map((m) => (
                  <li
                    key={m.id}
                    className={`rounded-xl border px-3 py-2 text-sm ${
                      m.is_internal ? 'border-dashed border-cream-300 bg-cream-50' : 'border-forest-100 bg-white'
                    }`}
                  >
                    <p className="flex flex-wrap items-center gap-2 text-xs text-forest-500">
                      <span className="font-semibold text-forest-700">{m.author_name}</span>
                      {m.author_role ? <span>· {m.author_role}</span> : null}
                      <span>· {relativeTime(m.created_at)}</span>
                      {m.is_internal ? (
                        <Badge tone="warning">
                          <Lock size={11} aria-hidden="true" />
                          internal
                        </Badge>
                      ) : null}
                    </p>
                    <p className="mt-1 whitespace-pre-line text-forest-800">{m.body}</p>
                  </li>
                ))}
              </ul>
            )}

            <div className="mt-3 grid gap-3">
              <Field label={internal ? 'Internal note' : 'Reply to the requester'} htmlFor="tk-reply" error={errors.message} hint={
                  internal
                    ? 'Stored on the ticket and hidden from anyone outside support and administration. It does not change the ticket status.'
                    : 'Sent to the requester. Django stamps the first response and moves an open ticket to in progress.'
                }>
                <TextArea
                  id="tk-reply"
                  rows={3}
                  value={reply}
                  onChange={(e) => setReply(e.target.value)}
                  placeholder={internal ? 'For the support team only…' : 'What you found, what you did, what happens next…'}
                />
              </Field>
              <div className="flex flex-wrap items-center gap-3">
                {canModerate ? (
                  <Checkbox id="tk-internal" checked={internal} onChange={(e) => setInternal(e.target.checked)} label="Internal note (staff only)" />
                ) : null}
                <Button icon={Send} loading={busyKey === (internal ? 'note' : 'reply')} onClick={sendReply}>
                  {internal ? 'Save internal note' : 'Send reply'}
                </Button>
              </div>
            </div>
          </section>

          <section className="space-y-3 border-t border-forest-100 pt-4">
            <h3 className="text-sm font-semibold text-forest-900">Queue actions</h3>
            <div className="flex flex-wrap gap-2">
              {canModerate ? (
                <>
                  <Button
                    icon={UserCheck}
                    loading={busyKey === 'assign'}
                    onClick={() => assign(user.id, 'Assigned to you.')}
                    disabled={!ticket}
                  >
                    Assign to me
                  </Button>
                  <Button variant="secondary" icon={Search} onClick={() => setPanel(panel === 'assign' ? null : 'assign')}>
                    Pick assignee
                  </Button>
                </>
              ) : null}
              {canModerate && !isDone(ticket.status) ? (
                <>
                  <Button variant="secondary" icon={CheckCircle2} onClick={() => setPanel(panel === 'resolve' ? null : 'resolve')}>
                    Resolve
                  </Button>
                  <Button variant="danger" icon={Lock} onClick={() => setPanel(panel === 'close' ? null : 'close')}>
                    Close
                  </Button>
                </>
              ) : null}
              {canModerate && isDone(ticket.status) ? (
                <Button variant="secondary" icon={RefreshCw} onClick={() => setPanel(panel === 'reopen' ? null : 'reopen')}>
                  Reopen
                </Button>
              ) : null}
              {!canModerate ? (
                <Badge tone="neutral">
                  {ticket.is_mine ? 'You raised this ticket' : 'Read-only for you'} — moderation belongs to support staff
                </Badge>
              ) : null}
            </div>

            {panel === 'assign' ? (
              <div className="grid gap-2 rounded-lg border border-forest-100 bg-cream-50 p-3">
                <Field
                  label="Assignee account id"
                  htmlFor="tk-assignee"
                  error={errors.assignee}
                  hint="AgriSathi exposes no staff directory endpoint, so the colleague’s numeric account id is typed here (findable in Django admin). The server rejects an id that is not a real account."
                >
                  <TextInput id="tk-assignee" inputMode="numeric" value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)} placeholder="e.g. 9" />
                </Field>
                <div>
                  <Button
                    loading={busyKey === 'assign'}
                    disabled={!/^\d+$/.test(assigneeId.trim())}
                    onClick={() => assign(assigneeId.trim(), `Ticket assigned to account ${assigneeId.trim()}.`)}
                  >
                    Assign ticket
                  </Button>
                </div>
              </div>
            ) : null}

            {panel === 'resolve' ? (
              <div className="grid gap-2 rounded-lg border border-forest-100 bg-cream-50 p-3">
                <Field label="Resolution" htmlFor="tk-resolution" error={errors.resolution} required hint="What fixed it. Saved on the ticket and shown to the requester; the server refuses empty text.">
                  <TextArea id="tk-resolution" rows={3} value={resolution} onChange={(e) => setResolution(e.target.value)} />
                </Field>
                <div>
                  <Button
                    icon={CheckCircle2}
                    loading={busyKey === 'resolve'}
                    disabled={!resolution.trim()}
                    onClick={async () => {
                      const ok = await run('resolve', () => tickets.resolve(ticket.id, { resolution: resolution.trim() }), 'Ticket resolved.')
                      if (ok) {
                        setResolution('')
                        setPanel(null)
                      }
                    }}
                  >
                    Mark resolved
                  </Button>
                </div>
              </div>
            ) : null}

            {panel === 'close' ? (
              <div className="grid gap-2 rounded-lg border border-forest-100 bg-cream-50 p-3">
                <Field label="Closing note" htmlFor="tk-close" error={errors.note} required hint="Recorded with the closure. Closing ends the ticket; a requester can no longer reply to a closed ticket, so say why.">
                  <TextArea id="tk-close" rows={3} value={note} onChange={(e) => setNote(e.target.value)} />
                </Field>
                <div>
                  <Button
                    variant="danger"
                    icon={XCircle}
                    loading={busyKey === 'close'}
                    disabled={!note.trim()}
                    onClick={async () => {
                      const ok = await run('close', () => tickets.close(ticket.id, { note: note.trim() }), 'Ticket closed.')
                      if (ok) {
                        setNote('')
                        setPanel(null)
                      }
                    }}
                  >
                    Close ticket
                  </Button>
                </div>
              </div>
            ) : null}

            {panel === 'reopen' ? (
              <div className="grid gap-2 rounded-lg border border-forest-100 bg-cream-50 p-3">
                <Field label="Why is it reopened?" htmlFor="tk-reopen" error={errors.note} required hint="Sent with the reopen so the requester sees what changed.">
                  <TextArea id="tk-reopen" rows={3} value={note} onChange={(e) => setNote(e.target.value)} />
                </Field>
                <div>
                  <Button
                    icon={RefreshCw}
                    loading={busyKey === 'reopen'}
                    disabled={!note.trim()}
                    onClick={async () => {
                      // tickets.reopen(id) in services/index.js posts no body; the generic
                      // action() hits the same route and carries the note the contract asks for.
                      const ok = await run('reopen', () => tickets.action(ticket.id, 'reopen', { note: note.trim() }), 'Ticket reopened.')
                      if (ok) {
                        setNote('')
                        setPanel(null)
                      }
                    }}
                  >
                    Reopen ticket
                  </Button>
                </div>
              </div>
            ) : null}
          </section>

          <div className="flex justify-end">
            <Button variant="secondary" onClick={onClose}>
              Close panel
            </Button>
          </div>
        </div>
      )}
    </Modal>
  )
}

export default function SupportTickets() {
  const { hasWorkspace } = useAuth()
  const isStaff = hasWorkspace('support') || hasWorkspace('admin')

  const [status, setStatus] = useState('')
  const [priority, setPriority] = useState('')
  const [category, setCategory] = useState('')
  const [mineOnly, setMineOnly] = useState(false)
  const [openId, setOpenId] = useState(null)

  const listRes = useApi(
    () =>
      tickets.list({
        page_size: 100,
        status: status || undefined,
        priority: priority || undefined,
        category: category || undefined,
        mine: mineOnly ? '1' : undefined,
      }),
    [status, priority, category, mineOnly],
  )

  const rows = useMemo(() => listRes.data?.results ?? [], [listRes.data])
  const stats = useMemo(
    () => ({
      shown: rows.length,
      unassigned: rows.filter((t) => !t.assignee).length,
      urgent: rows.filter((t) => t.priority === 'urgent' && !isDone(t.status)).length,
      awaitingUser: rows.filter((t) => t.status === 'pending_user').length,
    }),
    [rows],
  )

  if (!isStaff) {
    return (
      <div>
        <PageHeader
          title="Support Tickets"
          description="The staff queue: every ticket raised on the platform, with its thread and its moderation actions."
          breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Support', to: '/support' }, { label: 'Tickets' }]}
        />
        <Card title="This is the staff side of support">
          <EmptyState
            icon={Inbox}
            title="Your account does not hold the Support Staff workspace"
            message="The queue below lists tickets raised by other people, so it is open to support staff and administrators only — both grants are issued by an administrator and cannot be requested here. Your own tickets and replies live on the Help page, which anyone signed in can use."
            action={
              <LinkButtonToHelp />
            }
          />
        </Card>
      </div>
    )
  }

  const filtersActive = Boolean(status || priority || category || mineOnly)

  return (
    <div>
      <PageHeader
        title="Support Tickets"
        description="Every ticket on the platform, newest activity first. Answer it, hand it to a colleague, resolve it or close it — each button is a call to the support API."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Support', to: '/support' }, { label: 'Tickets' }]}
        actions={
          <span className="flex flex-wrap gap-2">
            <Link to="/help" className="btn-secondary">
              My tickets
            </Link>
            <Link to="/support" className="btn-ghost">
              Queue dashboard
            </Link>
          </span>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Tickets in this list" value={listRes.loading ? '…' : stats.shown} icon={Inbox} />
        <StatCard label="Unassigned" value={listRes.loading ? '…' : stats.unassigned} icon={Hourglass} tone="harvest" />
        <StatCard label="Urgent and still open" value={listRes.loading ? '…' : stats.urgent} icon={AlertCircle} tone="danger" />
        <StatCard label="Waiting on the user" value={listRes.loading ? '…' : stats.awaitingUser} icon={MessageSquare} />
      </div>

      <Card
        title="Ticket queue"
        subtitle="Newest activity first — the tickets endpoint fixes the ordering"
        action={
          <Button variant="ghost" onClick={listRes.reload} loading={listRes.loading}>
            Refresh
          </Button>
        }
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Status" htmlFor="tk-f-status">
            <Select id="tk-f-status" value={status} placeholder="All statuses" options={TICKET_STATUSES} onChange={(e) => setStatus(e.target.value)} />
          </Field>
          <Field label="Priority" htmlFor="tk-f-priority">
            <Select id="tk-f-priority" value={priority} placeholder="Any priority" options={PRIORITIES} onChange={(e) => setPriority(e.target.value)} />
          </Field>
          <Field label="Category" htmlFor="tk-f-category">
            <Select id="tk-f-category" value={category} placeholder="All categories" options={CATEGORIES} onChange={(e) => setCategory(e.target.value)} />
          </Field>
          <div className="flex items-end pb-1">
            <Checkbox id="tk-f-mine" checked={mineOnly} onChange={(e) => setMineOnly(e.target.checked)} label="Only tickets I handle" />
          </div>
        </div>

        {listRes.loading ? (
          <Loading label="Loading the queue…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={LifeBuoy}
            title={filtersActive ? 'No ticket matches these filters' : 'The queue is empty'}
            message={
              filtersActive
                ? 'Clear the status, priority and category filters to see the whole queue.'
                : 'Nothing has been raised on this installation yet. When a user opens a ticket from their Help page it appears here immediately.'
            }
            action={
              filtersActive ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setStatus('')
                    setPriority('')
                    setCategory('')
                    setMineOnly(false)
                  }}
                >
                  Clear filters
                </Button>
              ) : null
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'code',
                header: 'Ticket',
                render: (t) => (
                  <div className="min-w-0">
                    <p className="font-semibold text-forest-900">{t.title}</p>
                    <p className="text-xs text-forest-500">
                      {t.code} · {t.category_display}
                      {t.reference ? ` · ref ${t.reference}` : ''}
                    </p>
                  </div>
                ),
              },
              {
                key: 'requester_name',
                header: 'Raised by',
                render: (t) => (
                  <div>
                    <p className="text-sm font-medium text-forest-800">{t.requester_name}</p>
                    <p className="text-xs text-forest-500">{t.requester_role || 'No workspace'}</p>
                  </div>
                ),
              },
              {
                key: 'priority',
                header: 'Priority',
                render: (t) => <Badge tone={PRIORITY_TONES[t.priority] || 'neutral'}>{t.priority_display}</Badge>,
              },
              {
                key: 'assignee_name',
                header: 'Assignee',
                render: (t) => t.assignee_name || <span className="text-forest-400">Unassigned</span>,
              },
              {
                key: 'status',
                header: 'Status',
                render: (t) => (
                  <div className="space-y-1">
                    <Badge tone={STATUS_TONES[t.status] || 'neutral'}>{t.status_display}</Badge>
                    <p className="text-xs text-forest-500">
                      {t.message_count} msg · {relativeTime(t.updated_at)}
                    </p>
                    {!t.first_response_at && !isDone(t.status) ? <Badge tone="warning">no response yet</Badge> : null}
                  </div>
                ),
              },
            ]}
            rows={rows}
            actions={(t) => (
              <span className="inline-flex flex-wrap justify-end gap-1.5">
                <Button icon={MessageSquare} onClick={() => setOpenId(t.id)}>
                  Open
                </Button>
                {t.can_moderate && !t.assignee && !isDone(t.status) ? (
                  <Badge tone="warning">needs an owner</Badge>
                ) : null}
                {t.is_mine ? <Badge tone="info">yours</Badge> : null}
              </span>
            )}
          />
        )}

        <p className="mt-4 text-xs leading-relaxed text-forest-500">
          Legal moves on a ticket: open → in progress → awaiting the user or resolved, pending_user →
          in progress, resolved → closed or back to open, closed → open. Replying to a requester
          stamps the first response, resolving needs resolution text, and an internal note is stored
          on the message but stripped for anyone outside support — hiding that checkbox is
          presentation, the viewset is the control. Nothing here measures a promise: there is no SLA
          clock, no escalation timer and no satisfaction survey, so the queue is ordered by activity
          and priority as recorded, not by any deadline AgriSathi does not store.
        </p>
      </Card>

      <TicketWorkbench ticketId={openId} onClose={() => setOpenId(null)} onChanged={listRes.reload} />
    </div>
  )
}

function LinkButtonToHelp() {
  return (
    <Link to="/help" className="btn-secondary">
      Open my Help page
    </Link>
  )
}
