import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Archive,
  Ban,
  CalendarDays,
  ClipboardList,
  CircleDollarSign,
  Eye,
  FileText,
  Hourglass,
  Paperclip,
  Plus,
  RefreshCw,
  Scale,
  Send,
  Trash2,
  Upload,
  XCircle,
} from 'lucide-react'
import {
  insurance,
  insuranceClaims,
  insurancePolicies,
} from '../../services/insurance'
import { useApi } from '../../hooks/useApi'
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
  Pagination,
  Select,
  StatCard,
  Table,
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateOnly, dateTime, errorMessage, fieldErrors, money, num, toDateInputValue } from '../../utils/format'

/*
 * Honesty rules on this page:
 *  - A claim is what the FARMER REPORTED. AgriSathi records it and moves it through a tracking
 *    status machine; it never decides a payout, never says a claim is "approved", and never
 *    speaks for the insurer. The insurer is the only authority, and its words are recorded here
 *    as free text (`insurer_reference`, `decision_notes`, `settlement_amount`) by a partner or an
 *    AgriSathi administrator.
 *  - Transition buttons appear only where the server's `can_*` booleans allow the current account.
 *    Under review / settle / decline / close are administrator moves; the farmer sees file / withdraw.
 *  - Evidence files are private: this UI lists their metadata and lets the uploader remove them,
 *    but exposes no public link (the app serves them only through the authenticated API).
 */

const LOSS_TYPES = [
  { value: 'drought', label: 'Drought' },
  { value: 'flood', label: 'Flood' },
  { value: 'hail', label: 'Hail' },
  { value: 'pest', label: 'Pest' },
  { value: 'disease', label: 'Disease' },
  { value: 'fire', label: 'Fire' },
  { value: 'storm', label: 'Storm' },
  { value: 'other', label: 'Other' },
]

const CLAIM_STATUSES = [
  { value: 'draft', label: 'Draft' },
  { value: 'submitted', label: 'Submitted' },
  { value: 'under_review', label: 'Under review' },
  { value: 'settled', label: 'Settled' },
  { value: 'declined', label: 'Declined' },
  { value: 'withdrawn', label: 'Withdrawn' },
  { value: 'closed', label: 'Closed' },
]

const CLAIM_TONES = {
  draft: 'neutral',
  submitted: 'info',
  under_review: 'warning',
  settled: 'success',
  declined: 'danger',
  withdrawn: 'neutral',
  closed: 'neutral',
}

function ClaimStatusBadge({ status, label }) {
  if (!status) return <span className="text-sm text-forest-400">—</span>
  return <Badge tone={CLAIM_TONES[status] || 'neutral'}>{(label || status).replace(/_/g, ' ')}</Badge>
}

