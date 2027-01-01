import { useEffect, useMemo, useState } from 'react'
import {
  Award,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Clock,
  MessageSquare,
  Paperclip,
  Phone,
  Plus,
  Send,
  Trash2,
  Users,
  XCircle,
} from 'lucide-react'
import { consultations } from '../services'
import { useApi } from '../hooks/useApi'
import { useList } from '../hooks/useList'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { SearchBox } from '../layouts/AppLayout'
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
  Pagination,
  Select,
  StatusBadge,
  Tabs,
  TextArea,
  TextInput,
} from '../components/ui'
import { dateOnly, errorMessage, fieldErrors } from '../utils/format'

// Option lists mirror the backend TextChoices in consultations/models.py.
const SLOT_OPTIONS = [
  { value: 'morning', label: 'Morning' },
  { value: 'afternoon', label: 'Afternoon' },
  { value: 'evening', label: 'Evening' },
]

const CONTACT_OPTIONS = [
  { value: 'in_app', label: 'In-app message' },
  { value: 'phone', label: 'Phone call' },
]

const STATUS_FILTERS = [
  { value: 'open', label: 'Open (requested / assigned / scheduled)' },
  { value: 'requested', label: 'Requested' },
  { value: 'assigned', label: 'Assigned' },
  { value: 'scheduled', label: 'Scheduled' },
  { value: 'completed', label: 'Completed' },
  { value: 'cancelled', label: 'Cancelled' },
  { value: 'rejected', label: 'Rejected' },
]

const TODAY = new Date().toISOString().slice(0, 10)

const EMPTY_FORM = {
  topic: '',
  description: '',
  preferred_date: '',
  slot: 'morning',
  contact_preference: 'in_app',
  farmer_notes: '',
  attachment: null,
}

const ATTACHMENT_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp', '.pdf']
const MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024

