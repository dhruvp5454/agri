import { useEffect, useMemo, useState } from 'react'
import { CalendarDays, Edit3, MapPin, Package, Plus, Trash2, Warehouse } from 'lucide-react'
import { facilities } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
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
  StatusBadge,
  Table,
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateOnly, errorMessage, fieldErrors, money, num } from '../../utils/format'

/** Mirrors StorageFacility.FacilityType / Status in backend/warehouse/models.py. */
const FACILITY_TYPES = [
  { value: 'ambient', label: 'Ambient' },
  { value: 'cold', label: 'Cold storage' },
  { value: 'hermetic', label: 'Hermetic' },
  { value: 'grain_silo', label: 'Grain silo' },
  { value: 'other', label: 'Other' },
]

const STATUSES = [
  { value: 'available', label: 'Available' },
  { value: 'maintenance', label: 'Under maintenance' },
]

const typeLabel = (value) => FACILITY_TYPES.find((t) => t.value === value)?.label || value || '—'

/** DecimalField(max_digits=8, decimal_places=2) on capacity and rate; 5/1 on backup hours. */
const TONNE_LIMIT = 999999.99
const BACKUP_LIMIT = 9999.9

const EMPTY_FORM = {
  name: '',
  location: '',
  state: '',
  facility_type: 'ambient',
  capacity_tonnes: '',
  rate_per_tonne_day: '',
  power_backup_hours: '',
  certification: '',
  status: 'available',
  description: '',
}

function toFormValues(item) {
  if (!item) return EMPTY_FORM
  return {
    name: item.name ?? '',
    location: item.location ?? '',
    state: item.state ?? '',
    facility_type: item.facility_type ?? 'ambient',
    capacity_tonnes: item.capacity_tonnes != null ? String(item.capacity_tonnes) : '',
    rate_per_tonne_day: item.rate_per_tonne_day != null ? String(item.rate_per_tonne_day) : '',
    power_backup_hours: item.power_backup_hours != null ? String(item.power_backup_hours) : '',
    certification: item.certification ?? '',
    status: item.status ?? 'available',
    description: item.description ?? '',
  }
}

