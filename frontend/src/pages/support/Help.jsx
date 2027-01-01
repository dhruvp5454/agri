import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BookOpen,
  MessageSquare,
  Plus,
  RefreshCw,
  Send,
  Ticket as TicketIcon,
} from 'lucide-react'
import { farms, tickets } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  Loading,
  Modal,
  PageHeader,
  Select,
  Table,
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateTime, errorMessage, fieldErrors, relativeTime } from '../../utils/format'

// Ticket.category TextChoices, shared with the staff queue.
const CATEGORIES = [
  { value: 'general', label: 'General enquiry' },
  { value: 'order', label: 'An order' },
  { value: 'booking', label: 'A booking or trip' },
  { value: 'payment', label: 'A payment' },
  { value: 'account', label: 'My account or workspace' },
  { value: 'technical', label: 'Something not working' },
  { value: 'other', label: 'Something else' },
]

// `urgent` is deliberately absent: the serializer accepts only low/normal/high from a
// requester, so offering it here would be a button the server is bound to refuse.
const REQUESTER_PRIORITIES = [
  { value: 'low', label: 'Low' },
  { value: 'normal', label: 'Normal' },
  { value: 'high', label: 'High' },
]

const CHANNELS = [
  { value: 'web', label: 'Web' },
  { value: 'app', label: 'App' },
  { value: 'phone', label: 'Phone' },
  { value: 'whatsapp', label: 'WhatsApp' },
  { value: 'email', label: 'Email' },
]

const STATUS_TONES = {
  open: 'warning',
  in_progress: 'info',
  pending_user: 'warning',
  resolved: 'success',
  closed: 'neutral',
}

const MIN_DESCRIPTION = 20

const EMPTY_FORM = {
  title: '',
  description: '',
  category: 'account',
  priority: 'normal',
  channel: 'web',
  reference: '',
  farm: '',
}

