import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Ban,
  CalendarDays,
  ClipboardCheck,
  Leaf,
  MapPin,
  Pencil,
  PlayCircle,
  Plus,
  ListChecks,
} from 'lucide-react'
import { fieldVisits } from '../../services'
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
  StatCard,
  StatusBadge,
  Table,
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateOnly, dayStatus, errorMessage, fieldErrors, toDateInputValue } from '../../utils/format'

const VISIT_STATUSES = [
  { value: 'scheduled', label: 'Scheduled' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'completed', label: 'Completed' },
  { value: 'cancelled', label: 'Cancelled' },
]

const VISIT_SLOTS = [
  { value: 'morning', label: 'Morning' },
  { value: 'afternoon', label: 'Afternoon' },
  { value: 'evening', label: 'Evening' },
]

const TODAY = new Date().toISOString().slice(0, 10)

const EMPTY_FORM = {
  farmer: '',
  farm: '',
  village: '',
  purpose: '',
  description: '',
  scheduled_date: '',
  slot: 'morning',
}

// Django's serializer validators, mirrored here so a doomed request is not sent.
const MIN_OUTCOME = 10

function VisitFormModal({ open, item, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm(
      item
        ? {
            farmer: item.farmer != null ? String(item.farmer) : '',
            farm: item.farm != null ? String(item.farm) : '',
            village: item.village ?? '',
            purpose: item.purpose ?? '',
            description: item.description ?? '',
            scheduled_date: toDateInputValue(item.scheduled_date),
            slot: item.slot ?? 'morning',
          }
        : EMPTY_FORM,
    )
  }, [open, item])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!item && !String(form.farmer).trim()) client.farmer = 'The farmer’s account id is required.'
    if (!form.purpose.trim()) client.purpose = 'Say what the visit is for.'
    if (!form.scheduled_date) client.scheduled_date = 'Pick the visit date.'
    if (!item && form.scheduled_date && form.scheduled_date < TODAY) {
      client.scheduled_date = 'A new visit cannot be scheduled in the past.'
    }
    if (form.farmer && !/^\d+$/.test(String(form.farmer).trim())) {
      client.farmer = 'Account ids are whole numbers.'
    }
    if (form.farm && !/^\d+$/.test(String(form.farm).trim())) {
      client.farm = 'Farm ids are whole numbers.'
    }
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        village: form.village.trim(),
        purpose: form.purpose.trim(),
        description: form.description,
        scheduled_date: form.scheduled_date,
        slot: form.slot,
      }
      if (!item) {
        payload.farmer = Number(form.farmer)
        if (String(form.farm).trim()) payload.farm = Number(form.farm)
      }
      if (item) await fieldVisits.update(item.id, payload)
      else await fieldVisits.create(payload)
      toast.success(item ? 'Visit rescheduled.' : 'Visit scheduled — the farmer has been notified.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={item ? `Change visit #${item.id}` : 'Schedule a field visit'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        {!item ? (
          <>
            <Field
              label="Farmer account id"
              htmlFor="fv-farmer"
              error={errors.farmer}
              required
              hint="The numeric id of the farmer being visited. AgriSathi exposes no people-search endpoint, so the id comes from the farmer’s profile page or Django admin; the server refuses an id that is not an approved farmer."
            >
              <TextInput id="fv-farmer" inputMode="numeric" value={form.farmer} onChange={update('farmer')} error={errors.farmer} placeholder="e.g. 42" />
            </Field>
            <Field
              label="Farm id (optional)"
              htmlFor="fv-farm"
              error={errors.farm}
              hint="Numeric farm id. It must belong to that farmer — Django rejects another person’s farm, and a farm left blank means the visit is recorded against the farmer only."
            >
              <TextInput id="fv-farm" inputMode="numeric" value={form.farm} onChange={update('farm')} error={errors.farm} placeholder="e.g. 7" />
            </Field>
          </>
        ) : (
          <p className="sm:col-span-2 rounded-lg border border-cream-300 bg-cream-50 px-3 py-2 text-xs text-forest-600">
            The farmer, the farm and the status of a visit cannot be changed once it is booked — only
            the village, date, slot, purpose and description, and only while it is still scheduled.
          </p>
        )}
        <Field label="Village" htmlFor="fv-village" error={errors.village} hint="Optional. Left blank it falls back to the farm location or the farmer’s district.">
          <TextInput id="fv-village" value={form.village} onChange={update('village')} error={errors.village} />
        </Field>
        <Field label="Purpose" htmlFor="fv-purpose" error={errors.purpose} required hint="Short — e.g. “Cotton bollworm check”.">
          <TextInput id="fv-purpose" value={form.purpose} onChange={update('purpose')} error={errors.purpose} />
        </Field>
        <Field label="Date" htmlFor="fv-date" error={errors.scheduled_date} required hint={item ? undefined : 'Today or later.'}>
          <TextInput id="fv-date" type="date" min={item ? undefined : TODAY} value={form.scheduled_date} onChange={update('scheduled_date')} error={errors.scheduled_date} />
        </Field>
        <Field label="Slot" htmlFor="fv-slot" error={errors.slot}>
          <Select id="fv-slot" value={form.slot} onChange={update('slot')} options={VISIT_SLOTS} />
        </Field>
        <Field label="Description (optional)" htmlFor="fv-description" error={errors.description} className="sm:col-span-2" hint="What to look at, who to meet, which field.">
          <TextArea id="fv-description" rows={3} value={form.description} onChange={update('description')} error={errors.description} />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            {item ? 'Save changes' : 'Schedule visit'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function NoteModal({ target, onClose, onDone }) {
  const toast = useToast()
  const [note, setNote] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const isComplete = target?.action === 'complete'

  useEffect(() => {
    setNote('')
    setError(null)
  }, [target?.visit?.id, target?.action])

  if (!target) return null
  const errors = fieldErrors(error)
  const tooShort = note.trim().length < MIN_OUTCOME

  async function submit(event) {
    event.preventDefault()
    if (!note.trim()) {
      setError({ friendly: { errors: { note: [isComplete ? 'Write what you found — the visit cannot be completed with an empty note.' : 'Say why the visit is being called off.'] } } })
      return
    }
    if (isComplete && tooShort) {
      setError({ friendly: { errors: { note: [`The outcome note needs at least ${MIN_OUTCOME} characters.`] } } })
      return
    }
    setBusy(true)
    setError(null)
    try {
      if (isComplete) await fieldVisits.complete(target.visit.id, note.trim())
      else await fieldVisits.cancel(target.visit.id, note.trim())
      toast.success(isComplete ? 'Visit marked completed and the farmer notified.' : 'Visit cancelled — both parties notified.')
      onDone()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="md"
      title={isComplete ? `Complete visit #${target.visit.id}` : `Cancel visit #${target.visit.id}`}
    >
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <p className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
          {target.visit.purpose} · {target.visit.farmer_name}
          {target.visit.farm_name ? ` · ${target.visit.farm_name}` : ''} · {dateOnly(target.visit.scheduled_date)}{' '}
          ({target.visit.slot_display})
        </p>
        <Field
          label={isComplete ? 'Outcome of the visit' : 'Reason for cancelling'}
          htmlFor="fv-note"
          error={errors.note}
          required
          hint={isComplete ? `Saved as the visit outcome and sent to the farmer. Minimum ${MIN_OUTCOME} characters — Django enforces the same limit.` : 'Sent to the other party with the cancellation. Required by the server.'}
        >
          <TextArea id="fv-note" rows={4} value={note} onChange={(e) => setNote(e.target.value)} error={errors.note} autoFocus />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Back
          </Button>
          <Button type="submit" variant={isComplete ? 'primary' : 'danger'} loading={busy} icon={isComplete ? ClipboardCheck : Ban}>
            {isComplete ? 'Complete visit' : 'Cancel visit'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function FieldVisits() {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const isOfficer = hasWorkspace('field_officer')
  const isAdmin = hasWorkspace('admin')
  // Django owns the permission; this only decides whether a booking form is offered.
  const canSchedule = isOfficer || isAdmin

  const [statusFilter, setStatusFilter] = useState('')
  const [mineOnly, setMineOnly] = useState(false)
  const [farmFilter, setFarmFilter] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [modal, setModal] = useState({ open: false, item: null })
  const [noteTarget, setNoteTarget] = useState(null)
  const [busyKey, setBusyKey] = useState(null)
  const [actionError, setActionError] = useState(null)

  const listRes = useApi(
    () =>
      fieldVisits.list({
        page_size: 100,
        status: statusFilter || undefined,
        farm: /^\d+$/.test(farmFilter.trim()) ? farmFilter.trim() : undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        mine: mineOnly ? '1' : undefined,
      }),
    [statusFilter, mineOnly, farmFilter, dateFrom, dateTo],
  )

  const rows = useMemo(() => listRes.data?.results ?? [], [listRes.data])
  const stats = useMemo(
    () => ({
      shown: rows.length,
      scheduled: rows.filter((v) => v.status === 'scheduled').length,
      running: rows.filter((v) => v.status === 'in_progress').length,
      done: rows.filter((v) => v.status === 'completed').length,
    }),
    [rows],
  )

  // Only `start` takes no body; complete and cancel both go through the note modal below.
  async function perform(visit, action) {
    setBusyKey(`${visit.id}:${action}`)
    setActionError(null)
    try {
      await fieldVisits[action](visit.id)
      toast.success('Visit started — it is now in progress.')
      listRes.reload()
    } catch (err) {
      const friendly = err.friendly || { message: errorMessage(err, `Could not ${action} the visit.`) }
      setActionError({ visit, error: friendly })
      toast.error(friendly.message)
    } finally {
      setBusyKey(null)
    }
  }

  if (!canSchedule) {
    return (
      <div>
        <PageHeader
          title="Farm Visits"
          description="The village visit book: what is booked, what is on the ground, and what was completed."
          breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Field', to: '/field' }, { label: 'Visits' }]}
        />
        <Card title="Field work needs an officer grant">
          <EmptyState
            icon={MapPin}
            title="Your account does not hold the Field Officer workspace"
            message="This screen lists the visits an officer is assigned to. The field_officer grant is administrator-issued — it cannot be requested or switched on from here, so there is nothing to create until an administrator grants it. Django answers 403 on these endpoints whatever the menu shows."
            action={
              <Link to="/help" className="link">
                Ask support about your workspace
              </Link>
            }
          />
        </Card>
      </div>
    )
  }

  const filtersActive = Boolean(statusFilter || farmFilter || dateFrom || dateTo || mineOnly)

  return (
    <div>
      <PageHeader
        title="Farm Visits"
        description="Schedule a visit for a farmer, start it on arrival, then record the outcome. Only the assigned officer moves a visit; the farmer can cancel it."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Field', to: '/field' }, { label: 'Visits' }]}
        actions={
          <span className="flex flex-wrap gap-2">
            <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>
              Schedule visit
            </Button>
            <Link to="/field/observations" className="btn-secondary">
              Observations
            </Link>
          </span>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Visits in this list" value={listRes.loading ? '…' : stats.shown} icon={CalendarDays} />
        <StatCard label="Scheduled" value={listRes.loading ? '…' : stats.scheduled} icon={ListChecks} tone="harvest" />
        <StatCard label="On the ground now" value={listRes.loading ? '…' : stats.running} icon={MapPin} />
        <StatCard label="Completed" value={listRes.loading ? '…' : stats.done} icon={ClipboardCheck} tone="earth" />
      </div>

      <Card
        title="Visit book"
        subtitle="Oldest scheduled date first — the visits endpoint fixes the ordering"
        action={
          <Button variant="ghost" onClick={listRes.reload} loading={listRes.loading}>
            Refresh
          </Button>
        }
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Status" htmlFor="fv-f-status">
            <Select id="fv-f-status" value={statusFilter} placeholder="All statuses" options={VISIT_STATUSES} onChange={(e) => setStatusFilter(e.target.value)} />
          </Field>
          <Field label="Farm id" htmlFor="fv-f-farm" hint="Numeric farm id, filtered server-side.">
            <TextInput id="fv-f-farm" inputMode="numeric" value={farmFilter} onChange={(e) => setFarmFilter(e.target.value)} placeholder="e.g. 7" />
          </Field>
          <Field label="From date" htmlFor="fv-f-from">
            <TextInput id="fv-f-from" type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </Field>
          <Field label="To date" htmlFor="fv-f-to">
            <TextInput id="fv-f-to" type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </Field>
          {isOfficer ? (
            <label className="flex items-center gap-2 text-sm text-forest-700 lg:col-span-4">
              <input type="checkbox" className="h-4 w-4 rounded border-forest-300 text-forest-700" checked={mineOnly} onChange={(e) => setMineOnly(e.target.checked)} />
              Only visits I am the officer on
            </label>
          ) : null}
        </div>

        {actionError ? (
          <div className="mb-4">
            <ErrorState compact error={actionError.error} onRetry={() => setActionError(null)} />
            <p className="mt-1 text-xs text-forest-500">
              Visit #{actionError.visit.id}: {actionError.visit.purpose} for {actionError.visit.farmer_name},{' '}
              {dateOnly(actionError.visit.scheduled_date)} — the server still reports it as{' '}
              {actionError.visit.status_display}. The status machine lives in Django, so a move it
              refuses stays refused however the row is displayed here.{' '}
              <button type="button" className="link" onClick={listRes.reload}>
                Reload visits
              </button>
            </p>
          </div>
        ) : null}

        {listRes.loading ? (
          <Loading label="Loading visits…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={CalendarDays}
            title={filtersActive ? 'No visit matches these filters' : 'No visits recorded yet'}
            message={
              filtersActive
                ? 'Clear the status, farm and date filters to see the whole visit book.'
                : 'Schedule a visit with a farmer account id, the farm, a date and a slot. Start it on arrival and write the outcome when you leave — the farmer is notified at both ends.'
            }
            action={
              filtersActive ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setStatusFilter('')
                    setFarmFilter('')
                    setDateFrom('')
                    setDateTo('')
                    setMineOnly(false)
                  }}
                >
                  Clear filters
                </Button>
              ) : (
                <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>
                  Schedule your first visit
                </Button>
              )
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'purpose',
                header: 'Visit',
                render: (v) => (
                  <div className="min-w-0">
                    <p className="font-semibold text-forest-900">{v.purpose}</p>
                    <p className="text-xs text-forest-500">
                      {v.farm_name ? v.farm_name : 'No farm linked'} · {v.village || 'village not set'}
                    </p>
                    {v.description ? <p className="mt-0.5 line-clamp-2 max-w-xs text-xs text-forest-500">{v.description}</p> : null}
                  </div>
                ),
              },
              {
                key: 'farmer_name',
                header: 'Farmer',
                render: (v) => (
                  <div>
                    <p className="text-sm font-medium text-forest-800">{v.farmer_name}</p>
                    <p className="text-xs text-forest-500">Officer: {v.officer_name}</p>
                  </div>
                ),
              },
              {
                key: 'scheduled_date',
                header: 'Scheduled',
                render: (v) => {
                  const when = dayStatus(v.scheduled_date, { status: v.status })
                  return (
                    <div>
                      <p>{dateOnly(v.scheduled_date)}</p>
                      <p className="text-xs text-forest-500">{v.slot_display}</p>
                      {when === 'overdue' && (v.status === 'scheduled' || v.status === 'in_progress') ? (
                        <Badge tone="danger" className="mt-1">
                          date passed
                        </Badge>
                      ) : when === 'today' && v.status === 'scheduled' ? (
                        <Badge tone="info" className="mt-1">
                          today
                        </Badge>
                      ) : null}
                    </div>
                  )
                },
              },
              {
                key: 'status',
                header: 'Status',
                render: (v) => (
                  <div className="space-y-1">
                    <StatusBadge status={v.status} label={v.status_display} />
                    {v.outcome ? <p className="line-clamp-2 max-w-[16rem] text-xs text-forest-500">“{v.outcome}”</p> : null}
                  </div>
                ),
              },
              {
                key: 'observation_count',
                header: 'Observations',
                align: 'right',
                render: (v) => (
                  <Link to={`/field/observations?visit=${v.id}`} className="link whitespace-nowrap">
                    {Number(v.observation_count) > 0 ? `${v.observation_count} recorded` : 'Record one'}
                  </Link>
                ),
              },
            ]}
            rows={rows}
            actions={(v) => {
              const busy = (action) => busyKey === `${v.id}:${action}`
              const waitingForOthers = Boolean(busyKey)
              const controls = []
              if (v.can_manage && v.status === 'scheduled') {
                controls.push(
                  <Button key="start" icon={PlayCircle} loading={busy('start')} disabled={waitingForOthers} onClick={() => perform(v, 'start')}>
                    Start
                  </Button>,
                  <Button key="edit" variant="secondary" icon={Pencil} disabled={waitingForOthers} onClick={() => setModal({ open: true, item: v })}>
                    Reschedule
                  </Button>,
                )
              }
              if (v.can_manage && v.status === 'in_progress') {
                controls.push(
                  <Button key="complete" icon={ClipboardCheck} loading={busy('complete')} disabled={waitingForOthers} onClick={() => perform(v, 'complete')}>
                    Complete
                  </Button>,
                )
              }
              // Both sides may call a visit off, and only while it has not been completed.
              if (v.status === 'scheduled' || v.status === 'in_progress') {
                controls.push(
                  <Button key="cancel" variant="danger" icon={Ban} disabled={waitingForOthers} onClick={() => setNoteTarget({ visit: v, action: 'cancel' })}>
                    Cancel
                  </Button>,
                )
              }
              if (v.status === 'scheduled' || v.status === 'in_progress' || v.status === 'completed') {
                controls.push(
                  <Link key="observe" to={`/field/observations?visit=${v.id}&farm=${v.farm ?? ''}`} className="btn-ghost">
                    <Leaf size={16} aria-hidden="true" />
                    Observe
                  </Link>,
                )
              }
              if (controls.length) return <span className="inline-flex flex-wrap justify-end gap-1.5">{controls}</span>
              return (
                <Badge tone="neutral">
                  {user && v.farmer === user.id ? 'On the farmer’s side' : 'Closed to you'}
                </Badge>
              )
            }}
          />
        )}

        <p className="mt-4 text-xs leading-relaxed text-forest-500">
          The moves above are the only ones Django allows: scheduled → in progress → completed, and
          scheduled or in progress → cancelled. Completing needs an outcome note of at least{' '}
          {MIN_OUTCOME} characters and cancelling needs a reason — both are checked here and again in
          the service, and a completed or cancelled visit is final. A visit is a booking between an
          officer and a farmer: it carries no payment, no attendance device and no GPS, so nothing in
          AgriSathi can prove the officer was standing in the field.
        </p>
      </Card>

      <VisitFormModal
        open={modal.open}
        item={modal.item}
        onClose={() => setModal({ open: false, item: null })}
        onSaved={() => {
          setModal({ open: false, item: null })
          listRes.reload()
        }}
      />
      <NoteModal
        target={noteTarget}
        onClose={() => setNoteTarget(null)}
        onDone={() => {
          setNoteTarget(null)
          listRes.reload()
        }}
      />
    </div>
  )
}
