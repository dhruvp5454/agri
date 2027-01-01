import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Calculator,
  ClipboardList,
  ListChecks,
  Pencil,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sprout,
  Trash2,
} from 'lucide-react'
import { farms } from '../../services'
import {
  planning,
  planningHarvestEntries,
  planningPlans,
  planningRiskFlags,
} from '../../services/planning'
import { useApi } from '../../hooks/useApi'
import { useToast } from '../../context/ToastContext'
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
  Table,
  Tabs,
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateOnly, dateTime, errorMessage, fieldErrors, money, num, toDateInputValue } from '../../utils/format'

/*
 * Honest copy rules for this page: every projection is an estimate from the farmer's own
 * inputs and, where it exists, the farmer's own harvest history. A band labelled
 * "assumed-inputs" is a fixed +/-20% placeholder, not a model. Risk flags only appear
 * while real evidence rows exist. Nothing here says guaranteed / approved / accurate.
 */

const SEASON_OPTIONS = [
  { value: 'kharif', label: 'Kharif' },
  { value: 'rabi', label: 'Rabi' },
  { value: 'zayed', label: 'Zayed (Summer)' },
  { value: 'perennial', label: 'Perennial' },
  { value: 'other', label: 'Other' },
]

// Tones for statuses this app introduces (not all are in the shared StatusBadge map).
const PLAN_TONES = { draft: 'info', active: 'success', closed: 'neutral' }
const FLAG_TONES = { open: 'warning', acknowledged: 'info', resolved: 'success' }
const SEVERITY_TONES = { info: 'info', watch: 'warning', high: 'danger' }
const CONFIDENCE_TONES = { low: 'warning', medium: 'info', high: 'success' }

function fmtQ(value) {
  return value === null || value === undefined ? '—' : `${num(value, 3)} q`
}

/* ------------------------------------------------------------------ plan form */

const EMPTY_FORM = {
  farm: '',
  crop_name: '',
  variety: '',
  season: 'kharif',
  area_hectares: '',
  sown_date: '',
  expected_harvest_date: '',
  assumed_yield_q_per_ha: '',
  budget_cost: '',
  expected_price_per_quintal: '',
  notes: '',
}