function RequestModal({ open, onClose, onCreated }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (open) {
      setForm(EMPTY_FORM)
      setError(null)
    }
  }, [open])

  const errors = fieldErrors(error)
  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    const payload = {
      topic: form.topic.trim(),
      description: form.description.trim(),
      preferred_date: form.preferred_date,
      slot: form.slot,
      contact_preference: form.contact_preference,
    }
    if (form.farmer_notes.trim()) payload.farmer_notes = form.farmer_notes.trim()

    // Client-side mirrors of the serializer validators.
    if (payload.topic.length < 3) {
      setError({ friendly: { errors: { topic: ['Describe the topic in a few words.'] } } })
      return
    }
    if (payload.description.length < 15) {
      setError({ friendly: { errors: { description: ['Add the crop, area and what you have already tried — at least 15 characters.'] } } })
      return
    }
    if (!payload.preferred_date) {
      setError({ friendly: { errors: { preferred_date: ['Preferred date is required.'] } } })
      return
    }
    if (form.attachment) {
      const name = form.attachment.name.toLowerCase()
      if (!ATTACHMENT_EXTENSIONS.some((ext) => name.endsWith(ext))) {
        setError({ friendly: { errors: { attachment: ['Upload a JPG, PNG, WebP or PDF file.'] } } })
        return
      }
      if (form.attachment.size > MAX_ATTACHMENT_BYTES) {
        setError({ friendly: { errors: { attachment: ['Attachments stay under 10 MB.'] } } })
        return
      }
      payload.attachment = form.attachment
    }

    setBusy(true)
    setError(null)
    try {
      if (payload.attachment) await consultations.createWithAttachment(payload)
      else await consultations.create(payload)
      toast.success('Consultation request submitted — it is now in the review queue.')
      onCreated()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Request a consultation" size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <p className="sm:col-span-2 rounded-lg border border-cream-300 bg-cream-50 px-3 py-2 text-xs text-forest-600">
          This opens a request for the AgriSathi review team. It is not a confirmed booking or a
          guaranteed meeting — the team reviews each request and updates its status here.
        </p>
        <Field label="Topic" htmlFor="topic" error={errors.topic} required className="sm:col-span-2">
          <TextInput id="topic" value={form.topic} onChange={update('topic')} error={errors.topic} placeholder="e.g. Yellowing leaves in cotton at boll stage" />
        </Field>
        <Field label="Describe your situation" htmlFor="description" error={errors.description} required className="sm:col-span-2" hint="Include crop, area, symptoms and what you have already tried.">
          <TextArea id="description" rows={4} value={form.description} onChange={update('description')} error={errors.description} />
        </Field>
        <Field label="Preferred date" htmlFor="preferred_date" error={errors.preferred_date} required hint="Today or a future date.">
          <TextInput id="preferred_date" type="date" min={TODAY} value={form.preferred_date} onChange={update('preferred_date')} error={errors.preferred_date} />
        </Field>
        <Field label="Preferred slot" htmlFor="slot" error={errors.slot}>
          <Select id="slot" value={form.slot} onChange={update('slot')} options={SLOT_OPTIONS} />
        </Field>
        <Field label="How should we contact you?" htmlFor="contact_preference" error={errors.contact_preference}>
          <Select id="contact_preference" value={form.contact_preference} onChange={update('contact_preference')} options={CONTACT_OPTIONS} />
        </Field>
        <Field label="Anything else? (optional)" htmlFor="farmer_notes" error={errors.farmer_notes} className="sm:col-span-2">
          <TextArea id="farmer_notes" rows={2} value={form.farmer_notes} onChange={update('farmer_notes')} />
        </Field>
        <Field
          label="Photo or PDF (optional)"
          htmlFor="attachment"
          error={errors.attachment}
          className="sm:col-span-2"
          hint="A photo of the affected crop, a soil test or a receipt. JPG, PNG, WebP or PDF up to 10 MB."
        >
          <input
            id="attachment"
            type="file"
            accept=".jpg,.jpeg,.png,.webp,.pdf"
            className="input"
            onChange={(event) => setForm((f) => ({ ...f, attachment: event.target.files?.[0] ?? null }))}
          />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy}>Submit request</Button>
        </div>
      </form>
    </Modal>
  )
}