function FacilityFormModal({ open, item, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm(toFormValues(item))
  }, [open, item])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  const capacity = Number(form.capacity_tonnes)
  const rate = Number(form.rate_per_tonne_day)
  const backup = form.power_backup_hours === '' ? null : Number(form.power_backup_hours)

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.name.trim()) client.name = 'Site name is required.'
    else if (form.name.trim().length > 150) client.name = 'Keep the name under 150 characters.'
    if (!form.location.trim()) client.location = 'Location is required.'
    else if (form.location.trim().length > 200) client.location = 'Keep the location under 200 characters.'
    if (!form.state.trim()) client.state = 'State is required.'
    else if (form.state.trim().length > 100) client.state = 'Keep the state under 100 characters.'
    if (form.capacity_tonnes === '' || Number.isNaN(capacity) || capacity < 0.01) {
      client.capacity_tonnes = 'Capacity must be at least 0.01 tonnes.'
    } else if (capacity > TONNE_LIMIT) {
      client.capacity_tonnes = `Capacity cannot exceed ${TONNE_LIMIT} tonnes.`
    }
    if (form.rate_per_tonne_day === '' || Number.isNaN(rate) || rate < 0.01) {
      client.rate_per_tonne_day = 'Rate per tonne-day must be at least 0.01.'
    } else if (rate > TONNE_LIMIT) {
      client.rate_per_tonne_day = `Rate cannot exceed ${TONNE_LIMIT}.`
    }
    if (backup !== null && (Number.isNaN(backup) || backup < 0)) {
      client.power_backup_hours = 'Backup hours cannot be negative. Leave empty if unmeasured.'
    } else if (backup !== null && backup > BACKUP_LIMIT) {
      client.power_backup_hours = `Backup hours cannot exceed ${BACKUP_LIMIT}.`
    }
    if (form.certification.length > 120) client.certification = 'Keep the certificate number under 120 characters.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      // Only the writable serializer fields: used_tonnes / free_tonnes are computed server-side.
      // power_backup_hours is sent even when empty, because the serializer allows null and a
      // PATCH that omitted the key would keep an old measurement the operator has removed.
      const payload = {
        name: form.name.trim(),
        location: form.location.trim(),
        state: form.state.trim(),
        facility_type: form.facility_type,
        capacity_tonnes: capacity,
        rate_per_tonne_day: rate,
        power_backup_hours: backup,
        status: form.status,
        certification: form.certification.trim(),
        description: form.description,
      }
      if (item) await facilities.update(item.id, payload)
      else await facilities.create(payload)
      toast.success(item ? `${payload.name} updated.` : `${payload.name} added to your storage sites.`)
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  // The serializer does not refuse a capacity edit that drops below what is already inside,
  // so warn honestly instead of pretending the server would block it.
  const oversubscribed =
    item && item.used_tonnes != null && !Number.isNaN(capacity) && capacity < Number(item.used_tonnes)

  return (
    <Modal open={open} onClose={onClose} title={item ? `Edit ${item.name}` : 'Add a storage site'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Site name" htmlFor="sf-name" error={errors.name} required>
          <TextInput id="sf-name" value={form.name} onChange={update('name')} error={errors.name} required />
        </Field>
        <Field label="Facility type" htmlFor="sf-type" error={errors.facility_type}>
          <Select id="sf-type" value={form.facility_type} options={FACILITY_TYPES} onChange={update('facility_type')} />
        </Field>
        <Field label="Location" htmlFor="sf-location" error={errors.location} required>
          <TextInput id="sf-location" value={form.location} onChange={update('location')} error={errors.location} required placeholder="e.g. Nashik" />
        </Field>
        <Field label="State" htmlFor="sf-state" error={errors.state} required hint="Market searches match the state name exactly, ignoring case.">
          <TextInput id="sf-state" value={form.state} onChange={update('state')} error={errors.state} required placeholder="e.g. Maharashtra" />
        </Field>
        <Field label="Capacity (tonnes)" htmlFor="sf-capacity" error={errors.capacity_tonnes} required>
          <TextInput id="sf-capacity" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.capacity_tonnes} onChange={update('capacity_tonnes')} error={errors.capacity_tonnes} required />
        </Field>
        <Field label="Rate per tonne-day (₹)" htmlFor="sf-rate" error={errors.rate_per_tonne_day} required hint="Used by the server to compute charges when a load is released.">
          <TextInput id="sf-rate" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.rate_per_tonne_day} onChange={update('rate_per_tonne_day')} error={errors.rate_per_tonne_day} required />
        </Field>
        <Field
          label="Power backup (hours)"
          htmlFor="sf-backup"
          error={errors.power_backup_hours}
          hint="Optional. Leave empty when you have not measured it."
        >
          <TextInput id="sf-backup" type="number" min="0" step="0.1" inputMode="decimal" value={form.power_backup_hours} onChange={update('power_backup_hours')} error={errors.power_backup_hours} />
        </Field>
        <Field label="Status" htmlFor="sf-status" error={errors.status}>
          <Select id="sf-status" value={form.status} options={STATUSES} onChange={update('status')} />
        </Field>
        <Field
          label="Licence / certification number"
          htmlFor="sf-certification"
          error={errors.certification}
          className="sm:col-span-2"
          hint="Declared by you in your own words. AgriSathi does not verify it."
        >
          <TextInput id="sf-certification" value={form.certification} onChange={update('certification')} error={errors.certification} />
        </Field>
        <Field label="Description" htmlFor="sf-description" error={errors.description} className="sm:col-span-2" hint="Structure, loading access, handling rules… (the API stores text only — no photos, no sensors)">
          <TextArea id="sf-description" rows={3} value={form.description} onChange={update('description')} />
        </Field>
        {item ? (
          <p className="sm:col-span-2 text-xs text-forest-500">
            Occupied right now: <span className="font-semibold text-forest-700">{num(item.used_tonnes)} t</span> of{' '}
            {num(item.capacity_tonnes)} t, counted by the server over approved and stored deposits.
          </p>
        ) : null}
        {oversubscribed ? (
          <p className="sm:col-span-2 rounded-lg border border-harvest-400/40 bg-cream-100 px-3 py-2 text-xs text-harvest-600" role="alert">
            {num(item.used_tonnes)} t is already inside this site. Saving a smaller capacity is accepted by the
            server and leaves free capacity negative — new deposits and approvals will be refused until you raise
            it or the load is released.
          </p>
        ) : null}
        <div className="sm:col-span-2 flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            {item ? 'Save changes' : 'Add site'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function StorageFacilities() {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const canWrite = hasWorkspace('warehouse')
  const [modal, setModal] = useState({ open: false, item: null })
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  // The public list has no owner filter, so the operator's own sites are picked out of it.
  // `page_size` is capped at 100 by the API — a larger catalogue would need pagination.
  const ownRes = useApi(() => facilities.list({ page_size: 100 }), [])
  const sites = useMemo(
    () => (ownRes.data?.results ?? []).filter((f) => user && f.owner_id === user.id),
    [ownRes.data, user],
  )

  const totals = useMemo(() => {
    const rated = sites.reduce((sum, f) => sum + Number(f.capacity_tonnes || 0), 0)
    const used = sites.reduce((sum, f) => sum + Number(f.used_tonnes || 0), 0)
    return {
      rated,
      used,
      free: sites.reduce((sum, f) => sum + Number(f.free_tonnes || 0), 0),
      open: sites.filter((f) => f.status === 'available').length,
    }
  }, [sites])

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await facilities.remove(deleting.id)
      toast.success(`${deleting.name} removed.`)
      setDeleting(null)
      ownRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="My Storage Sites"
        description="The godowns and cold rooms you offer farmers. Capacity, rate and status are yours to set; the space already taken by approved and stored deposits is counted by AgriSathi and shown here read-only."
        breadcrumbs={[{ label: 'Storage', to: '/storage' }, { label: 'My Storage Sites' }]}
        actions={
          canWrite ? (
            <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>
              Add a site
            </Button>
          ) : (
            <Badge tone="warning">Your account has no Warehouse Operator grant, so sites are read-only</Badge>
          )
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="My sites" value={ownRes.loading ? '…' : sites.length} icon={Warehouse} />
        <StatCard label="Open for booking" value={ownRes.loading ? '…' : totals.open} icon={CalendarDays} tone="harvest" />
        <StatCard
          label="Tonnes inside my sites"
          value={ownRes.loading ? '…' : num(totals.used)}
          icon={Package}
          tone="earth"
          hint="Summed from the per-site figures the API returns"
        />
        <StatCard label="Free tonnes" value={ownRes.loading ? '…' : num(totals.free)} icon={Warehouse} />
      </div>

      <Card
        title="Sites you own"
        subtitle={
          sites.length
            ? `${num(totals.rated)} t of rated capacity across ${sites.length} site${sites.length === 1 ? '' : 's'}`
            : undefined
        }
      >
        {ownRes.loading ? (
          <Loading label="Loading your storage sites…" />
        ) : ownRes.error ? (
          <ErrorState error={ownRes.error} onRetry={ownRes.reload} />
        ) : sites.length === 0 ? (
          <EmptyState
            icon={Warehouse}
            title="No storage sites yet"
            message={
              canWrite
                ? 'Add a godown, cold room or silo with its capacity and daily rate so farmers can see the free space and request a deposit.'
                : 'You do not own any storage site. Only the operator who created a site can add or change one.'
            }
            action={canWrite ? <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>Add your first site</Button> : undefined}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'name',
                header: 'Site',
                render: (f) => (
                  <div>
                    <p className="font-semibold text-forest-900">{f.name}</p>
                    <p className="mt-0.5 flex items-center gap-1 text-xs text-forest-500">
                      <MapPin size={12} aria-hidden="true" />
                      {f.location}
                      {f.state ? `, ${f.state}` : ''}
                    </p>
                    <p className="text-xs text-forest-500">{typeLabel(f.facility_type)}</p>
                  </div>
                ),
              },
              {
                key: 'occupancy',
                header: 'Capacity',
                align: 'right',
                render: (f) => (
                  <div>
                    <p className="font-semibold text-forest-900">{num(f.free_tonnes)} t free</p>
                    <p className="text-xs text-forest-500">
                      of {num(f.capacity_tonnes)} t · {num(f.used_tonnes)} t taken
                    </p>
                    {Number(f.free_tonnes) < 0 ? (
                      <Badge tone="danger" className="mt-1">
                        Over rated capacity
                      </Badge>
                    ) : null}
                  </div>
                ),
              },
              {
                key: 'rate',
                header: 'Rate',
                align: 'right',
                render: (f) => (
                  <div>
                    <p>{money(f.rate_per_tonne_day)}</p>
                    <p className="text-xs text-forest-500">per tonne-day</p>
                  </div>
                ),
              },
              {
                key: 'power_backup_hours',
                header: 'Backup',
                align: 'right',
                render: (f) => (f.power_backup_hours == null ? <span className="text-forest-400">Not measured</span> : `${num(f.power_backup_hours, 1)} h`),
              },
              {
                key: 'certification',
                header: 'Declared licence',
                render: (f) =>
                  f.certification ? (
                    <div>
                      <p className="max-w-[14rem] truncate text-sm text-forest-700" title={f.certification}>
                        {f.certification}
                      </p>
                      <p className="text-xs text-forest-400">Declared, not verified by AgriSathi</p>
                    </div>
                  ) : (
                    <span className="text-sm text-forest-400">—</span>
                  ),
              },
              { key: 'status', header: 'Status', render: (f) => <StatusBadge status={f.status} /> },
              { key: 'created_at', header: 'Added', render: (f) => dateOnly(f.created_at) },
            ]}
            rows={sites}
            actions={
              canWrite
                ? (f) => (
                    <span className="inline-flex gap-1">
                      <button
                        type="button"
                        onClick={() => setModal({ open: true, item: f })}
                        aria-label={`Edit ${f.name}`}
                        className="rounded-lg p-2 text-forest-500 hover:bg-chill-50 hover:text-chill-700"
                      >
                        <Edit3 size={16} />
                      </button>
                      <button
                        type="button"
                        onClick={() => setDeleting(f)}
                        aria-label={`Delete ${f.name}`}
                        className="rounded-lg p-2 text-red-500 hover:bg-red-50"
                      >
                        <Trash2 size={16} />
                      </button>
                    </span>
                  )
                : undefined
            }
          />
        )}
      </Card>

      <p className="mt-4 rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        Free tonnes is rated capacity minus the deposits whose status is approved or stored, counted
        live by the API. An unapproved request reserves nothing, so two requests for the same space can
        both sit open until you approve the first one — approval re-checks the space on the server.
        Django, not this page, decides who may edit a site.
      </p>

      <FacilityFormModal
        open={modal.open}
        item={modal.item}
        onClose={() => setModal({ open: false, item: null })}
        onSaved={() => {
          setModal({ open: false, item: null })
          ownRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete ${deleting?.name || 'site'}?`}
        message="Farmers can no longer see or book this site. The deposit records held against it are deleted with it by the server. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