function PlanFormModal({ open, plan, farmOptions, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm(
      plan
        ? {
            farm: plan.farm != null ? String(plan.farm) : '',
            crop_name: plan.crop_name ?? '',
            variety: plan.variety ?? '',
            season: plan.season ?? 'kharif',
            area_hectares: plan.area_hectares != null ? String(plan.area_hectares) : '',
            sown_date: toDateInputValue(plan.sown_date),
            expected_harvest_date: toDateInputValue(plan.expected_harvest_date),
            assumed_yield_q_per_ha:
              plan.assumed_yield_q_per_ha != null ? String(plan.assumed_yield_q_per_ha) : '',
            budget_cost: plan.budget_cost != null ? String(plan.budget_cost) : '',
            expected_price_per_quintal:
              plan.expected_price_per_quintal != null ? String(plan.expected_price_per_quintal) : '',
            notes: plan.notes ?? '',
          }
        : EMPTY_FORM,
    )
  }, [open, plan])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    const payload = {
      crop_name: form.crop_name,
      variety: form.variety,
      season: form.season,
      area_hectares: form.area_hectares,
      assumed_yield_q_per_ha: form.assumed_yield_q_per_ha,
      notes: form.notes,
    }
    if (form.farm) payload.farm = Number(form.farm)
    if (form.sown_date) payload.sown_date = form.sown_date
    if (form.expected_harvest_date) payload.expected_harvest_date = form.expected_harvest_date
    if (form.budget_cost) payload.budget_cost = form.budget_cost
    if (form.expected_price_per_quintal)
      payload.expected_price_per_quintal = form.expected_price_per_quintal
    try {
      if (plan) await planningPlans.update(plan.id, payload)
      else await planningPlans.create(payload)
      toast.success(plan ? 'Season plan updated.' : 'Season plan created. Use “Recompute” to build the projection.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  return (
    <Modal open={open} onClose={onClose} title={plan ? 'Edit season plan' : 'New season plan'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Farm" htmlFor="farm" error={errors.farm} required>
          <Select
            id="farm"
            value={form.farm}
            onChange={update('farm')}
            error={errors.farm}
            placeholder="Select farm"
            options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
            required
          />
        </Field>
        <Field label="Crop name" htmlFor="crop_name" error={errors.crop_name} required>
          <TextInput id="crop_name" value={form.crop_name} onChange={update('crop_name')} error={errors.crop_name} required />
        </Field>
        <Field label="Variety" htmlFor="variety" error={errors.variety}>
          <TextInput id="variety" value={form.variety} onChange={update('variety')} />
        </Field>
        <Field label="Season" htmlFor="season" error={errors.season}>
          <Select id="season" value={form.season} onChange={update('season')} options={SEASON_OPTIONS} />
        </Field>
        <Field label="Area (hectares)" htmlFor="area_hectares" error={errors.area_hectares} required>
          <TextInput id="area_hectares" type="number" min="0.001" step="0.001" inputMode="decimal" value={form.area_hectares} onChange={update('area_hectares')} error={errors.area_hectares} required />
        </Field>
        <Field
          label="Your assumed yield (q/ha)"
          htmlFor="assumed_yield_q_per_ha"
          error={errors.assumed_yield_q_per_ha}
          required
          hint="This is YOUR assumption. AgriSathi never fills in a yield for you."
        >
          <TextInput
            id="assumed_yield_q_per_ha"
            type="number"
            min="0.001"
            step="0.001"
            inputMode="decimal"
            value={form.assumed_yield_q_per_ha}
            onChange={update('assumed_yield_q_per_ha')}
            error={errors.assumed_yield_q_per_ha}
            required
          />
        </Field>
        <Field label="Sown date" htmlFor="sown_date" error={errors.sown_date}>
          <TextInput id="sown_date" type="date" value={form.sown_date} onChange={update('sown_date')} />
        </Field>
        <Field label="Expected harvest date" htmlFor="expected_harvest_date" error={errors.expected_harvest_date}>
          <TextInput id="expected_harvest_date" type="date" value={form.expected_harvest_date} onChange={update('expected_harvest_date')} />
        </Field>
        <Field label="Budget cost (optional)" htmlFor="budget_cost" error={errors.budget_cost}>
          <TextInput id="budget_cost" type="number" min="0" step="0.01" inputMode="decimal" value={form.budget_cost} onChange={update('budget_cost')} />
        </Field>
        <Field label="Expected price per quintal (optional)" htmlFor="expected_price_per_quintal" error={errors.expected_price_per_quintal}>
          <TextInput id="expected_price_per_quintal" type="number" min="0" step="0.01" inputMode="decimal" value={form.expected_price_per_quintal} onChange={update('expected_price_per_quintal')} />
        </Field>
        <Field label="Notes" htmlFor="notes" error={errors.notes} className="sm:col-span-2">
          <TextArea id="notes" rows={3} value={form.notes} onChange={update('notes')} />
        </Field>
        <p className="sm:col-span-2 text-xs text-forest-500">
          Projections from these inputs are planning estimates with stated assumptions — not a guarantee of
          what the season will bring.
        </p>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy}>{plan ? 'Save changes' : 'Create plan'}</Button>
        </div>
      </form>
    </Modal>
  )
}

/* -------------------------------------------------------------- projection info */

function ProjectionInfoModal({ open, plan, onClose }) {
  const p = plan?.projection
  return (
    <Modal open={open} onClose={onClose} title={plan ? `How “${plan.crop_name}” was projected` : ''} size="md">
      {!p ? (
        <p className="text-sm text-forest-600">No projection has been computed for this plan yet.</p>
      ) : (
        <div className="space-y-3 text-sm text-forest-700">
          <p>
            <Badge tone={CONFIDENCE_TONES[p.confidence] || 'neutral'}>{p.confidence_display || p.confidence} confidence</Badge>{' '}
            <Badge tone="neutral">basis: {p.basis}</Badge>
          </p>
          <p className="tabular-nums">
            Expected {fmtQ(p.expected_total_q)} · band {fmtQ(p.low_q)} – {fmtQ(p.high_q)} · cost{' '}
            {p.cost === null ? '—' : money(p.cost)} · revenue {p.revenue_expected === null ? '—' : money(p.revenue_expected)} ·
            margin {p.margin_expected === null ? '—' : money(p.margin_expected)}
          </p>
          {p.reason && (
            <p className="rounded-lg border border-cream-300 bg-cream-50 px-3 py-2 text-xs">
              <strong>Why this band is assumed:</strong> {p.reason}
            </p>
          )}
          {p.cost_reason && <p className="text-xs text-forest-500">Cost: {p.cost_reason}</p>}
          {p.revenue_reason && <p className="text-xs text-forest-500">Revenue: {p.revenue_reason}</p>}
          <div>
            <p className="font-semibold">Stated assumptions</p>
            <ul className="mt-1 list-disc space-y-1 pl-5">
              {(p.assumptions || []).map((a, i) => (
                <li key={i}>{a}</li>
              ))}
            </ul>
          </div>
          <p className="text-xs text-forest-400">Computed at {dateTime(p.computed_at)}. Costs are the same ledger figures the Finance workspace reports.</p>
        </div>
      )}
    </Modal>
  )
}