function ConsultationCard({ item, onCancel, onDelete, busy }) {
  const canCancel = Boolean(item.is_open)
  // Backend destroy() blocks scheduled/completed; mirror that so we never show a doomed button.
  const canDelete = ['requested', 'assigned', 'cancelled', 'rejected'].includes(item.status)

  return (
    <Card className="mb-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-base font-semibold text-forest-900">{item.topic}</h3>
            <StatusBadge status={item.status} label={item.status_display} />
          </div>
          <p className="mt-1 whitespace-pre-line text-sm text-forest-700">{item.description}</p>
        </div>
        <span className="text-xs text-forest-500">Requested {dateOnly(item.created_at)}</span>
      </div>

      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
        <div className="flex items-start gap-2">
          <Calendar size={16} className="mt-0.5 text-forest-400" aria-hidden="true" />
          <div>
            <dt className="text-xs uppercase tracking-wide text-forest-500">Preferred date</dt>
            <dd className="font-medium text-forest-800">{dateOnly(item.preferred_date)}</dd>
          </div>
        </div>
        <div className="flex items-start gap-2">
          <Clock size={16} className="mt-0.5 text-forest-400" aria-hidden="true" />
          <div>
            <dt className="text-xs uppercase tracking-wide text-forest-500">Slot</dt>
            <dd className="font-medium text-forest-800">{item.slot_display}</dd>
          </div>
        </div>
        <div className="flex items-start gap-2">
          {item.contact_preference === 'phone' ? (
            <Phone size={16} className="mt-0.5 text-forest-400" aria-hidden="true" />
          ) : (
            <MessageSquare size={16} className="mt-0.5 text-forest-400" aria-hidden="true" />
          )}
          <div>
            <dt className="text-xs uppercase tracking-wide text-forest-500">Contact</dt>
            <dd className="font-medium text-forest-800">{item.contact_preference_display}</dd>
          </div>
        </div>
      </dl>

      {item.assigned_expert ? (
        <p className="mt-3 text-sm text-forest-600">
          <span className="font-semibold">Handler (internal):</span> {item.assigned_expert}
        </p>
      ) : null}

      {item.farmer_notes ? (
        <p className="mt-2 text-sm text-forest-600">
          <span className="font-semibold">Your note:</span> {item.farmer_notes}
        </p>
      ) : null}

      {item.attachment ? (
        <a
          href={item.attachment}
          target="_blank"
          rel="noreferrer"
          className="link mt-2 inline-flex items-center gap-1 text-sm"
        >
          <Paperclip size={14} aria-hidden="true" />
          {item.attachment_name || 'Open attachment'}
        </a>
      ) : null}

      {item.expert_feedback ? (
        <div className="mt-3 rounded-lg border border-forest-200 bg-forest-50 px-3 py-2 text-sm text-forest-800">
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Feedback from the team</p>
          <p className="mt-1 whitespace-pre-line">{item.expert_feedback}</p>
        </div>
      ) : (
        <p className="mt-2 text-xs italic text-forest-400">No written feedback yet — the team adds it after review.</p>
      )}

      <p className="mt-3 flex items-center gap-1 text-xs text-forest-500">
        <Badge tone="neutral">Note</Badge> {item.status_note}
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        {canCancel && (
          <Button variant="secondary" icon={XCircle} loading={busy === `cancel-${item.id}`} onClick={() => onCancel(item)}>
            Cancel request
          </Button>
        )}
        {canDelete && (
          <Button variant="ghost" icon={Trash2} className="text-red-600 hover:bg-red-50" loading={busy === `delete-${item.id}`} onClick={() => onDelete(item)}>
            Delete
          </Button>
        )}
      </div>
    </Card>
  )
}

/** Mirrors consultations/views.py respond(): these three statuses are the only closable ones. */
const RESPONSE_OUTCOMES = [
  { value: 'scheduled', label: 'Scheduled — arrange a call' },
  { value: 'completed', label: 'Completed — guidance given' },
  { value: 'rejected', label: 'Rejected — outside what AgriSathi advises on' },
]