function fmtBytes(n) {
  if (n === null || n === undefined) return '—'
  if (n < 1024) return `${n} B`
  if (n < 1048576) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / 1048576).toFixed(1)} MB`
}

function labelOf(options, value, fallback = '—') {
  return options.find((o) => o.value === value)?.label ?? value ?? fallback
}

/* ------------------------------------------------------------- new claim modal */

const EMPTY_CLAIM = {
  policy: '',
  loss_type: 'flood',
  event_date: '',
  estimated_loss: '',
  affected_area: '',
  description: '',
  insurer_reference: '',
  next_action: '',
  next_action_due: '',
}

function NewClaimModal({ open, policyOptions, defaultPolicy, onClose, onCreated }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_CLAIM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm({ ...EMPTY_CLAIM, policy: defaultPolicy ? String(defaultPolicy) : '' })
  }, [open, defaultPolicy])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const chosen = policyOptions.find((p) => String(p.id) === String(form.policy))

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    const payload = {
      policy: Number(form.policy),
      loss_type: form.loss_type,
      event_date: form.event_date,
      estimated_loss: form.estimated_loss,
      description: form.description,
    }
    if (form.affected_area) payload.affected_area = form.affected_area
    if (form.insurer_reference) payload.insurer_reference = form.insurer_reference
    if (form.next_action) payload.next_action = form.next_action
    if (form.next_action_due) payload.next_action_due = form.next_action_due
    try {
      await insuranceClaims.create(payload)
      toast.success('Draft claim opened. Check the details, then submit it.')
      onCreated()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)
  const canSubmit = form.policy && form.event_date && form.estimated_loss && form.description.trim()

  return (
    <Modal open={open} onClose={onClose} title="Open a claim" size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Policy" htmlFor="policy" error={errors.policy} required className="sm:col-span-2">
          <Select
            id="policy"
            value={form.policy}
            onChange={update('policy')}
            error={errors.policy}
            placeholder="Select one of your policies"
            required
            options={policyOptions.map((p) => ({
              value: String(p.id),
              label: p.status === 'closed'
                ? `${p.policy_number} · ${p.crop_name} (closed)`
                : `${p.policy_number} · ${p.crop_name}`,
            }))}
          />
        </Field>
        {chosen && (
          <p className="sm:col-span-2 -mt-1 flex items-center gap-1 text-xs text-forest-500">
            <CalendarDays size={12} /> Cover {dateOnly(chosen.start_date)} – {dateOnly(chosen.end_date)}
            {' · the loss date must fall inside this window.'}
          </p>
        )}
        <Field label="Type of loss" htmlFor="loss_type" error={errors.loss_type} required>
          <Select id="loss_type" value={form.loss_type} onChange={update('loss_type')} options={LOSS_TYPES} required />
        </Field>
        <Field label="Date of loss" htmlFor="event_date" error={errors.event_date} required>
          <TextInput id="event_date" type="date" value={form.event_date} onChange={update('event_date')} error={errors.event_date} required />
        </Field>
        <Field
          label="Estimated loss"
          htmlFor="estimated_loss"
          error={errors.estimated_loss}
          required
          hint="Your own estimate. AgriSathi does not compute a payout."
        >
          <TextInput id="estimated_loss" type="number" min="0" step="0.01" inputMode="decimal" value={form.estimated_loss} onChange={update('estimated_loss')} error={errors.estimated_loss} required />
        </Field>
        <Field
          label="Affected area (optional)"
          htmlFor="affected_area"
          error={errors.affected_area}
          hint="In the policy’s own area unit."
        >
          <TextInput id="affected_area" type="number" min="0" step="0.001" inputMode="decimal" value={form.affected_area} onChange={update('affected_area')} error={errors.affected_area} />
        </Field>
        <Field label="What happened" htmlFor="description" error={errors.description} required className="sm:col-span-2">
          <TextArea id="description" rows={3} value={form.description} onChange={update('description')} error={errors.description} required placeholder="Describe the loss in your own words." />
        </Field>
        <Field
          label="Insurer reference (optional)"
          htmlFor="insurer_reference"
          error={errors.insurer_reference}
          hint="Whatever the insurer called this claim — free text, not verified."
        >
          <TextInput id="insurer_reference" value={form.insurer_reference} onChange={update('insurer_reference')} error={errors.insurer_reference} />
        </Field>
        <Field label="What you still must do (optional)" htmlFor="next_action" error={errors.next_action}>
          <TextInput id="next_action" value={form.next_action} onChange={update('next_action')} error={errors.next_action} />
        </Field>
        <Field label="Deadline you set (optional)" htmlFor="next_action_due" error={errors.next_action_due}>
          <TextInput id="next_action_due" type="date" value={form.next_action_due} onChange={update('next_action_due')} error={errors.next_action_due} />
        </Field>
        <p className="sm:col-span-2 text-xs text-forest-500">
          Opening a claim records your report — it does not mean the insurer has agreed anything. Submit it when the
          details are right.
        </p>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy} disabled={!canSubmit}>Open draft claim</Button>
        </div>
      </form>
    </Modal>
  )
}

/* ------------------------------------------------------------- claim detail modal */

// Which service call each transition maps to, and what input it needs. Every button here is
// gated by the matching `can_*` flag the server computed for this account.
const ACTIONS = [
  { key: 'submit', label: 'Submit to insurer', icon: Send, can: 'can_submit', variant: 'primary', amount: false, noteRequired: false },
  { key: 'withdraw', label: 'Withdraw claim', icon: Ban, can: 'can_withdraw', variant: 'secondary', amount: false, noteRequired: false },
  { key: 'requestReview', label: 'Move to under review', icon: Eye, can: 'can_request_review', variant: 'secondary', amount: false, noteRequired: false },
  { key: 'settle', label: 'Record settlement', icon: CircleDollarSign, can: 'can_settle', variant: 'primary', amount: true, noteRequired: false },
  { key: 'decline', label: 'Record decline', icon: XCircle, can: 'can_decline', variant: 'danger', amount: false, noteRequired: true },
  { key: 'close', label: 'Close claim', icon: Archive, can: 'can_close', variant: 'secondary', amount: false, noteRequired: false },
]

function runTransition(action, id, form) {
  switch (action.key) {
    case 'submit':
      return insurance.submit(id)
    case 'withdraw':
      return insurance.withdraw(id, form.note)
    case 'requestReview':
      return insurance.requestReview(id, form.note)
    case 'settle':
      return insurance.settle(id, form.amount, form.note)
    case 'decline':
      return insurance.decline(id, form.note)
    case 'close':
      return insurance.close(id, form.note)
    default:
      return Promise.reject(new Error('Unknown action'))
  }
}

function Fact({ label, children }) {
  return (
    <div className="rounded-lg border border-cream-300 bg-cream-50 px-3 py-2">
      <p className="text-xs font-medium uppercase tracking-wide text-forest-500">{label}</p>
      <p className="mt-0.5 text-sm text-forest-800">{children}</p>
    </div>
  )
}

function ClaimDetailModal({ claimId, onClose, onChanged }) {
  const toast = useToast()
  const [claim, setClaim] = useState(null)
  const [docs, setDocs] = useState([])
  const [events, setEvents] = useState([])
  const [loadError, setLoadError] = useState(null)
  const [pending, setPending] = useState(null)
  const [form, setForm] = useState({ note: '', amount: '' })
  const [actionError, setActionError] = useState(null)
  const [busyKey, setBusyKey] = useState(null)
  const [file, setFile] = useState(null)
  const [docLabel, setDocLabel] = useState('')
  const [uploadBusy, setUploadBusy] = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const [deleteDocId, setDeleteDocId] = useState(null)

  const reload = useCallback(async () => {
    if (!claimId) return
    try {
      const [c, d, t] = await Promise.all([
        insuranceClaims.get(claimId),
        insurance.documents(claimId),
        insurance.timeline(claimId),
      ])
      setClaim(c)
      setDocs(d.results ?? [])
      setEvents(t ?? [])
      setLoadError(null)
    } catch (err) {
      setLoadError(err.friendly || err)
    }
  }, [claimId])

  useEffect(() => {
    if (!claimId) return
    setPending(null)
    setForm({ note: '', amount: '' })
    setActionError(null)
    reload()
  }, [claimId, reload])

  const errors = fieldErrors(actionError)

  async function confirmAction() {
    setBusyKey(pending.key)
    setActionError(null)
    try {
      const updated = await runTransition(pending, claim.id, form)
      setClaim(updated)
      const [d, t] = await Promise.all([insurance.documents(claim.id), insurance.timeline(claim.id)])
      setDocs(d.results ?? [])
      setEvents(t ?? [])
      toast.success(`Claim is now “${updated.status_display}”.`)
      setPending(null)
      setForm({ note: '', amount: '' })
      onChanged()
    } catch (err) {
      setActionError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusyKey(null)
    }
  }

  async function uploadEvidence(event) {
    event.preventDefault()
    if (!file) {
      toast.error('Choose a file to upload first.')
      return
    }
    setUploadBusy(true)
    setUploadError(null)
    const fd = new FormData()
    fd.append('file', file)
    if (docLabel) fd.append('label', docLabel)
    try {
      await insurance.addDocument(claim.id, fd)
      toast.success('Evidence attached.')
      setFile(null)
      setDocLabel('')
      const [d, t] = await Promise.all([insurance.documents(claim.id), insurance.timeline(claim.id)])
      setDocs(d.results ?? [])
      setEvents(t ?? [])
      const fresh = await insuranceClaims.get(claim.id)
      setClaim(fresh)
      onChanged()
    } catch (err) {
      setUploadError(err)
      toast.error(errorMessage(err))
    } finally {
      setUploadBusy(false)
    }
  }

  async function removeDocument(document) {
    setDeleteDocId(document.id)
    try {
      await insurance.deleteDocument(document.id)
      toast.success('Evidence removed.')
      const [d, t] = await Promise.all([insurance.documents(claim.id), insurance.timeline(claim.id)])
      setDocs(d.results ?? [])
      setEvents(t ?? [])
      onChanged()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteDocId(null)
    }
  }

  const pendingInvalid =
    pending && ((pending.amount && !(Number(form.amount) > 0)) || (pending.noteRequired && !form.note.trim()))

  const body = (
    <div className="space-y-5">
      {/* header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-forest-800">{claim.policy_label}</p>
          <p className="mt-0.5 flex flex-wrap items-center gap-2 text-sm text-forest-500">
            <ClaimStatusBadge status={claim.status} label={claim.status_display} />
            <Badge tone="neutral">{claim.loss_type_display}</Badge>
            {claim.is_open && <Badge tone="info">open</Badge>}
          </p>
        </div>
        <p className="text-xs text-forest-500">Claim #{claim.id}</p>
      </div>

      <div className="grid gap-2 sm:grid-cols-3">
        <Fact label="Date of loss">{dateOnly(claim.event_date)}</Fact>
        <Fact label="Estimated loss">{money(claim.estimated_loss)}</Fact>
        <Fact label="Affected area">
          {claim.affected_area == null ? '—' : `${num(claim.affected_area, 3)}`}
        </Fact>
      </div>

      {claim.description && (
        <p className="rounded-lg border border-forest-100 bg-white px-3 py-2 text-sm text-forest-700">{claim.description}</p>
      )}

      <div className="grid gap-2 sm:grid-cols-2">
        <Fact label="Insurer reference">{claim.insurer_reference || '—'}</Fact>
        <Fact label="Next action you set">
          {claim.next_action || '—'}
          {claim.next_action_due ? ` · by ${dateOnly(claim.next_action_due)}` : ''}
        </Fact>
        {claim.settlement_amount != null && (
          <Fact label="Settlement amount recorded">
            {money(claim.settlement_amount)}
            <span className="mt-0.5 block text-xs font-normal text-forest-500">
              Typed from the insurer’s letter — AgriSathi does not compute or approve it.
            </span>
          </Fact>
        )}
        {claim.decision_notes ? <Fact label="Decision notes (insurer’s words)">{claim.decision_notes}</Fact> : null}
      </div>

      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-forest-500">
        <span>Filed: {claim.submitted_at ? dateTime(claim.submitted_at) : '—'}</span>
        <span>Decided: {claim.decided_at ? dateTime(claim.decided_at) : '—'}</span>
        <span>Closed: {claim.closed_at ? dateTime(claim.closed_at) : '—'}</span>
        {claim.days_to_decision != null && (
          <span className="flex items-center gap-1">
            <Hourglass size={12} /> {claim.days_to_decision} day(s) filed→decided
          </span>
        )}
      </div>

      {/* transitions */}
      <div className="rounded-xl2 border border-forest-100 p-3">
        <p className="mb-2 text-sm font-semibold text-forest-800">Update the claim</p>
        {ACTIONS.filter((a) => claim[a.can]).length === 0 ? (
          <p className="text-sm text-forest-500">
            No further moves are available to your account for this claim. A settled or declined claim is
            closed by an AgriSathi administrator; a withdrawn or closed claim is finished.
          </p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {ACTIONS.filter((a) => claim[a.can]).map((a) => (
              <Button
                key={a.key}
                variant={a.variant}
                icon={a.icon}
                loading={busyKey === a.key && !pending}
                onClick={() => {
                  setActionError(null)
                  setForm({ note: '', amount: '' })
                  setPending(a)
                }}
              >
                {a.label}
              </Button>
            ))}
          </div>
        )}

        {pending && (
          <div className="mt-3 space-y-3 rounded-lg border border-cream-300 bg-cream-50 p-3">
            <p className="text-sm font-medium text-forest-700">{pending.label} — confirm</p>
            <FormErrors errors={errors} />
            {pending.amount && (
              <Field label="Settled amount (from the insurer’s letter)" htmlFor="settle-amount" error={errors.settlement_amount} required>
                <TextInput
                  id="settle-amount"
                  type="number"
                  min="0.01"
                  step="0.01"
                  inputMode="decimal"
                  value={form.amount}
                  onChange={(e) => setForm((f) => ({ ...f, amount: e.target.value }))}
                  error={errors.settlement_amount}
                  required
                />
              </Field>
            )}
            <Field
              label={pending.noteRequired ? 'Reason (required)' : 'Note (optional)'}
              htmlFor="action-note"
              error={pending.noteRequired ? errors.note : undefined}
            >
              <TextArea
                id="action-note"
                rows={2}
                value={form.note}
                onChange={(e) => setForm((f) => ({ ...f, note: e.target.value }))}
                placeholder={
                  pending.key === 'decline'
                    ? 'What the insurer said when declining.'
                    : pending.key === 'settle'
                      ? 'Reference to the insurer’s settlement letter.'
                      : 'Optional note for the record.'
                }
              />
            </Field>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setPending(null)}>Cancel</Button>
              <Button variant={pending.variant} loading={busyKey === pending.key} disabled={pendingInvalid} onClick={confirmAction}>
                Confirm
              </Button>
            </div>
          </div>
        )}
        <p className="mt-2 text-xs text-forest-500">
          AgriSathi records these moves; it does not decide them. Settlement, decline and close are logged by a
          partner or an administrator from the insurer’s own correspondence.
        </p>
      </div>

      {/* evidence */}
      <div className="rounded-xl2 border border-forest-100 p-3">
        <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-forest-800">
          <Paperclip size={16} /> Evidence ({docs.length})
        </p>
        {claim.can_add_document ? (
          <form className="mb-3 grid gap-2 sm:grid-cols-[1fr_auto] sm:items-end" onSubmit={uploadEvidence} noValidate>
            <Field label="Choose file" htmlFor="doc-file" error={uploadError ? errorMessage(uploadError) : undefined}>
              <input
                id="doc-file"
                type="file"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="input"
              />
            </Field>
            <Field label="Label (optional)" htmlFor="doc-label">
              <TextInput id="doc-label" value={docLabel} onChange={(e) => setDocLabel(e.target.value)} placeholder="e.g. Field photo 12 Oct" />
            </Field>
            <div className="sm:col-span-2 flex justify-end">
              <Button type="submit" icon={Upload} loading={uploadBusy} disabled={!file}>Upload evidence</Button>
            </div>
            <p className="text-xs text-forest-500 sm:col-span-2">
              Files up to 10&nbsp;MB. They stay private to your claim — this app serves them only through the
              authenticated API and never as a public link.
            </p>
          </form>
        ) : (
          <p className="mb-2 text-xs text-forest-500">
            Evidence can be attached while a claim is a draft, filed, under review, settled or declined — not on a
            withdrawn or closed claim.
          </p>
        )}
        {docs.length === 0 ? (
          <p className="text-sm text-forest-500">No evidence attached yet.</p>
        ) : (
          <ul className="divide-y divide-forest-50">
            {docs.map((d) => (
              <li key={d.id} className="flex items-center justify-between gap-3 py-2">
                <div className="min-w-0">
                  <p className="truncate text-sm text-forest-800">{d.label || d.file_name || 'document'}</p>
                  <p className="mt-0.5 text-xs text-forest-500">
                    {d.file_name} · {fmtBytes(d.file_size)} · by {d.uploaded_by_name || 'unknown'} · {dateTime(d.uploaded_at)}
                  </p>
                </div>
                {d.can_delete && (
                  <button
                    type="button"
                    onClick={() => removeDocument(d)}
                    aria-label="Delete evidence"
                    disabled={deleteDocId === d.id}
                    className="rounded-lg p-2 text-red-500 hover:bg-red-50 disabled:opacity-50"
                  >
                    <Trash2 size={16} />
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* timeline */}
      <div className="rounded-xl2 border border-forest-100 p-3">
        <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-forest-800">
          <Scale size={16} /> Timeline
        </p>
        {events.length === 0 ? (
          <p className="text-sm text-forest-500">No history yet.</p>
        ) : (
          <ol className="space-y-2">
            {events.map((e) => (
              <li key={e.id} className="flex items-start gap-2 text-sm">
                <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-forest-300" aria-hidden="true" />
                <div className="min-w-0">
                  <p className="text-forest-800">
                    <span className="font-medium">{e.from_status_display}</span>
                    {' → '}
                    <span className="font-medium">{e.to_status_display}</span>
                    <span className="text-forest-500"> · {e.actor_name}</span>
                  </p>
                  {e.note && <p className="mt-0.5 text-xs text-forest-500">{e.note}</p>}
                  <p className="text-xs text-forest-400">{dateTime(e.created_at)}</p>
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  )

  return (
    <Modal open={Boolean(claimId)} onClose={onClose} title={claim ? `Claim #${claim.id}` : 'Claim'} size="lg">
      {loadError ? (
        <ErrorState error={loadError} onRetry={reload} />
      ) : !claim ? (
        <Loading label="Loading claim…" />
      ) : (
        body
      )}
    </Modal>
  )
}

