import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  CalendarClock,
  FileText,
  LandPlot,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sprout,
  Trash2,
  Wallet,
} from 'lucide-react'
import { farms } from '../../services'
import { insurance, insurancePolicies } from '../../services/insurance'
import { useApi } from '../../hooks/useApi'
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
  Pagination,
  Select,
  StatCard,
  Table,
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateOnly, errorMessage, fieldErrors, money, num, toDateInputValue } from '../../utils/format'

/*
 * Honesty rules on this page:
 *  - AgriSathi is a RECORD of the cover a farmer was told they hold. It is not an insurer: it
 *    never confirms a policy is valid, computes a payout, or speaks for the insurer.
 *  - Every amount is a figure the farmer typed. Nothing is invented server-side or here.
 *  - `renewal_due` and `days_to_end` are derived by Django from the policy's own end date; we
 *    only render them, we never recompute a status from the client.
 *  - Edit/delete controls appear only where the server's `can_manage` boolean says so — hiding
 *    is decoration; the endpoint is what actually enforces it.
 */

const COVER_TYPES = [
  { value: 'area_based', label: 'Area-based' },
  { value: 'weather_index', label: 'Weather-index' },
  { value: 'asset', label: 'Asset' },
]

const AREA_UNITS = [
  { value: 'acre', label: 'Acre' },
  { value: 'hectare', label: 'Hectare' },
  { value: 'guntha', label: 'Guntha' },
  { value: 'bigha', label: 'Bigha' },
  { value: 'ground', label: 'Ground' },
  { value: 'cent', label: 'Cent' },
]

const POLICY_STATUSES = [
  { value: 'active', label: 'Active' },
  { value: 'renewal_due', label: 'Renewal due' },
  { value: 'lapsed', label: 'Lapsed' },
  { value: 'closed', label: 'Closed' },
]

// Tones for the statuses this app owns. Kept local so the page never leans on a shared map.
const POLICY_TONES = { active: 'success', renewal_due: 'warning', lapsed: 'danger', closed: 'neutral' }

function PolicyStatusBadge({ status, label }) {
  if (!status) return <span className="text-sm text-forest-400">—</span>
  return <Badge tone={POLICY_TONES[status] || 'neutral'}>{(label || status).replace(/_/g, ' ')}</Badge>
}

/* ------------------------------------------------------------- policy form */

const EMPTY_FORM = {
  scheme_name: '',
  insurer_name: '',
  policy_number: '',
  farm: '',
  crop_name: '',
  cover_type: 'area_based',
  insured_area: '',
  area_unit: 'acre',
  sum_insured: '',
  premium: '',
  start_date: '',
  end_date: '',
  status: 'active',
  notes: '',
}

function policyToForm(policy) {
  if (!policy) return EMPTY_FORM
  return {
    scheme_name: policy.scheme_name ?? '',
    insurer_name: policy.insurer_name ?? '',
    policy_number: policy.policy_number ?? '',
    farm: policy.farm != null ? String(policy.farm) : '',
    crop_name: policy.crop_name ?? '',
    cover_type: policy.cover_type ?? 'area_based',
    insured_area: policy.insured_area != null ? String(policy.insured_area) : '',
    area_unit: policy.area_unit ?? 'acre',
    sum_insured: policy.sum_insured != null ? String(policy.sum_insured) : '',
    premium: policy.premium != null ? String(policy.premium) : '',
    start_date: toDateInputValue(policy.start_date),
    end_date: toDateInputValue(policy.end_date),
    status: policy.status ?? 'active',
    notes: policy.notes ?? '',
  }
}