function ExpertRequestCard({ item, username, busy, onClaim, onRespond }) {
  const [form, setForm] = useState({ feedback: '', status: 'completed' })
  const isMine = Boolean(item.assigned_to) && item.assigned_to === username
  const tooShort = form.feedback.trim().length < 20

  return (
    <Card className="mb-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-base font-semibold text-forest-900">{item.topic}</h3>
            <StatusBadge status={item.status} label={item.status_display} />
            {isMine ? <Badge tone="success">Claimed by you</Badge> : null}
            {!isMine && item.assigned_to ? <Badge tone="neutral">Claimed by {item.assigned_to}</Badge> : null}
          </div>
          <p className="mt-1 text-xs text-forest-500">
            From {item.farmer} · wants {dateOnly(item.preferred_date)} · {item.slot_display} ·{' '}
            {item.contact_preference_display} · raised {dateOnly(item.created_at)}
          </p>
        </div>
      </div>

      <p className="mt-3 whitespace-pre-line text-sm text-forest-700">{item.description}</p>
      {item.farmer_notes ? (
        <p className="mt-2 text-sm text-forest-600">
          <span className="font-semibold">Farmer note:</span> {item.farmer_notes}
        </p>
      ) : null}

      {item.attachment ? (
        <a
          href={item.attachment}
          target="_blank"
          rel="noreferrer"
          className="link mt-2 inline-flex items-center gap-1 text-sm"
        >
          <Paperclip size={14} aria-hidden="true" />
          {item.attachment_name || 'Open attachment'}
        </a>
      ) : null}

      {item.expert_feedback ? (
        <div className="mt-3 rounded-lg border border-forest-200 bg-forest-50 px-3 py-2 text-sm text-forest-800">
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Your guidance so far</p>
          <p className="mt-1 whitespace-pre-line">{item.expert_feedback}</p>
        </div>
      ) : null}

      {isMine && (
        <div className="mt-4 grid gap-3">
          <Field
            label="Guidance for the farmer"
            htmlFor={`feedback-${item.id}`}
            hint="At least 20 characters. The farmer sees this text and gets a notification."
            error={tooShort && form.feedback ? 'Write at least a sentence (20 characters).' : undefined}
          >
            <TextArea
              id={`feedback-${item.id}`}
              rows={3}
              value={form.feedback}
              onChange={(e) => setForm((f) => ({ ...f, feedback: e.target.value }))}
              placeholder="What you recommend, why, and what to watch for over the next week."
            />
          </Field>
          <div className="flex flex-wrap items-end gap-2">
            <div className="w-64">
              <Field label="Close the request as">
                <Select
                  value={form.status}
                  onChange={(e) => setForm((f) => ({ ...f, status: e.target.value }))}
                  options={RESPONSE_OUTCOMES}
                />
              </Field>
            </div>
            <Button
              icon={Send}
              loading={busy === `respond-${item.id}`}
              disabled={tooShort}
              onClick={() => onRespond(item, { feedback: form.feedback.trim(), status: form.status })}
            >
              Send guidance
            </Button>
          </div>
          <p className="text-xs text-forest-500">
            Django rejects this call unless the request is assigned to you, so claiming is not just
            a UI step.
          </p>
        </div>
      )}

      {!item.assigned_to && (
        <div className="mt-4">
          <Button icon={CheckCircle2} loading={busy === `claim-${item.id}`} onClick={() => onClaim(item)}>
            Claim this request
          </Button>
        </div>
      )}
    </Card>
  )
}

function ExpertQueue({ rows, res, username, busy, onClaim, onRespond }) {
  return (
    <Card
      title="Farmer requests waiting for an expert"
      subtitle="Unclaimed requests plus the ones assigned to you, oldest preferred date first"
      action={
        <Button variant="ghost" onClick={res.reload} loading={res.loading}>
          Refresh
        </Button>
      }
    >
      {res.loading ? (
        <Loading label="Loading the queue…" />
      ) : res.error ? (
        <ErrorState error={res.error} onRetry={res.reload} />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title="Nothing is waiting for you"
          message="No open request is unclaimed or assigned to you. Closed requests stay under My requests."
        />
      ) : (
        rows.map((item) => (
          <ExpertRequestCard
            key={item.id}
            item={item}
            username={username}
            busy={busy}
            onClaim={onClaim}
            onRespond={onRespond}
          />
        ))
      )}
    </Card>
  )
}