/* ------------------------------------------------------------------------ page */

export default function Claims() {
  const toast = useToast()
  const [searchParams] = useSearchParams()
  const policyFromUrl = searchParams.get('policy') || ''
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState('')
  const [lossFilter, setLossFilter] = useState('')
  const [policyFilter, setPolicyFilter] = useState(policyFromUrl)
  const [openOnly, setOpenOnly] = useState(false)
  const [detailId, setDetailId] = useState(null)
  const [creating, setCreating] = useState(false)

  const policiesRes = useApi(() => insurancePolicies.list({ page_size: 100 }), [])
  const policyOptions = policiesRes.data?.results ?? []

  useEffect(() => {
    setPolicyFilter(policyFromUrl)
    setPage(1)
  }, [policyFromUrl])

  const params = useMemo(
    () => ({
      page,
      page_size: 10,
      status: statusFilter || undefined,
      loss_type: lossFilter || undefined,
      policy: policyFilter || undefined,
      open: openOnly ? 'true' : undefined,
    }),
    [page, statusFilter, lossFilter, policyFilter, openOnly],
  )

  const listRes = useApi(() => insuranceClaims.list(params), [params])
  const summaryRes = useApi(() => insurance.summary(), [])

  const rows = listRes.data?.results ?? []
  const summary = summaryRes.data

  const reloadAll = () => {
    listRes.reload()
    summaryRes.reload()
  }

  async function removeClaim(claim) {
    try {
      await insuranceClaims.remove(claim.id)
      toast.success('Draft claim deleted.')
      reloadAll()
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <div>
      <PageHeader
        title="Crop insurance · Claims"
        description="Report a loss against a policy, attach your evidence, and follow the claim through a tracking status machine. AgriSathi records the claim — the insurer decides it."
        breadcrumbs={[
          { label: 'Farm', to: '/dashboard' },
          { label: 'Insurance', to: '/insurance' },
          { label: 'Claims' },
        ]}
        actions={
          <Button icon={Plus} onClick={() => setCreating(true)} disabled={policyOptions.length === 0}>
            New claim
          </Button>
        }
      />

      <div className="mb-6 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700">
        <strong>Tracking only.</strong> Filing a claim here records what you reported and moves it through draft →
        submitted → under review → settled or declined → closed. AgriSathi never says a claim is approved, never
        computes a payout, and does not speak for the insurer. Settlement figures are typed from the insurer’s letter.
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Open claims" value={summary ? summary.open_claims : '…'} icon={ClipboardList} hint="filed, awaiting decision" />
        <StatCard label="Drafts" value={summary ? summary.draft_claims : '…'} icon={FileText} tone="earth" hint="not yet filed" />
        <StatCard
          label="Settled value"
          value={summary ? (summary.settled_value === null ? '—' : money(summary.settled_value, { compact: true })) : '…'}
          icon={CircleDollarSign}
          tone="harvest"
          hint={summary?.settled_value ?? 0 ? `${summary.settled_claims} settled` : summary?.settled_value_reason || undefined}
        />
        <StatCard
          label="Avg. days to decision"
          value={summary ? (summary.avg_days_to_decision === null ? '—' : num(summary.avg_days_to_decision, 1)) : '…'}
          icon={Hourglass}
          hint={summary?.avg_days_to_decision != null ? 'across decided claims' : summary?.avg_days_to_decision_reason || undefined}
        />
      </div>

      <Card
        title="Your claims"
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Select
              value={statusFilter}
              onChange={(e) => {
                setPage(1)
                setStatusFilter(e.target.value)
              }}
              placeholder="All statuses"
              className="w-40"
              options={CLAIM_STATUSES}
            />
            <Select
              value={lossFilter}
              onChange={(e) => {
                setPage(1)
                setLossFilter(e.target.value)
              }}
              placeholder="All losses"
              className="w-36"
              options={LOSS_TYPES}
            />
            <Select
              value={policyFilter}
              onChange={(e) => {
                setPage(1)
                setPolicyFilter(e.target.value)
              }}
              placeholder="All policies"
              className="w-40"
              options={policyOptions.map((p) => ({ value: String(p.id), label: p.policy_number }))}
            />
            <Checkbox id="open-only" label="Open only" checked={openOnly} onChange={(e) => { setPage(1); setOpenOnly(e.target.checked) }} />
            <Button variant="secondary" icon={RefreshCw} onClick={reloadAll}>Reload</Button>
          </div>
        }
      >
        {listRes.loading ? (
          <Loading label="Loading claims…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={ClipboardList}
            title="No claims here"
            message={
              policyOptions.length === 0
                ? 'Add a policy first — a claim is always filed against one of your own policies.'
                : 'Open a claim when a loss hits a crop you have insured.'
            }
            action={
              policyOptions.length > 0 ? (
                <Button icon={Plus} onClick={() => setCreating(true)}>New claim</Button>
              ) : undefined
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'claim',
                header: 'Claim',
                render: (c) => (
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-forest-800">
                      {labelOf(LOSS_TYPES, c.loss_type)} loss · {c.policy_label}
                    </p>
                    <p className="mt-0.5 text-xs text-forest-500">
                      {dateOnly(c.event_date)} · filed {c.submitted_at ? dateOnly(c.submitted_at) : 'not yet'}
                    </p>
                  </div>
                ),
              },
              {
                key: 'loss',
                header: 'Estimated loss',
                align: 'right',
                render: (c) => (
                  <div className="tabular-nums text-sm">
                    <p className="font-medium text-forest-800">{money(c.estimated_loss)}</p>
                    {c.settlement_amount != null && (
                      <p className="text-xs text-forest-500">settled {money(c.settlement_amount)}</p>
                    )}
                  </div>
                ),
              },
              {
                key: 'status',
                header: 'Status',
                render: (c) => <ClaimStatusBadge status={c.status} label={c.status_display} />,
              },
              {
                key: 'next',
                header: 'Next action',
                render: (c) =>
                  c.next_action ? (
                    <span className="text-sm text-forest-700">
                      {c.next_action}
                      {c.next_action_due ? <span className="text-xs text-forest-500"> · by {dateOnly(c.next_action_due)}</span> : null}
                    </span>
                  ) : (
                    <span className="text-sm text-forest-400">—</span>
                  ),
              },
              {
                key: 'docs',
                header: 'Evidence',
                align: 'right',
                render: (c) => (
                  <span className="inline-flex items-center gap-1 text-sm text-forest-600">
                    <Paperclip size={13} /> {c.document_count}
                  </span>
                ),
              },
            ]}
            rows={rows}
            actions={(c) => (
              <span className="inline-flex flex-wrap justify-end gap-1">
                <Button variant="secondary" onClick={() => setDetailId(c.id)}>Open</Button>
                {c.can_delete && (
                  <button type="button" onClick={() => removeClaim(c)} aria-label="Delete draft claim" className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                    <Trash2 size={16} />
                  </button>
                )}
              </span>
            )}
          />
        )}
        {rows.length > 0 && (
          <Pagination
            page={page}
            next={listRes.data?.next}
            previous={listRes.data?.previous}
            count={listRes.data?.count}
            onPage={(n) => setPage(Math.max(1, n))}
          />
        )}
      </Card>

      <NewClaimModal
        open={creating}
        policyOptions={policyOptions}
        defaultPolicy={policyFilter || (policyOptions[0]?.id ?? '')}
        onClose={() => setCreating(false)}
        onCreated={() => {
          setCreating(false)
          reloadAll()
        }}
      />

      <ClaimDetailModal claimId={detailId} onClose={() => setDetailId(null)} onChanged={reloadAll} />
    </div>
  )
}
