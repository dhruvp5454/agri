import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { AlertCircle, Leaf, Pencil, Plus, Sprout, Trash2 } from 'lucide-react'
import { fieldVisits, followUps, observations } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  Checkbox,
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
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateOnly, errorMessage, fieldErrors, toDateInputValue } from '../../utils/format'

// Mirrors CropObservation observation_type / severity TextChoices.
const OBSERVATION_TYPES = [
  { value: 'pest', label: 'Pest' },
  { value: 'disease', label: 'Disease' },
  { value: 'nutrient', label: 'Nutrient' },
  { value: 'water', label: 'Water' },
  { value: 'growth', label: 'Growth stage' },
  { value: 'other', label: 'Other' },
]

const SEVERITIES = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
]

const SEVERITY_TONES = { low: 'success', medium: 'warning', high: 'danger' }

const TODAY = new Date().toISOString().slice(0, 10)

const EMPTY_FORM = {
  visit: '',
  farm: '',
  crop: '',
  observation_type: 'pest',
  severity: 'medium',
  notes: '',
  observed_on: TODAY,
  follow_up_required: false,
}

/** Farm ids come from the visits an officer has, because /farms/ is a farmer-only endpoint. */
function useFarmOptions(rows, visits) {
  return useMemo(() => {
    const map = new Map()
    ;(visits ?? []).forEach((v) => {
      if (v.farm && v.farm_name) map.set(String(v.farm), v.farm_name)
    })
    ;(rows ?? []).forEach((o) => {
      if (o.farm && o.farm_name) map.set(String(o.farm), o.farm_name)
    })
    return [...map.entries()].sort((a, b) => a[1].localeCompare(b[1])).map(([value, label]) => ({ value, label }))
  }, [rows, visits])
}