function ExpertDirectory() {
  const [search, setSearch] = useState('')
  const [onlyAvailable, setOnlyAvailable] = useState('')
  const res = useApi(
    () =>
      consultations.experts.list({
        page_size: 100,
        search: search || undefined,
        available: onlyAvailable || undefined,
      }),
    [search, onlyAvailable],
  )
  const experts = res.data?.results ?? []
  const time = (value) => (value ? String(value).slice(0, 5) : '')

  return (
    <Card
      title="Verified experts"
      subtitle="Profiles published by experts with an approved AgriSathi expert role. Requests still go to the review desk — an expert is assigned there, not booked directly."
      action={<SearchBox value={search} onChange={setSearch} placeholder="Search name, crop or topic…" className="w-64" />}
    >
      <div className="mb-4 max-w-xs">
        <Field label="Availability">
          <Select
            value={onlyAvailable}
            onChange={(event) => setOnlyAvailable(event.target.value)}
            placeholder="All experts"
            options={[{ value: '1', label: 'Accepting requests only' }]}
          />
        </Field>
      </div>

      {res.loading ? (
        <Loading label="Loading the directory…" />
      ) : res.error ? (
        <ErrorState error={res.error} onRetry={res.reload} />
      ) : experts.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No experts match"
          message="No verified expert has published a profile matching this search yet. Clear the filters to see everyone."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {experts.map((expert) => (
            <div key={expert.id} className="card flex flex-col gap-3 p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="font-semibold text-forest-900">{expert.display_name}</p>
                  <p className="mt-0.5 text-xs text-forest-500">{expert.headline || 'No headline published yet.'}</p>
                </div>
                <Badge tone={expert.has_capacity ? 'success' : 'warning'}>
                  {expert.has_capacity ? 'Accepting requests' : 'Not taking new work'}
                </Badge>
              </div>

              {expert.bio ? <p className="line-clamp-3 text-sm text-forest-600">{expert.bio}</p> : null}

              {expert.expertise_list?.length ? (
                <div className="flex flex-wrap gap-1">
                  {expert.expertise_list.map((topic) => (
                    <Badge key={topic} tone="info">{topic}</Badge>
                  ))}
                </div>
              ) : null}

              <p className="flex items-center gap-1 text-xs text-forest-500">
                <Award size={13} aria-hidden="true" />
                {expert.years_experience} year{expert.years_experience === 1 ? '' : 's'} of experience
                {expert.languages ? ` · ${expert.languages}` : ''}
              </p>
              <p className="text-xs text-forest-500">
                Open requests: {expert.open_request_count} of {expert.max_open_requests} carried
              </p>

              <div className="mt-auto border-t border-forest-100 pt-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Weekly windows</p>
                {expert.availability?.length ? (
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {expert.availability.map((window) => (
                      <span key={window.id} className="rounded-full bg-cream-100 px-2 py-0.5 text-xs text-forest-700">
                        {window.weekday_display} {time(window.start_time)}–{time(window.end_time)}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="mt-1 text-xs text-forest-400">No availability windows published.</p>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}

export default function Consultations() {
  const toast = useToast()
  const { hasWorkspace, user } = useAuth()
  const [tab, setTab] = useState('mine')
  const [modalOpen, setModalOpen] = useState(false)
  const [actionError, setActionError] = useState(null)
  const [busy, setBusy] = useState(null)
  const [confirm, setConfirm] = useState(null)

  const list = useList((p) => consultations.list(p), { initialFilters: { status: '' }, pageSize: 10 })
  const rows = list.rows || []

  const canWorkQueue = hasWorkspace('expert')
  const queueRes = useApi(() => consultations.queue(), [tab], { skip: tab !== 'queue' || !canWorkQueue })
  const queueRows = queueRes.data?.results ?? queueRes.data ?? []

  const counts = useMemo(() => ({ shown: list.count }), [list.count])

  async function runAction(item, kind) {
    setBusy(`${kind}-${item.id}`)
    setActionError(null)
    try {
      if (kind === 'cancel') await consultations.cancel(item.id)
      else await consultations.remove(item.id)
      toast.success(kind === 'cancel' ? 'Consultation request cancelled.' : 'Request deleted.')
      setConfirm(null)
      list.reload()
    } catch (err) {
      const friendly = err.friendly || { message: err.message }
      setActionError({ message: friendly.message || 'That action could not be completed.' })
      toast.error(errorMessage(err))
    } finally {
      setBusy(null)
    }
  }

  async function claimRequest(item) {
    setBusy(`claim-${item.id}`)
    setActionError(null)
    try {
      await consultations.claim(item.id)
      toast.success('Request claimed. The farmer is now notified that you are handling it.')
      queueRes.reload()
      list.reload()
    } catch (err) {
      setActionError({ message: errorMessage(err) })
      toast.error(errorMessage(err))
    } finally {
      setBusy(null)
    }
  }

  async function respondRequest(item, payload) {
    setBusy(`respond-${item.id}`)
    setActionError(null)
    try {
      await consultations.respond(item.id, payload)
      toast.success('Guidance saved and the farmer has been notified.')
      queueRes.reload()
      list.reload()
    } catch (err) {
      setActionError({ message: errorMessage(err) })
      toast.error(errorMessage(err))
    } finally {
      setBusy(null)
    }
  }

  const tabs = [{ value: 'mine', label: `My requests (${counts.shown})` }]
  if (canWorkQueue) {
    tabs.push({
      value: 'queue',
      label: queueRes.loading ? 'Expert queue (…)' : `Expert queue (${queueRows.length})`,
    })
  }
  tabs.push({ value: 'directory', label: 'Expert directory' })

  return (
    <div>
      <PageHeader
        title="Expert Consultations"
        description={
          canWorkQueue
            ? 'Track the requests you raised, and answer the farmer requests waiting for a verified expert.'
            : 'Open a request for the AgriSathi review team and track its status. A request is not a confirmed booking.'
        }
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Consultations' }]}
        actions={
          hasWorkspace('farmer') ? (
            <Button icon={Plus} onClick={() => setModalOpen(true)}>
              Request a consultation
            </Button>
          ) : null
        }
      />

      <Tabs tabs={tabs} active={tab} onChange={setTab} />

      {actionError && (
        <div className="mb-3">
          <ErrorState error={actionError} onRetry={() => setActionError(null)} />
        </div>
      )}

      {tab === 'queue' ? (
        <ExpertQueue
          rows={queueRows}
          res={queueRes}
          username={user?.username}
          busy={busy}
          onClaim={claimRequest}
          onRespond={respondRequest}
        />
      ) : tab === 'directory' ? (
        <ExpertDirectory />
      ) : (
      <Card
        title="My consultation requests"
        action={<SearchBox value={list.search} onChange={list.setSearch} placeholder="Search topic or description…" className="w-56" />}
      >
        <div className="mb-4 max-w-sm">
          <Field label="Status">
            <Select value={list.filters.status ?? ''} onChange={(e) => list.setFilter('status', e.target.value)} placeholder="All statuses" options={STATUS_FILTERS} />
          </Field>
        </div>

        {list.loading ? (
          <Loading label="Loading your consultations…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={ClipboardList}
            title="No consultation requests yet"
            message="Ask the AgriSathi team for a guided consultation on a crop, pest or input decision. The team reviews requests and updates the status here."
            action={<Button icon={Plus} onClick={() => setModalOpen(true)}>Request a consultation</Button>}
          />
        ) : (
          rows.map((item) => (
            <ConsultationCard
              key={item.id}
              item={item}
              busy={busy}
              onCancel={(it) => setConfirm({ item: it, kind: 'cancel' })}
              onDelete={(it) => setConfirm({ item: it, kind: 'delete' })}
            />
          ))
        )}

        <Pagination page={list.page} next={list.next} previous={list.previous} onPage={list.setPage} count={list.count} />
      </Card>
      )}


      <RequestModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={() => {
          setModalOpen(false)
          setTab('mine')
          list.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.kind === 'delete' ? 'Delete this request?' : 'Cancel this consultation request?'}
        message={
          confirm?.kind === 'delete'
            ? `The record for "${confirm?.item?.topic}" will be permanently removed. This cannot be undone.`
            : `This closes the request "${confirm?.item?.topic}" so the team will no longer review it.`
        }
        confirmLabel={confirm?.kind === 'delete' ? 'Delete' : 'Cancel request'}
        loading={busy === `${confirm?.kind}-${confirm?.item?.id}`}
        onConfirm={() => confirm && runAction(confirm.item, confirm.kind)}
        onCancel={() => setConfirm(null)}
      />
    </div>
  )
}