/* --------------------------------------------------------------- harvest modal */

function HarvestModal({ open, plan, onClose, onChanged }) {
  const toast = useToast()
  const [entries, setEntries] = useState(null)
  const [compare, setCompare] = useState(null)
  const [loadError, setLoadError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [form, setForm] = useState({ recorded_on: '', quantity_quintal: '', moisture_percent: '', sold_price_per_quintal: '', buyer_name: '', note: '' })

  const reload = async () => {
    if (!plan) return
    try {
      const [list, cmp] = await Promise.all([
        planningHarvestEntries.list({ plan: plan.id }),
        planning.compare(plan.id),
      ])
      setEntries(list.results)
      setCompare(cmp)
      setLoadError(null)
    } catch (err) {
      setLoadError(err.friendly || err)
    }
  }

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm((f) => ({ ...f, recorded_on: toDateInputValue(new Date()) }))
    reload()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, plan])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function addEntry(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    const payload = { plan: plan.id, recorded_on: form.recorded_on, quantity_quintal: form.quantity_quintal }
    if (form.moisture_percent) payload.moisture_percent = form.moisture_percent
    if (form.sold_price_per_quintal) payload.sold_price_per_quintal = form.sold_price_per_quintal
    if (form.buyer_name) payload.buyer_name = form.buyer_name
    if (form.note) payload.note = form.note
    try {
      await planningHarvestEntries.create(payload)
      toast.success('Harvest entry recorded.')
      await reload()
      onChanged()
      setForm({ recorded_on: toDateInputValue(new Date()), quantity_quintal: '', moisture_percent: '', sold_price_per_quintal: '', buyer_name: '', note: '' })
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function removeEntry(entry) {
    try {
      await planningHarvestEntries.remove(entry.id)
      toast.success('Harvest entry removed.')
      await reload()
      onChanged()
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  const errors = fieldErrors(error)

  return (
    <Modal open={open} onClose={onClose} title={plan ? `Harvest entries — ${plan.crop_name}` : ''} size="lg">
      {loadError ? (
        <ErrorState error={loadError} onRetry={reload} />
      ) : !entries ? (
        <Loading label="Loading harvest records…" />
      ) : (
        <div className="space-y-4">
          <div className="rounded-lg border border-cream-300 bg-cream-50 px-3 py-2 text-sm text-forest-700">
            Expected {fmtQ(compare?.expected_total_q)} · Recorded {fmtQ(compare?.actual_total_q)} · Variance{' '}
            {compare?.variance_q === null || compare?.variance_q === undefined
              ? '— (null until a harvest entry exists)'
              : `${fmtQ(compare.variance_q)} (${num(compare.variance_percent, 1)}%)`}
            {compare?.reason && <p className="mt-1 text-xs text-forest-500">{compare.reason}</p>}
            {compare?.revenue_recorded != null && (
              <p className="mt-1 text-xs">Recorded sale revenue: {money(compare.revenue_recorded)}</p>
            )}
            {compare?.revenue_note && <p className="text-xs text-forest-500">{compare.revenue_note}</p>}
            {compare?.revenue_reason && <p className="text-xs text-forest-500">{compare.revenue_reason}</p>}
          </div>
          {entries.length === 0 ? (
            <EmptyState icon={ClipboardList} title="No harvest entries yet" message="Variance stays null until you record what was actually gathered." />
          ) : (
            <Table
              columns={[
                { key: 'recorded_on', header: 'Date', render: (e) => dateOnly(e.recorded_on) },
                { key: 'quantity_quintal', header: 'Quantity (q)', align: 'right', render: (e) => num(e.quantity_quintal, 3) },
                { key: 'moisture_percent', header: 'Moisture', align: 'right', render: (e) => (e.moisture_percent == null ? '—' : `${e.moisture_percent}%`) },
                { key: 'sold_price_per_quintal', header: 'Sold ₹/q', align: 'right', render: (e) => (e.sold_price_per_quintal == null ? '—' : money(e.sold_price_per_quintal)) },
                { key: 'buyer_name', header: 'Buyer', render: (e) => e.buyer_name || '—' },
              ]}
              rows={entries}
              actions={(e) => (
                <button type="button" onClick={() => removeEntry(e)} aria-label="Delete harvest entry" className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={16} />
                </button>
              )}
            />
          )}
          <form className="grid gap-3 sm:grid-cols-2" onSubmit={addEntry} noValidate>
            <FormErrors errors={errors} />
            <Field label="Recorded on" htmlFor="recorded_on" error={errors.recorded_on} required>
              <TextInput id="recorded_on" type="date" value={form.recorded_on} onChange={update('recorded_on')} error={errors.recorded_on} required />
            </Field>
            <Field label="Quantity (quintals)" htmlFor="quantity_quintal" error={errors.quantity_quintal} required>
              <TextInput id="quantity_quintal" type="number" min="0.001" step="0.001" inputMode="decimal" value={form.quantity_quintal} onChange={update('quantity_quintal')} error={errors.quantity_quintal} required />
            </Field>
            <Field label="Moisture % (optional)" htmlFor="moisture_percent" error={errors.moisture_percent}>
              <TextInput id="moisture_percent" type="number" min="0" max="100" step="0.01" value={form.moisture_percent} onChange={update('moisture_percent')} />
            </Field>
            <Field label="Sold price ₹/q (optional)" htmlFor="sold_price" error={errors.sold_price_per_quintal}>
              <TextInput id="sold_price" type="number" min="0" step="0.01" value={form.sold_price_per_quintal} onChange={update('sold_price_per_quintal')} />
            </Field>
            <Field label="Buyer (optional)" htmlFor="buyer_name" error={errors.buyer_name} className="sm:col-span-2">
              <TextInput id="buyer_name" value={form.buyer_name} onChange={update('buyer_name')} />
            </Field>
            <div className="sm:col-span-2 flex justify-end gap-2">
              <Button type="submit" loading={busy}>Record harvest entry</Button>
            </div>
          </form>
        </div>
      )}
    </Modal>
  )
}

/* ------------------------------------------------------------------ risk board */

function RiskBoard() {
  const toast = useToast()
  const [statusFilter, setStatusFilter] = useState('open')
  const [resolving, setResolving] = useState(null)
  const [note, setNote] = useState('')
  const [busyId, setBusyId] = useState(null)

  const params = useMemo(() => ({ status: statusFilter || undefined, page_size: 100 }), [statusFilter])
  const flagsRes = useApi(() => planningRiskFlags.list(params), [params])
  const rows = flagsRes.data?.results ?? []

  async function acknowledge(flag) {
    setBusyId(flag.id)
    try {
      const updated = await planning.acknowledgeFlag(flag.id)
      toast.success(`Risk “${updated.title}” acknowledged.`)
      flagsRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function resolve(flag) {
    setBusyId(flag.id)
    try {
      const updated = await planning.resolveFlag(flag.id, note)
      toast.success(`Risk “${updated.title}” resolved.`)
      setResolving(null)
      setNote('')
      flagsRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <Card
      title="Risk board"
      subtitle="Flags are derived only from real evidence rows — weather alerts, overdue tasks, irrigation gaps, high-severity field observations and unrecorded harvests. No evidence, no flag."
      action={
        <div className="flex items-center gap-2">
          <Select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            placeholder="All statuses"
            options={[
              { value: 'open', label: 'Open' },
              { value: 'acknowledged', label: 'Acknowledged' },
              { value: 'resolved', label: 'Resolved' },
            ]}
          />
          <Button variant="secondary" icon={RefreshCw} onClick={flagsRes.reload}>Reload</Button>
        </div>
      }
    >
      {flagsRes.loading ? (
        <Loading label="Loading risk flags…" />
      ) : flagsRes.error ? (
        <ErrorState error={flagsRes.error} onRetry={flagsRes.reload} />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={ShieldAlert}
          title="No risk flags here"
          message="Nothing to show for this filter — the planner raises a flag only while a real evidence row exists. Use “Refresh risks” on a plan to re-check."
        />
      ) : (
        <ul className="divide-y divide-forest-50">
          {rows.map((flag) => (
            <li key={flag.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2 font-medium text-forest-800">
                  <Badge tone={SEVERITY_TONES[flag.severity] || 'neutral'}>{flag.severity_display}</Badge>
                  <Badge tone="neutral">{flag.category_display}</Badge>
                  {flag.title}
                </p>
                <p className="mt-1 text-sm text-forest-500">{flag.detail}</p>
                <p className="mt-1 text-xs text-forest-400">
                  source: {flag.source} · detected {dateOnly(flag.detected_on)}
                  {flag.plan_label ? ` · plan: ${flag.plan_label}` : flag.farm_name ? ` · farm: ${flag.farm_name}` : ''}
                  {flag.resolved_note ? ` · note: ${flag.resolved_note}` : ''}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={FLAG_TONES[flag.status] || 'neutral'}>{flag.status_display}</Badge>
                {flag.can_manage && flag.status === 'open' && (
                  <Button variant="secondary" loading={busyId === flag.id} onClick={() => acknowledge(flag)}>
                    Acknowledge
                  </Button>
                )}
                {flag.can_manage && flag.status !== 'resolved' && (
                  <Button variant="primary" onClick={() => setResolving(flag)}>Resolve</Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <Modal
        open={Boolean(resolving)}
        onClose={() => setResolving(null)}
        title={resolving ? `Resolve “${resolving.title}”?` : ''}
        size="sm"
        footer={
          <>
            <Button variant="secondary" onClick={() => setResolving(null)}>Cancel</Button>
            <Button onClick={() => resolve(resolving)} loading={busyId === resolving?.id}>Mark resolved</Button>
          </>
        }
      >
        <Field label="What was done (optional note)" htmlFor="resolve-note">
          <TextArea id="resolve-note" rows={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Irrigated on 12 Oct, task completed." />
        </Field>
        <p className="mt-2 text-xs text-forest-500">
          Resolving records your action; the flag stays resolved even if the evidence row still exists until you re-check it.
        </p>
      </Modal>
    </Card>
  )
}

/* ---------------------------------------------------------------------- page */

export default function Plans() {
  const toast = useToast()
  const [tab, setTab] = useState('plans')
  const [statusFilter, setStatusFilter] = useState('')
  const [modal, setModal] = useState({ open: false, plan: null })
  const [harvest, setHarvest] = useState(null)
  const [info, setInfo] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [busyId, setBusyId] = useState(null)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmOptions = farmsRes.data?.results ?? []

  const params = useMemo(() => ({ status: statusFilter || undefined, page_size: 100 }), [statusFilter])
  const listRes = useApi(() => planningPlans.list(params), [params])
  const overviewRes = useApi(() => planning.overview(), [])

  const rows = listRes.data?.results ?? []
  const overview = overviewRes.data

  const reloadAll = () => {
    listRes.reload()
    overviewRes.reload()
  }

  async function recompute(plan) {
    setBusyId(plan.id)
    try {
      const res = await planning.compute(plan.id)
      const p = res.projection
      toast.success(
        `Projection recomputed: ${num(p.expected_total_q, 1)} q expected (${num(p.low_q, 1)}–${num(p.high_q, 1)} q), ${p.confidence} confidence, basis ${p.basis}.`,
      )
      reloadAll()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function refreshRisks(plan) {
    setBusyId(plan.id)
    try {
      const res = await planning.refreshRisks(plan.id)
      toast.success(
        res.created === 0
          ? `No new risks on “${plan.crop_name}” — ${res.updated} existing flag(s) re-checked against live evidence.`
          : `${res.created} new risk flag(s) on “${plan.crop_name}” from real evidence rows.`,
      )
      reloadAll()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function transition(plan, action) {
    setBusyId(plan.id)
    try {
      if (action === 'activate') await planning.activate(plan.id)
      else await planning.close(plan.id)
      toast.success(action === 'activate' ? 'Plan is now active.' : 'Plan closed — its projection stays as computed.')
      reloadAll()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await planningPlans.remove(deleting.id)
      toast.success('Season plan deleted.')
      setDeleting(null)
      reloadAll()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Farm risk & yield planner"
        description="Plan each season with your own yield assumption, see a low–high band built from your harvest history where it exists, and keep a risk board fed only by real evidence rows."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Planning' }]}
        actions={<Button icon={Plus} onClick={() => setModal({ open: true, plan: null })}>New season plan</Button>}
      />

      <div className="mb-6 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700">
        These are <strong>planning estimates, not guarantees</strong>. Expected yield is your own area × assumption;
        the low/high band comes from your comparable harvest records when there are at least two, otherwise it is a
        fixed ±20% “assumed-inputs” band with low confidence. Costs are the same ledger figures the Finance workspace
        reports. AgriSathi runs no yield model behind these numbers.
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Season plans" value={overview ? overview.plans_total : '…'} icon={Sprout} hint={`draft ${overview?.plans_by_status?.draft ?? 0} · active ${overview?.plans_by_status?.active ?? 0} · closed ${overview?.plans_by_status?.closed ?? 0}`} />
        <StatCard label="Projected total (computed plans)" value={overview ? (overview.projected_total_q === null ? '—' : `${num(overview.projected_total_q, 1)} q`) : '…'} icon={Activity} tone="harvest" hint={overview?.projected_reason ? 'Not computed yet — open a plan and Recompute' : `${overview?.plans_computed ?? 0} plan(s) with a stored snapshot`} />
        <StatCard label="Open risk flags" value={overview ? overview.open_flags : '…'} icon={ShieldAlert} tone={overview && overview.open_flags_by_severity?.high > 0 ? 'danger' : 'forest'} hint={overview ? `high ${overview.open_flags_by_severity.high} · watch ${overview.open_flags_by_severity.watch} · info ${overview.open_flags_by_severity.info}` : undefined} />
        <StatCard label="Harvest recorded" value={overview ? (overview.harvest_total_q === null ? '—' : `${num(overview.harvest_total_q, 1)} q`) : '…'} icon={ListChecks} tone="earth" hint={overview ? `${overview.harvest_records} entries` : undefined} />
      </div>

      <Tabs
        tabs={[
          { value: 'plans', label: 'Season plans' },
          { value: 'risks', label: 'Risk board' },
        ]}
        active={tab}
        onChange={setTab}
      />

      {tab === 'plans' ? (
        <Card
          title="Your season plans"
          action={
            <div className="flex items-center gap-2">
              <Select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                placeholder="All statuses"
                options={[
                  { value: 'draft', label: 'Draft' },
                  { value: 'active', label: 'Active' },
                  { value: 'closed', label: 'Closed' },
                ]}
              />
              <Button variant="secondary" icon={RefreshCw} onClick={reloadAll}>Reload</Button>
            </div>
          }
        >
          {listRes.loading ? (
            <Loading label="Loading your plans…" />
          ) : listRes.error ? (
            <ErrorState error={listRes.error} onRetry={listRes.reload} />
          ) : rows.length === 0 ? (
            <EmptyState
              icon={Sprout}
              title="No season plans yet"
              message="Create a plan with your own area and yield assumption — the planner will not guess either for you."
              action={<Button icon={Plus} onClick={() => setModal({ open: true, plan: null })}>New season plan</Button>}
            />
          ) : (
            <Table
              columns={[
                {
                  key: 'crop',
                  header: 'Plan',
                  render: (p) => (
                    <div className="min-w-0">
                      <p className="truncate font-medium text-forest-800">
                        {p.crop_name}
                        {p.variety ? ` (${p.variety})` : ''}
                      </p>
                      <p className="mt-0.5 text-xs text-forest-500">
                        {p.farm_name} · {p.season_display} · {num(p.area_hectares, 3)} ha @ {num(p.assumed_yield_q_per_ha, 2)} q/ha (your assumption)
                      </p>
                    </div>
                  ),
                },
                { key: 'status', header: 'Status', render: (p) => <Badge tone={PLAN_TONES[p.status] || 'neutral'}>{p.status_display}</Badge> },
                {
                  key: 'projection',
                  header: 'Projection band',
                  render: (p) =>
                    p.projection ? (
                      <button type="button" className="text-left" onClick={() => setInfo(p)}>
                        <p className="tabular-nums font-semibold text-forest-800">
                          {num(p.projection.expected_total_q, 1)} q
                          <span className="font-normal text-forest-500">
                            {' '}({num(p.projection.low_q, 1)}–{num(p.projection.high_q, 1)})
                          </span>
                        </p>
                        <p className="mt-0.5 text-xs text-forest-500">
                          <Badge tone={CONFIDENCE_TONES[p.projection.confidence] || 'neutral'}>{p.projection.confidence}</Badge>{' '}
                          {p.projection.basis} · {dateTime(p.projection.computed_at)} · how? 
                        </p>
                      </button>
                    ) : (
                      <button type="button" className="text-left text-sm text-forest-400 underline decoration-dotted" onClick={() => setInfo(p)}>
                        not computed yet
                      </button>
                    ),
                },
                {
                  key: 'variance',
                  header: 'Actual / variance',
                  align: 'right',
                  render: (p) =>
                    p.variance_q === null || p.variance_q === undefined ? (
                      <span className="text-sm text-forest-400">null — no harvest recorded</span>
                    ) : (
                      <span className="tabular-nums text-sm">
                        {num(p.actual_total_q, 1)} q ·{' '}
                        <span className={Number(p.variance_q) < 0 ? 'text-red-600' : 'text-forest-700'}>
                          {Number(p.variance_q) >= 0 ? '+' : ''}{num(p.variance_q, 1)} q ({num(p.variance_percent, 1)}%)
                        </span>
                      </span>
                    ),
                },
              ]}
              rows={rows}
              actions={(p) => (
                <span className="inline-flex flex-wrap justify-end gap-1">
                  <Button variant="secondary" icon={Calculator} loading={busyId === p.id} disabled={!p.can_compute} onClick={() => recompute(p)}>
                    Recompute
                  </Button>
                  <Button variant="secondary" icon={ShieldAlert} disabled={!p.can_compute} onClick={() => refreshRisks(p)}>
                    Risks
                  </Button>
                  <Button variant="secondary" icon={ClipboardList} onClick={() => setHarvest(p)}>Harvest</Button>
                  {p.status === 'draft' && p.can_manage && (
                    <Button variant="secondary" onClick={() => transition(p, 'activate')} loading={busyId === p.id}>Activate</Button>
                  )}
                  {p.status === 'active' && p.can_manage && (
                    <Button variant="secondary" onClick={() => transition(p, 'close')} loading={busyId === p.id}>Close</Button>
                  )}
                  {p.can_manage && (
                    <>
                      <button type="button" onClick={() => setModal({ open: true, plan: p })} aria-label="Edit plan" className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                        <Pencil size={16} />
                      </button>
                      <button type="button" onClick={() => setDeleting(p)} aria-label="Delete plan" className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                        <Trash2 size={16} />
                      </button>
                    </>
                  )}
                </span>
              )}
            />
          )}
          <p className="mt-3 flex items-start gap-2 text-xs text-forest-500">
            <AlertTriangle size={14} className="mt-0.5 shrink-0" />
            “Recompute” rebuilds the band from your inputs and your own comparable harvest records; “Risks” re-checks
            live evidence rows (alerts, tasks, irrigation, observations, unrecorded harvests) and never invents a flag.
          </p>
        </Card>
      ) : (
        <RiskBoard />
      )}

      <PlanFormModal
        open={modal.open}
        plan={modal.plan}
        farmOptions={farmOptions}
        onClose={() => setModal({ open: false, plan: null })}
        onSaved={() => {
          setModal({ open: false, plan: null })
          reloadAll()
        }}
      />

      <HarvestModal
        open={Boolean(harvest)}
        plan={harvest}
        onClose={() => setHarvest(null)}
        onChanged={reloadAll}
      />

      <ProjectionInfoModal open={Boolean(info)} plan={info} onClose={() => setInfo(null)} />

      <ConfirmDialog
        open={Boolean(deleting)}
        title="Delete this season plan?"
        message="Its harvest entries and risk flags will be removed too. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