function ObservationFormModal({ open, item, seed, visits, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const farmOptions = useFarmOptions(item ? [item] : [], visits)

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm(
      item
        ? {
            visit: item.visit != null ? String(item.visit) : '',
            farm: item.farm != null ? String(item.farm) : '',
            crop: item.crop ?? '',
            observation_type: item.observation_type ?? 'pest',
            severity: item.severity ?? 'medium',
            notes: item.notes ?? '',
            observed_on: toDateInputValue(item.observed_on) || TODAY,
            follow_up_required: Boolean(item.follow_up_required),
          }
        : {
            ...EMPTY_FORM,
            visit: seed?.visit ? String(seed.visit) : '',
            farm: seed?.farm ? String(seed.farm) : '',
            observed_on: TODAY,
          },
    )
  }, [open, item, seed])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }
  // Picking the visit fills the farm in, because the visit already carries it.
  const pickedVisit = visits.find((v) => String(v.id) === String(form.visit))
  const effectiveFarm = form.farm || (pickedVisit?.farm ? String(pickedVisit.farm) : '')

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!effectiveFarm) client.farm = 'A farm id is required — pick the visit or type the id.'
    if (!form.crop.trim()) client.crop = 'Name the crop you looked at.'
    if (!form.observed_on) client.observed_on = 'Pick the day you observed it.'
    if (form.visit && !/^\d+$/.test(String(form.visit).trim())) client.visit = 'Visit ids are whole numbers.'
    if (effectiveFarm && !/^\d+$/.test(String(effectiveFarm).trim())) client.farm = 'Farm ids are whole numbers.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        farm: Number(effectiveFarm),
        crop: form.crop.trim(),
        observation_type: form.observation_type,
        severity: form.severity,
        notes: form.notes,
        observed_on: form.observed_on,
        follow_up_required: form.follow_up_required,
      }
      if (form.visit) payload.visit = Number(form.visit)
      if (item) await observations.update(item.id, payload)
      else await observations.create(payload)
      toast.success(item ? 'Observation updated.' : `${payload.crop} observation recorded.`)
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={item ? `Edit observation #${item.id}` : 'Record a crop observation'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field
          label="Linked visit (optional)"
          htmlFor="ob-visit"
          error={errors.visit}
          className="sm:col-span-2"
          hint="Choose the visit you made when you saw this; it sets the farm below. Observations can also be recorded without a visit."
        >
          <Select
            id="ob-visit"
            value={form.visit}
            placeholder="No visit — recorded off a visit"
            options={visits.map((v) => ({ value: String(v.id), label: `#${v.id} · ${v.farmer_name} · ${v.purpose} · ${dateOnly(v.scheduled_date)}` }))}
            onChange={update('visit')}
          />
        </Field>
        <Field
          label="Farm id"
          htmlFor="ob-farm"
          error={errors.farm}
          required
          hint="Filled in from the visit above. AgriSathi has no farm-search endpoint for officers, so a farm that appears in none of your visits must be typed by its numeric id."
        >
          <TextInput id="ob-farm" inputMode="numeric" value={effectiveFarm} onChange={update('farm')} error={errors.farm} placeholder="e.g. 7" />
        </Field>
        <Field label="Observed on" htmlFor="ob-date" error={errors.observed_on} required>
          <TextInput id="ob-date" type="date" value={form.observed_on} onChange={update('observed_on')} error={errors.observed_on} />
        </Field>
        {farmOptions.length > 1 ? (
          <Field label="Known farms" htmlFor="ob-farm-pick" className="sm:col-span-2" hint="Farms taken from your own visits and recorded observations.">
            <Select id="ob-farm-pick" value={form.farm} placeholder="Type the id instead…" options={farmOptions} onChange={update('farm')} />
          </Field>
        ) : null}
        <Field label="Crop" htmlFor="ob-crop" error={errors.crop} required hint="Free text — e.g. cotton, wheat.">
          <TextInput id="ob-crop" value={form.crop} onChange={update('crop')} error={errors.crop} />
        </Field>
        <Field label="Type" htmlFor="ob-type" error={errors.observation_type} required>
          <Select id="ob-type" value={form.observation_type} onChange={update('observation_type')} options={OBSERVATION_TYPES} error={errors.observation_type} />
        </Field>
        <Field label="Severity" htmlFor="ob-severity" error={errors.severity} required hint="High severity is what the dashboard counts as urgent.">
          <Select id="ob-severity" value={form.severity} onChange={update('severity')} options={SEVERITIES} error={errors.severity} />
        </Field>
        <Field label="Notes" htmlFor="ob-notes" error={errors.notes} className="sm:col-span-2" hint="What you saw, how much of the crop, and what you advised on the spot.">
          <TextArea id="ob-notes" rows={4} value={form.notes} onChange={update('notes')} error={errors.notes} />
        </Field>
        <Checkbox
          id="ob-followup"
          className="sm:col-span-2"
          checked={form.follow_up_required}
          onChange={(e) => setForm((f) => ({ ...f, follow_up_required: e.target.checked }))}
          label="This needs a follow-up visit or action"
        />
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy} icon={Leaf}>
            {item ? 'Save changes' : 'Record observation'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function FollowUpModal({ observation, visits, onClose, onCreated }) {
  const toast = useToast()
  const [form, setForm] = useState({ title: '', description: '', farmer: '', farm: '', due_date: '', assigned_to: '' })
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  // The observation itself carries no farmer, so it is taken from the visit it came from.
  const linkedVisit = visits.find((v) => String(v.id) === String(observation?.visit))
  const farmerKnown = Boolean(linkedVisit?.farmer)

  useEffect(() => {
    if (!observation) return
    setError(null)
    setClientErrors({})
    setForm({
      title: `${observation.severity_display} ${observation.observation_type_display} in ${observation.crop}`,
      description: observation.notes ? `From observation #${observation.id}: ${observation.notes}` : `From observation #${observation.id}.`,
      farmer: linkedVisit ? String(linkedVisit.farmer) : '',
      farm: observation.farm != null ? String(observation.farm) : '',
      due_date: '',
      assigned_to: '',
    })
  }, [observation?.id])

  if (!observation) return null
  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.title.trim()) client.title = 'Give the task a title.'
    if (!form.farmer.trim()) client.farmer = 'A farmer account id is required.'
    if (!/^\d+$/.test(form.farmer.trim())) client.farmer = 'Account ids are whole numbers.'
    if (!form.due_date) client.due_date = 'Pick the date it is due by.'
    if (form.assigned_to && !/^\d+$/.test(form.assigned_to.trim())) client.assigned_to = 'Account ids are whole numbers.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        title: form.title.trim(),
        description: form.description,
        farmer: Number(form.farmer),
        observation: observation.id,
        due_date: form.due_date,
      }
      if (form.farm.trim()) payload.farm = Number(form.farm)
      if (form.assigned_to.trim()) payload.assigned_to = Number(form.assigned_to)
      const created = await followUps.create(payload)
      toast.success(
        created?.title
          ? `Follow-up “${created.title}” raised and linked to observation #${observation.id}.`
          : `Follow-up raised and linked to observation #${observation.id}.`,
      )
      onCreated()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open onClose={onClose} title={`Raise a follow-up for observation #${observation.id}`} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <div className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
          {observation.crop} · {observation.observation_type_display} ·{' '}
          <Badge tone={SEVERITY_TONES[observation.severity]}>{observation.severity_display}</Badge> ·{' '}
          {observation.farm_name} · observed {dateOnly(observation.observed_on)}
        </div>
        <Field label="Task title" htmlFor="fu-title" error={errors.title} required>
          <TextInput id="fu-title" value={form.title} onChange={update('title')} error={errors.title} />
        </Field>
        <Field label="What has to happen" htmlFor="fu-desc" error={errors.description}>
          <TextArea id="fu-desc" rows={3} value={form.description} onChange={update('description')} error={errors.description} />
        </Field>
        <Field
          label="Farmer account id"
          htmlFor="fu-farmer"
          error={errors.farmer}
          required
          hint={
            farmerKnown
              ? `Taken from visit #${linkedVisit.id} (${linkedVisit.farmer_name}). Change it only if this task belongs to somebody else.`
              : 'This observation is not linked to a visit, so AgriSathi cannot tell who the farmer is — type their account id. There is no people-search endpoint.'
          }
        >
          <TextInput id="fu-farmer" inputMode="numeric" value={form.farmer} onChange={update('farmer')} error={errors.farmer} />
        </Field>
        <Field label="Due date" htmlFor="fu-due" error={errors.due_date} required>
          <TextInput id="fu-due" type="date" min={TODAY} value={form.due_date} onChange={update('due_date')} error={errors.due_date} />
        </Field>
        <Field label="Farm id (optional)" htmlFor="fu-farm" error={errors.farm} hint="Pre-filled from the observation.">
          <TextInput id="fu-farm" inputMode="numeric" value={form.farm} onChange={update('farm')} error={errors.farm} />
        </Field>
        <Field
          label="Assign to account id (optional)"
          htmlFor="fu-assignee"
          error={errors.assigned_to}
          hint="Leave blank and Django assigns the task to you, the officer who raised it."
        >
          <TextInput id="fu-assignee" inputMode="numeric" value={form.assigned_to} onChange={update('assigned_to')} error={errors.assigned_to} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy} icon={Plus}>
            Raise follow-up
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function FieldObservations() {
  const toast = useToast()
  const { hasWorkspace } = useAuth()
  const [params, setParams] = useSearchParams()

  const isOfficer = hasWorkspace('field_officer')
  const isAdmin = hasWorkspace('admin')
  const canWrite = isOfficer || isAdmin

  const [severity, setSeverity] = useState('')
  const [type, setType] = useState('')
  const [crop, setCrop] = useState('')
  const [farmFilter, setFarmFilter] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [modal, setModal] = useState({ open: false, item: null, seed: null })
  const [followUpTarget, setFollowUpTarget] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const visitRes = useApi(() => fieldVisits.list({ page_size: 100 }), [], { skip: !canWrite })
  const visits = useMemo(() => visitRes.data?.results ?? [], [visitRes.data])

  const listRes = useApi(
    () =>
      observations.list({
        page_size: 100,
        visit: params.get('visit') || undefined,
        severity: severity || undefined,
        // Section 2 does not list a type filter; it is sent anyway so the filter works the
        // moment the backend reads it, and DRF ignores an unknown query parameter today.
        observation_type: type || undefined,
        crop: crop || undefined,
        farm: /^\d+$/.test(farmFilter.trim()) ? farmFilter.trim() : undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      }),
    [severity, type, crop, farmFilter, dateFrom, dateTo, params],
  )

  const rows = useMemo(() => listRes.data?.results ?? [], [listRes.data])
  const stats = useMemo(
    () => ({
      shown: rows.length,
      high: rows.filter((o) => o.severity === 'high').length,
      pending: rows.filter((o) => o.follow_up_required).length,
    }),
    [rows],
  )
  const filteredByVisit = params.get('visit')

  // A visit page arrives with ?visit=&farm=, so the record form opens ready to go.
  useEffect(() => {
    if (!canWrite) return
    if (filteredByVisit && !modal.open) {
      setModal({ open: true, item: null, seed: { visit: filteredByVisit, farm: params.get('farm') || '' } })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canWrite, filteredByVisit])

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await observations.remove(deleting.id)
      toast.success('Observation deleted.')
      setDeleting(null)
      listRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  if (!canWrite) {
    return (
      <div>
        <PageHeader
          title="Crop Observations"
          description="What officers actually saw in the field: pests, disease, nutrient and water problems, crop stage."
          breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Field', to: '/field' }, { label: 'Observations' }]}
        />
        <Card title="Recording observations is officer work">
          <EmptyState
            icon={Leaf}
            title="Your account does not hold the Field Officer workspace"
            message="Only an officer (or an administrator) can record an observation. The field_officer grant is issued by an administrator and cannot be requested from this screen."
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

  const filtersActive = Boolean(severity || type || crop || farmFilter || dateFrom || dateTo || filteredByVisit)

  return (
    <div>
      <PageHeader
        title="Crop Observations"
        description="Field findings against a farm, graded by severity. Anything marked as needing action can be turned into a follow-up task in one step."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Field', to: '/field' }, { label: 'Observations' }]}
        actions={
          <span className="flex flex-wrap gap-2">
            <Button icon={Plus} onClick={() => setModal({ open: true, item: null, seed: null })}>
              Record observation
            </Button>
            <Link to="/field/visits" className="btn-secondary">
              Visits
            </Link>
          </span>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Observations in this list" value={listRes.loading ? '…' : stats.shown} icon={Leaf} />
        <StatCard label="High severity" value={listRes.loading ? '…' : stats.high} icon={AlertCircle} tone="danger" />
        <StatCard label="Flagged for action" value={listRes.loading ? '…' : stats.pending} icon={Plus} tone="harvest" />
        <StatCard
          label="Recorded by you"
          value={listRes.loading ? '…' : rows.filter((o) => o.can_manage).length}
          icon={Sprout}
          tone="earth"
          hint="Rows you may edit or delete — the server checks the recorder."
        />
      </div>

      <Card
        title="Observation log"
        subtitle={filteredByVisit ? `Showing observations of visit #${filteredByVisit}` : 'Newest observed date first'}
        action={
          <Button variant="ghost" onClick={listRes.reload} loading={listRes.loading}>
            Refresh
          </Button>
        }
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Severity" htmlFor="ob-f-severity">
            <Select id="ob-f-severity" value={severity} placeholder="Any severity" options={SEVERITIES} onChange={(e) => setSeverity(e.target.value)} />
          </Field>
          <Field label="Type" htmlFor="ob-f-type" hint="Sent as observation_type.">
            <Select id="ob-f-type" value={type} placeholder="Any type" options={OBSERVATION_TYPES} onChange={(e) => setType(e.target.value)} />
          </Field>
          <Field label="Crop (exact)" htmlFor="ob-f-crop">
            <TextInput id="ob-f-crop" value={crop} onChange={(e) => setCrop(e.target.value)} placeholder="e.g. cotton" />
          </Field>
          <Field label="Farm id" htmlFor="ob-f-farm">
            <TextInput id="ob-f-farm" inputMode="numeric" value={farmFilter} onChange={(e) => setFarmFilter(e.target.value)} placeholder="e.g. 7" />
          </Field>
          <Field label="Observed from" htmlFor="ob-f-from">
            <TextInput id="ob-f-from" type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </Field>
          <Field label="Observed to" htmlFor="ob-f-to">
            <TextInput id="ob-f-to" type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </Field>
          {filteredByVisit ? (
            <div className="flex items-end sm:col-span-2">
              <Button variant="secondary" onClick={() => setParams({})}>
                Clear the visit filter
              </Button>
            </div>
          ) : null}
        </div>

        {listRes.loading ? (
          <Loading label="Loading observations…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Leaf}
            title={filtersActive ? 'No observation matches these filters' : 'No observations recorded yet'}
            message={
              filtersActive
                ? 'Loosen the severity, type, crop, farm or date filters to see the rest of the log.'
                : 'Record what you find on a visit — crop, type of problem, severity and what you advised. Anything you tick as needing action can become a follow-up task straight from its row.'
            }
            action={
              filtersActive ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setSeverity('')
                    setType('')
                    setCrop('')
                    setFarmFilter('')
                    setDateFrom('')
                    setDateTo('')
                    setParams({})
                  }}
                >
                  Clear filters
                </Button>
              ) : (
                <Button icon={Plus} onClick={() => setModal({ open: true, item: null, seed: null })}>
                  Record the first observation
                </Button>
              )
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'crop',
                header: 'Crop / finding',
                render: (o) => (
                  <div className="min-w-0">
                    <p className="font-semibold text-forest-900">
                      {o.crop} · {o.observation_type_display}
                    </p>
                    <p className="text-xs text-forest-500">{o.farm_name}</p>
                    {o.notes ? <p className="mt-0.5 line-clamp-2 max-w-xs text-xs text-forest-500">{o.notes}</p> : null}
                  </div>
                ),
              },
              {
                key: 'severity',
                header: 'Severity',
                render: (o) => <Badge tone={SEVERITY_TONES[o.severity] || 'neutral'}>{o.severity_display}</Badge>,
              },
              {
                key: 'observed_on',
                header: 'Observed',
                render: (o) => dateOnly(o.observed_on),
              },
              {
                key: 'visit_label',
                header: 'Visit',
                render: (o) =>
                  o.visit ? (
                    <Link to={`/field/visits?status=`} className="link">
                      {o.visit_label || `Visit #${o.visit}`}
                    </Link>
                  ) : (
                    <span className="text-forest-400">No visit</span>
                  ),
              },
              {
                key: 'recorded_by_name',
                header: 'Recorded by',
                render: (o) => (
                  <div>
                    <p className="text-sm">{o.recorded_by_name}</p>
                    <p className="text-xs text-forest-500">{dateOnly(o.created_at)}</p>
                  </div>
                ),
              },
              {
                key: 'follow_up_required',
                header: 'Action',
                render: (o) =>
                  o.follow_up_required ? (
                    <Badge tone="warning">
                      <Plus size={12} aria-hidden="true" />
                      follow-up wanted
                    </Badge>
                  ) : (
                    <StatusBadge status="completed" label="noted only" />
                  ),
              },
            ]}
            rows={rows}
            actions={(o) => (
              <span className="inline-flex flex-wrap justify-end gap-1.5">
                {o.follow_up_required ? (
                  <Button variant="secondary" icon={Plus} onClick={() => setFollowUpTarget(o)}>
                    Raise follow-up
                  </Button>
                ) : (
                  <Button variant="ghost" icon={Plus} onClick={() => setFollowUpTarget(o)}>
                    Follow-up anyway
                  </Button>
                )}
                {o.can_manage ? (
                  <>
                    <Button variant="ghost" icon={Pencil} onClick={() => setModal({ open: true, item: o, seed: null })}>
                      Edit
                    </Button>
                    <Button variant="ghost" icon={Trash2} className="text-red-600 hover:bg-red-50" onClick={() => setDeleting(o)}>
                      Delete
                    </Button>
                  </>
                ) : null}
              </span>
            )}
          />
        )}

        <p className="mt-4 text-xs leading-relaxed text-forest-500">
          Only the officer who recorded an observation (or an administrator) may change or delete it —
          the row shows those two buttons exactly when the API says so. “Raise follow-up” creates a
          real FollowUpTask row pointing back at this observation, so the two stay linked; the task’s
          own status, not a flag here, is what says whether the work was done. Severity is the
          officer’s judgement recorded as text — AgriSathi holds no pest database, no image
          identification and no threshold model, so nothing here decides whether a treatment is
          correct.
        </p>
      </Card>

      <ObservationFormModal
        open={modal.open}
        item={modal.item}
        seed={modal.seed}
        visits={visits}
        onClose={() => setModal({ open: false, item: null, seed: null })}
        onSaved={() => {
          setModal({ open: false, item: null, seed: null })
          listRes.reload()
        }}
      />
      <FollowUpModal
        observation={followUpTarget}
        visits={visits}
        onClose={() => setFollowUpTarget(null)}
        onCreated={() => {
          setFollowUpTarget(null)
          listRes.reload()
        }}
      />
      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete the ${deleting?.observation_type_display || ''} observation for ${deleting?.crop || ''}?`}
        message="The finding is removed from the log. Any follow-up task raised from it stays, but its link back to this observation is cleared. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