function OpenTicketModal({ open, onClose, onCreated, farmOptions, showFarm }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setForm(EMPTY_FORM)
    setError(null)
    setClientErrors({})
  }, [open])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.title.trim()) client.title = 'Say what the problem is in a line.'
    if (form.description.trim().length < MIN_DESCRIPTION) {
      client.description = `Give the agent something to work with — at least ${MIN_DESCRIPTION} characters (what you did, what happened, what you expected).`
    }
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        title: form.title.trim(),
        description: form.description.trim(),
        category: form.category,
        priority: form.priority,
        channel: form.channel,
      }
      if (form.reference.trim()) payload.reference = form.reference.trim()
      if (showFarm && form.farm) payload.farm = Number(form.farm)
      const created = await tickets.create(payload)
      toast.success(created?.code ? `Ticket ${created.code} opened — support will pick it up.` : 'Ticket opened.')
      onCreated()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Open a ticket" size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <p className="sm:col-span-2 rounded-lg border border-cream-300 bg-cream-50 px-3 py-2 text-xs text-forest-600">
          This reaches the AgriSathi support team about your own account. It is not a complaint
          against another user and it moves no money — an agent reads it and replies in the thread.
        </p>
        <Field label="Subject" htmlFor="hp-title" error={errors.title} required className="sm:col-span-2" hint="One line — e.g. “Cannot switch to my cooperative workspace”.">
          <TextInput id="hp-title" value={form.title} onChange={update('title')} error={errors.title} />
        </Field>
        <Field label="What happened" htmlFor="hp-desc" error={errors.description} required className="sm:col-span-2" hint={`At least ${MIN_DESCRIPTION} characters — the screen you were on, what you did, what the site said.`}>
          <TextArea id="hp-desc" rows={4} value={form.description} onChange={update('description')} error={errors.description} />
        </Field>
        <Field label="Category" htmlFor="hp-category" error={errors.category}>
          <Select id="hp-category" value={form.category} onChange={update('category')} options={CATEGORIES} error={errors.category} />
        </Field>
        <Field label="How urgent" htmlFor="hp-priority" error={errors.priority} hint="Only “urgent” exists on the staff side and is staff-set; you can raise high.">
          <Select id="hp-priority" value={form.priority} onChange={update('priority')} options={REQUESTER_PRIORITIES} error={errors.priority} />
        </Field>
        <Field label="Where you hit it" htmlFor="hp-channel" error={errors.channel} hint="How you reached the problem — it helps the agent reproduce it.">
          <Select id="hp-channel" value={form.channel} onChange={update('channel')} options={CHANNELS} error={errors.channel} />
        </Field>
        <Field label="Order / booking reference (optional)" htmlFor="hp-reference" error={errors.reference} hint="Free text — an order number or booking code you can see on your own screen.">
          <TextInput id="hp-reference" value={form.reference} onChange={update('reference')} error={errors.reference} />
        </Field>
        {showFarm ? (
          <Field label="Farm this is about (optional)" htmlFor="hp-farm" error={errors.farm} hint="Only your own farms are listed; the server refuses another person’s farm.">
            <Select id="hp-farm" value={form.farm} placeholder="Not about a farm" options={farmOptions} onChange={update('farm')} error={errors.farm} />
          </Field>
        ) : null}
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy} icon={Plus}>
            Open ticket
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function MyTicketThread({ ticketId, onClose, onChanged }) {
  const toast = useToast()
  const [reply, setReply] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const detailRes = useApi(() => (ticketId ? tickets.get(ticketId) : Promise.resolve(null)), [ticketId], { skip: !ticketId })
  const threadRes = useApi(() => (ticketId ? tickets.messages(ticketId) : Promise.resolve({ results: [] })), [ticketId], {
    skip: !ticketId,
  })

  useEffect(() => {
    setReply('')
    setError(null)
  }, [ticketId])

  const ticket = detailRes.data
  const messages = useMemo(() => threadRes.data?.results ?? [], [threadRes.data])
  const errors = fieldErrors(error)
  // An agent reply to a closed ticket would be refused; only reopen reopens the conversation.
  const canReply = ticket && ticket.status !== 'closed'
  const canReopen = ticket && (ticket.status === 'resolved' || ticket.status === 'closed')

  async function reloadAll() {
    detailRes.reload()
    threadRes.reload()
    onChanged()
  }

  async function send() {
    const body = reply.trim()
    if (body.length < 2) {
      setError({ friendly: { errors: { message: ['Write a line before sending.'] } } })
      return
    }
    setBusy(true)
    setError(null)
    try {
      await tickets.respond(ticket.id, { message: body, internal: false })
      toast.success('Reply sent. The ticket moves back to in progress.')
      setReply('')
      await reloadAll()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function reopen() {
    setBusy(true)
    setError(null)
    try {
      // tickets.reopen(id) sends no body; action() posts the note the contract requires.
      await tickets.action(ticket.id, 'reopen', { note: reply.trim() || 'Reopened from my Help page.' })
      toast.success('Ticket reopened — an agent will look at it again.')
      setReply('')
      await reloadAll()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (!ticketId) return null

  return (
    <Modal open onClose={onClose} title={ticket ? `${ticket.code} — ${ticket.title}` : `Ticket #${ticketId}`} size="md">
      {detailRes.loading || threadRes.loading ? (
        <Loading label="Loading your ticket…" />
      ) : detailRes.error ? (
        <ErrorState error={detailRes.error} onRetry={detailRes.reload} />
      ) : !ticket ? (
        <EmptyState title="No ticket returned" message="The API answered without a ticket." />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={STATUS_TONES[ticket.status] || 'neutral'}>{ticket.status_display}</Badge>
            <Badge tone="neutral">{ticket.category_display}</Badge>
            <span className="text-xs text-forest-500">raised {dateTime(ticket.created_at)}</span>
          </div>

          <FormErrors errors={errors} />
          {error && !Object.keys(errors).length ? <ErrorState compact error={error.friendly || error} onRetry={() => setError(null)} /> : null}

          {threadRes.error ? (
            <ErrorState error={threadRes.error} onRetry={threadRes.reload} />
          ) : messages.length === 0 ? (
            <EmptyState
              icon={MessageSquare}
              title="No reply from support yet"
              message="Your description is the whole thread so far. An agent answers here — use the box below if you want to add anything while you wait."
            />
          ) : (
            <ul className="space-y-2">
              {messages.map((m) => (
                <li key={m.id} className="rounded-xl border border-forest-100 bg-white px-3 py-2 text-sm">
                  <p className="flex flex-wrap items-center gap-2 text-xs text-forest-500">
                    <span className="font-semibold text-forest-700">{m.author_name}</span>
                    {m.author_role ? <span>· {m.author_role}</span> : null}
                    <span>· {relativeTime(m.created_at)}</span>
                  </p>
                  <p className="mt-1 whitespace-pre-line text-forest-800">{m.body}</p>
                </li>
              ))}
            </ul>
          )}

          {ticket.resolution ? (
            <p className="rounded-lg border border-forest-200 bg-forest-50 px-3 py-2 text-sm text-forest-800">
              <span className="text-xs font-semibold uppercase tracking-wide text-forest-500">Resolution</span>
              <br />
              {ticket.resolution}
            </p>
          ) : null}

          {canReply ? (
            <div className="grid gap-2">
              <Field label="Your reply" htmlFor="hpt-reply" error={errors.message} hint="Support is notified and picks the ticket up again.">
                <TextArea id="hpt-reply" rows={3} value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Anything the agent needs to know…" />
              </Field>
              <div className="flex justify-end">
                <Button icon={Send} loading={busy} onClick={send}>
                  Send reply
                </Button>
              </div>
            </div>
          ) : (
            <p className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-600">
              This ticket is closed, so it no longer takes replies. If the problem is back, reopen it
              below or open a new ticket.
            </p>
          )}

          {canReopen ? (
            <div className="flex justify-end">
              <Button variant="secondary" icon={RefreshCw} loading={busy} onClick={reopen}>
                Reopen this ticket
              </Button>
            </div>
          ) : null}

          <div className="flex justify-end border-t border-forest-100 pt-3">
            <Button variant="secondary" onClick={onClose}>
              Close
            </Button>
          </div>
        </div>
      )}
    </Modal>
  )
}

export default function SupportHelp() {
  const { user, hasWorkspace } = useAuth()
  const isStaff = hasWorkspace('support') || hasWorkspace('admin')
  const isFarmer = hasWorkspace('farmer')

  const [modalOpen, setModalOpen] = useState(false)
  const [threadId, setThreadId] = useState(null)

  const listRes = useApi(() => tickets.list({ mine: '1', page_size: 50 }), [])
  // /farms/ is farmer-only, so it is fetched solely for accounts that can read it.
  const farmRes = useApi(() => farms.list({ page_size: 100 }), [], { skip: !isFarmer })

  const rows = useMemo(() => listRes.data?.results ?? [], [listRes.data])
  const farmOptions = useMemo(
    () => (farmRes.data?.results ?? []).map((f) => ({ value: String(f.id), label: f.name })),
    [farmRes.data],
  )
  const stats = useMemo(
    () => ({
      total: rows.length,
      open: rows.filter((t) => t.status !== 'resolved' && t.status !== 'closed').length,
      answered: rows.filter((t) => t.first_response_at).length,
    }),
    [rows],
  )

  return (
    <div>
      <PageHeader
        title="Help & Tickets"
        description="Ask the AgriSathi support team about your own account, then follow the answer here. Anyone signed in can use this page — no workspace required."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Help' }]}
        actions={
          <span className="flex flex-wrap gap-2">
            <Button icon={Plus} onClick={() => setModalOpen(true)}>
              Open a ticket
            </Button>
            {isStaff ? (
              <Link to="/support/tickets" className="btn-secondary">
                Staff queue
              </Link>
            ) : null}
          </span>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card title="Answers and guides" subtitle="Read before you write, if you can">
          <div className="flex flex-wrap gap-2">
            <Link to="/learning" className="btn-secondary">
              <BookOpen size={16} aria-hidden="true" />
              Learning Center
            </Link>
            <Link to="/community" className="btn-ghost">
              Ask the community
            </Link>
          </div>
        </Card>
        <Card title="Your account">
          <div className="flex flex-wrap gap-2">
            <Link to="/profile" className="btn-secondary">
              My profile
            </Link>
            <Link to="/settings" className="btn-ghost">
              Settings
            </Link>
          </div>
        </Card>
        <Card title="Who is reading this">
          <p className="text-sm text-forest-600">
            Signed in as <span className="font-semibold text-forest-800">{user?.username}</span> ·{' '}
            {rows.length} ticket{rows.length === 1 ? '' : 's'} raised by you, {stats.answered} answered
            by support.
            {isStaff ? ' You also hold a staff workspace, so the full queue is one link above.' : ''}
          </p>
        </Card>
      </div>

      <Card
        title="My tickets"
        subtitle={`Newest activity first · ${stats.open} still running`}
        action={
          <Button variant="ghost" onClick={listRes.reload} loading={listRes.loading}>
            Refresh
          </Button>
        }
      >
        {listRes.loading ? (
          <Loading label="Loading your tickets…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={TicketIcon}
            title="You have not opened a ticket"
            message="Something not working, an order or booking to chase, or a workspace you cannot reach? Open a ticket and an agent answers in this thread. Nothing you add here changes another person’s record."
            action={
              <Button icon={Plus} onClick={() => setModalOpen(true)}>
                Open your first ticket
              </Button>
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
                key: 'status',
                header: 'Status',
                render: (t) => (
                  <div className="space-y-1">
                    <Badge tone={STATUS_TONES[t.status] || 'neutral'}>{t.status_display}</Badge>
                    <p className="text-xs text-forest-500">
                      {t.first_response_at ? `answered ${relativeTime(t.first_response_at)}` : 'waiting on an agent'}
                    </p>
                  </div>
                ),
              },
              {
                key: 'assignee_name',
                header: 'Handler',
                render: (t) => t.assignee_name || <span className="text-forest-400">Not picked up yet</span>,
              },
              {
                key: 'message_count',
                header: 'Thread',
                align: 'right',
                render: (t) => `${t.message_count} msg`,
              },
              { key: 'updated_at', header: 'Last activity', render: (t) => relativeTime(t.updated_at) },
            ]}
            rows={rows}
            actions={(t) => (
              <Button icon={MessageSquare} onClick={() => setThreadId(t.id)}>
                Open
              </Button>
            )}
          />
        )}

        <p className="mt-4 text-xs leading-relaxed text-forest-500">
          Every ticket here is about your own account and is readable only by you, the agent handling
          it and an administrator. Support staff can resolve, close and reassign; as the requester you
          can reply, and reopen a ticket that was resolved or closed — that is the whole set of moves
          the API allows, and each button above posts one of them. AgriSathi support does not touch
          payments, does not change another user’s data, and sets no response deadline it is not
          measuring: tickets carry a first-response timestamp and nothing more.
        </p>
      </Card>

      <OpenTicketModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={() => {
          setModalOpen(false)
          listRes.reload()
        }}
        farmOptions={farmOptions}
        showFarm={isFarmer}
      />
      <MyTicketThread
        ticketId={threadId}
        onClose={() => setThreadId(null)}
        onChanged={listRes.reload}
      />
    </div>
  )
}