function PolicyFormModal({ open, policy, farmOptions, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm(policyToForm(policy))
  }, [open, policy])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    const payload = {
      scheme_name: form.scheme_name,
      insurer_name: form.insurer_name,
      policy_number: form.policy_number,
      crop_name: form.crop_name,
      cover_type: form.cover_type,
      insured_area: form.insured_area,
      area_unit: form.area_unit,
      sum_insured: form.sum_insured,
      premium: form.premium,
      start_date: form.start_date,
      end_date: form.end_date,
      status: form.status,
    }
    if (form.farm) payload.farm = Number(form.farm)
    if (form.notes) payload.notes = form.notes
    try {
      if (policy) await insurancePolicies.update(policy.id, payload)
      else await insurancePolicies.create(payload)
      toast.success(policy ? 'Policy record updated.' : 'Policy record added to your book.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)
  const invalidDates = form.start_date && form.end_date && form.end_date < form.start_date

  return (
    <Modal open={open} onClose={onClose} title={policy ? 'Edit policy record' : 'New policy record'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Scheme name" htmlFor="scheme_name" error={errors.scheme_name} required>
          <TextInput id="scheme_name" value={form.scheme_name} onChange={update('scheme_name')} error={errors.scheme_name} required placeholder="e.g. PMFBY Kharif" />
        </Field>
        <Field label="Insurer name" htmlFor="insurer_name" error={errors.insurer_name} required>
          <TextInput id="insurer_name" value={form.insurer_name} onChange={update('insurer_name')} error={errors.insurer_name} required placeholder="e.g. New India Assurance" />
        </Field>
        <Field
          label="Policy number"
          htmlFor="policy_number"
          error={errors.policy_number}
          required
          hint="Copy it exactly as the insurer wrote it."
        >
          <TextInput id="policy_number" value={form.policy_number} onChange={update('policy_number')} error={errors.policy_number} required />
        </Field>
        <Field label="Farm (optional)" htmlFor="farm" error={errors.farm}>
          <Select
            id="farm"
            value={form.farm}
            onChange={update('farm')}
            error={errors.farm}
            placeholder="Not linked to a farm"
            options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
          />
        </Field>
        <Field label="Crop name" htmlFor="crop_name" error={errors.crop_name} required>
          <TextInput id="crop_name" value={form.crop_name} onChange={update('crop_name')} error={errors.crop_name} required />
        </Field>
        <Field label="Cover type" htmlFor="cover_type" error={errors.cover_type}>
          <Select id="cover_type" value={form.cover_type} onChange={update('cover_type')} options={COVER_TYPES} />
        </Field>
        <Field label="Insured area" htmlFor="insured_area" error={errors.insured_area} required>
          <TextInput id="insured_area" type="number" min="0" step="0.001" inputMode="decimal" value={form.insured_area} onChange={update('insured_area')} error={errors.insured_area} required />
        </Field>
        <Field label="Area unit" htmlFor="area_unit" error={errors.area_unit}>
          <Select id="area_unit" value={form.area_unit} onChange={update('area_unit')} options={AREA_UNITS} />
        </Field>
        <Field
          label="Sum insured"
          htmlFor="sum_insured"
          error={errors.sum_insured}
          required
          hint="The liability figure written on your policy — you type it, AgriSathi does not compute it."
        >
          <TextInput id="sum_insured" type="number" min="0" step="0.01" inputMode="decimal" value={form.sum_insured} onChange={update('sum_insured')} error={errors.sum_insured} required />
        </Field>
        <Field label="Premium paid" htmlFor="premium" error={errors.premium} required>
          <TextInput id="premium" type="number" min="0" step="0.01" inputMode="decimal" value={form.premium} onChange={update('premium')} error={errors.premium} required />
        </Field>
        <Field label="Cover starts" htmlFor="start_date" error={errors.start_date} required>
          <TextInput id="start_date" type="date" value={form.start_date} onChange={update('start_date')} error={errors.start_date} required />
        </Field>
        <Field
          label="Cover ends"
          htmlFor="end_date"
          error={errors.end_date || (invalidDates ? 'Cover cannot end before it starts.' : undefined)}
          required
        >
          <TextInput id="end_date" type="date" value={form.end_date} onChange={update('end_date')} error={errors.end_date || (invalidDates ? 'x' : undefined)} required />
        </Field>
        <Field label="Status" htmlFor="status" error={errors.status}>
          <Select id="status" value={form.status} onChange={update('status')} options={POLICY_STATUSES} />
        </Field>
        <Field label="Notes" htmlFor="notes" error={errors.notes} className="sm:col-span-2">
          <TextArea id="notes" rows={3} value={form.notes} onChange={update('notes')} placeholder="Anything you want to remember about this cover." />
        </Field>
        <p className="sm:col-span-2 text-xs text-forest-500">
          This is your own record of the cover you hold. AgriSathi does not verify it with the insurer and cannot
          confirm a policy is active — check your policy document.
        </p>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy} disabled={invalidDates}>
            {policy ? 'Save changes' : 'Add policy'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

/* --------------------------------------------------------------------- page */

export default function Policies() {
  const navigate = useNavigate()
  const toast = useToast()
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState('')
  const [renewalOnly, setRenewalOnly] = useState(false)
  const [search, setSearch] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [modal, setModal] = useState({ open: false, policy: null })
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmOptions = farmsRes.data?.results ?? []

  const params = useMemo(
    () => ({
      page,
      page_size: 10,
      status: statusFilter || undefined,
      renewal_due: renewalOnly ? 'true' : undefined,
      search: search || undefined,
    }),
    [page, statusFilter, renewalOnly, search],
  )

  const listRes = useApi(() => insurancePolicies.list(params), [params])
  const summaryRes = useApi(() => insurance.summary(), [])

  const rows = listRes.data?.results ?? []
  const summary = summaryRes.data

  const reloadAll = () => {
    listRes.reload()
    summaryRes.reload()
  }

  function applySearch() {
    setPage(1)
    setSearch(searchInput.trim())
  }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await insurancePolicies.remove(deleting.id)
      toast.success('Policy record deleted.')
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
        title="Crop insurance · Policies"
        description="Keep a private record of the crop-insurance cover you hold, and file claims against it. AgriSathi tracks your policy — it is not an insurer."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Insurance' }, { label: 'Policies' }]}
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" icon={FileText} onClick={() => navigate('/insurance/claims')}>
              Claims
            </Button>
            <Button icon={Plus} onClick={() => setModal({ open: true, policy: null })}>
              New policy
            </Button>
          </div>
        }
      />

      <div className="mb-6 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700">
        These are <strong>your own records</strong> of cover you were told you hold. AgriSathi does not verify a
        policy with the insurer, does not decide payouts, and never speaks for an insurer. Amounts here are figures
        you typed from a policy document.
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Policies on file" value={summary ? summary.policies_on_file : '…'} icon={ShieldCheck} hint={summary ? summary.scope : undefined} />
        <StatCard label="Active cover" value={summary ? summary.policies_active : '…'} icon={Sprout} tone="forest" hint="active + renewal due" />
        <StatCard
          label="Renewal due"
          value={summary ? summary.policies_renewal_due : '…'}
          icon={CalendarClock}
          tone={summary && summary.policies_renewal_due > 0 ? 'danger' : 'harvest'}
          hint={summary ? `within ${summary.renewal_window_days} days of end` : undefined}
        />
        <StatCard label="Open claims" value={summary ? summary.open_claims : '…'} icon={Wallet} tone="earth" hint="filed, awaiting decision" />
      </div>

      <Card
        title="Your policy book"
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
              options={POLICY_STATUSES}
            />
            <Checkbox id="renewal-only" label="Renewal due" checked={renewalOnly} onChange={(e) => { setPage(1); setRenewalOnly(e.target.checked) }} />
            <div className="flex items-center gap-1">
              <TextInput
                id="search"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), applySearch())}
                placeholder="policy, scheme, crop…"
                className="w-44"
              />
              <Button variant="secondary" icon={Search} onClick={applySearch} aria-label="Search policies" />
            </div>
            <Button variant="secondary" icon={RefreshCw} onClick={reloadAll}>Reload</Button>
          </div>
        }
      >
        {listRes.loading ? (
          <Loading label="Loading your policies…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={ShieldCheck}
            title="No policies match this view"
            message={
              statusFilter || search || renewalOnly
                ? 'Try clearing the filters, or add the cover you hold.'
                : 'Add the crop-insurance cover you hold to start tracking claims against it.'
            }
            action={<Button icon={Plus} onClick={() => setModal({ open: true, policy: null })}>New policy</Button>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'policy',
                header: 'Policy',
                render: (p) => (
                  <div className="min-w-0">
                    <p className="truncate font-medium text-forest-800">{p.scheme_name}</p>
                    <p className="mt-0.5 text-xs text-forest-500">
                      {p.policy_number} · {p.insurer_name}
                    </p>
                  </div>
                ),
              },
              {
                key: 'crop',
                header: 'Crop & area',
                render: (p) => (
                  <div className="min-w-0">
                    <p className="text-sm text-forest-700">{p.crop_name}</p>
                    <p className="mt-0.5 flex items-center gap-1 text-xs text-forest-500">
                      <LandPlot size={12} className="shrink-0" />
                      {num(p.insured_area, 3)} {p.area_unit_display} · {p.cover_type_display}
                    </p>
                  </div>
                ),
              },
              {
                key: 'cover',
                header: 'Sum insured / premium',
                align: 'right',
                render: (p) => (
                  <div className="tabular-nums text-sm">
                    <p className="font-medium text-forest-800">{money(p.sum_insured)}</p>
                    <p className="text-xs text-forest-500">premium {money(p.premium)}</p>
                  </div>
                ),
              },
              {
                key: 'period',
                header: 'Cover period',
                render: (p) => (
                  <div className="min-w-0 text-sm">
                    <p className="text-forest-700">
                      {dateOnly(p.start_date)} – {dateOnly(p.end_date)}
                    </p>
                    <p className="mt-0.5 text-xs text-forest-500">
                      {p.status === 'closed'
                        ? 'closed'
                        : p.days_to_end < 0
                          ? `ended ${Math.abs(p.days_to_end)} d ago`
                          : `${p.days_to_end} d to end`}
                      {p.renewal_due && p.status !== 'closed' ? ' · renewal window' : ''}
                    </p>
                  </div>
                ),
              },
              {
                key: 'status',
                header: 'Status',
                render: (p) => (
                  <div className="flex flex-col items-start gap-1">
                    <PolicyStatusBadge status={p.status} label={p.status_display} />
                    <span className="text-xs text-forest-500">{p.claim_count} claim{p.claim_count === 1 ? '' : 's'}</span>
                  </div>
                ),
              },
            ]}
            rows={rows}
            actions={(p) => (
              <span className="inline-flex flex-wrap justify-end gap-1">
                <Button variant="secondary" icon={FileText} onClick={() => navigate(`/insurance/claims?policy=${p.id}`)}>
                  Claims
                </Button>
                {p.can_manage && (
                  <>
                    <button type="button" onClick={() => setModal({ open: true, policy: p })} aria-label="Edit policy" className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                      <Pencil size={16} />
                    </button>
                    <button type="button" onClick={() => setDeleting(p)} aria-label="Delete policy" className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                      <Trash2 size={16} />
                    </button>
                  </>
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
        <p className="mt-3 text-xs text-forest-500">
          The “renewal due” figure is derived by the server from each policy’s end date — not a claim that your
          insurer has approved anything.
        </p>
      </Card>

      <PolicyFormModal
        open={modal.open}
        policy={modal.policy}
        farmOptions={farmOptions}
        onClose={() => setModal({ open: false, policy: null })}
        onSaved={() => {
          setModal({ open: false, policy: null })
          reloadAll()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title="Delete this policy record?"
        message="Its claims, evidence and history are removed too. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
