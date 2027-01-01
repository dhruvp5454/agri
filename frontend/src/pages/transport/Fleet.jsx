import { useEffect, useMemo, useState } from 'react'
import { ClipboardList, Edit3, Hourglass, MapPin, Plus, Trash2, Truck, Wrench } from 'lucide-react'
import { vehicles } from '../../services'
import { useApi, useDebounced } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { SearchBox } from '../../layouts/AppLayout'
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

const VEHICLE_CATEGORIES = [
  { value: 'tractor_trailer', label: 'Tractor Trailer' },
  { value: 'pickup', label: 'Pickup' },
  { value: 'lcv', label: 'Light Commercial Vehicle' },
  { value: 'hv', label: 'Heavy Vehicle' },
  { value: 'reefer', label: 'Reefer' },
  { value: 'other', label: 'Other' },
]

const STATUS_OPTIONS = [
  { value: 'available', label: 'Available for hire' },
  { value: 'maintenance', label: 'Under maintenance' },
]

const EMPTY_FORM = {
  name: '',
  registration_no: '',
  category: 'tractor_trailer',
  capacity_tonnes: '',
  rate_per_km: '',
  base_per_trip: '',
  home_location: '',
  home_state: '',
  status: 'available',
  notes: '',
}

function VehicleFormModal({ open, item, onClose, onSaved }) {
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
            name: item.name ?? '',
            registration_no: item.registration_no ?? '',
            category: item.category ?? 'other',
            capacity_tonnes: item.capacity_tonnes != null ? String(item.capacity_tonnes) : '',
            rate_per_km: item.rate_per_km != null ? String(item.rate_per_km) : '',
            base_per_trip: item.base_per_trip != null ? String(item.base_per_trip) : '',
            home_location: item.home_location ?? '',
            home_state: item.home_state ?? '',
            status: item.status ?? 'available',
            notes: item.notes ?? '',
          }
        : EMPTY_FORM,
    )
  }, [open, item])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const capacity = Number(form.capacity_tonnes)
    const rate = Number(form.rate_per_km)
    const base = form.base_per_trip === '' ? null : Number(form.base_per_trip)
    const client = {}
    if (!form.name.trim()) client.name = 'Vehicle name is required.'
    if (!form.registration_no.trim()) client.registration_no = 'Registration number is required.'
    if (!form.capacity_tonnes || Number.isNaN(capacity) || capacity <= 0) {
      client.capacity_tonnes = 'Capacity must be greater than 0 tonnes.'
    }
    if (!form.rate_per_km || Number.isNaN(rate) || rate <= 0) {
      client.rate_per_km = 'Per-kilometre rate must be greater than 0.'
    }
    if (base !== null && (Number.isNaN(base) || base < 0)) {
      client.base_per_trip = 'Fixed trip charge cannot be negative.'
    }
    if (!form.home_location.trim()) client.home_location = 'Home location is required.'
    if (!form.home_state.trim()) client.home_state = 'Home state is required.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        name: form.name.trim(),
        registration_no: form.registration_no.trim(),
        category: form.category,
        capacity_tonnes: capacity,
        rate_per_km: rate,
        home_location: form.home_location.trim(),
        home_state: form.home_state.trim(),
        status: form.status,
        notes: form.notes,
      }
      if (base !== null) payload.base_per_trip = base
      if (item) await vehicles.update(item.id, payload)
      else await vehicles.create(payload)
      toast.success(item ? `${payload.name} updated.` : `${payload.name} is on the books.`)
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={item ? `Edit ${item.name}` : 'List a vehicle for hire'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Vehicle name" htmlFor="vh-name" error={errors.name} required>
          <TextInput id="vh-name" value={form.name} onChange={update('name')} error={errors.name} required />
        </Field>
        <Field label="Registration number" htmlFor="vh-reg" error={errors.registration_no} required hint="Unique across AgriSathi — the server rejects a duplicate.">
          <TextInput id="vh-reg" value={form.registration_no} onChange={update('registration_no')} error={errors.registration_no} placeholder="MH12AB1234" required />
        </Field>
        <Field label="Category" htmlFor="vh-category" error={errors.category}>
          <Select id="vh-category" value={form.category} options={VEHICLE_CATEGORIES} onChange={update('category')} error={errors.category} />
        </Field>
        <Field label="Capacity (tonnes)" htmlFor="vh-capacity" error={errors.capacity_tonnes} required hint="A trip carrying more than this is refused by the server.">
          <TextInput id="vh-capacity" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.capacity_tonnes} onChange={update('capacity_tonnes')} error={errors.capacity_tonnes} required />
        </Field>
        <Field label="Rate per km (₹)" htmlFor="vh-rate" error={errors.rate_per_km} required>
          <TextInput id="vh-rate" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.rate_per_km} onChange={update('rate_per_km')} error={errors.rate_per_km} required />
        </Field>
        <Field label="Fixed charge per trip (₹)" htmlFor="vh-base" error={errors.base_per_trip} hint="Optional. Stays on its own if a trip is booked without a distance.">
          <TextInput id="vh-base" type="number" min="0" step="0.01" inputMode="decimal" value={form.base_per_trip} onChange={update('base_per_trip')} error={errors.base_per_trip} />
        </Field>
        <Field label="Home location" htmlFor="vh-location" error={errors.home_location} required>
          <TextInput id="vh-location" value={form.home_location} onChange={update('home_location')} error={errors.home_location} required />
        </Field>
        <Field label="Home state" htmlFor="vh-state" error={errors.home_state} required hint="Exact state name — buyers filter vehicles by it.">
          <TextInput id="vh-state" value={form.home_state} onChange={update('home_state')} error={errors.home_state} required />
        </Field>
        <Field label="Status" htmlFor="vh-status" error={errors.status}>
          <Select id="vh-status" value={form.status} options={STATUS_OPTIONS} onChange={update('status')} error={errors.status} />
        </Field>
        <Field label="Notes" htmlFor="vh-notes" error={errors.notes} className="sm:col-span-2" hint="Driver arrangement, tarpaulin, permit details…">
          <TextArea id="vh-notes" rows={3} value={form.notes} onChange={update('notes')} />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            {item ? 'Save changes' : 'Add vehicle'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Fleet() {
  const toast = useToast()
  const { hasWorkspace } = useAuth()
  const canManage = hasWorkspace('transporter')
  const [searchDraft, setSearchDraft] = useState('')
  const [filters, setFilters] = useState({ state: '', category: '', status: '' })
  const [modal, setModal] = useState({ open: false, item: null })
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const search = useDebounced(searchDraft, 350)

  // ?mine=1 is the server-side "vehicles I own" filter; ordering is fixed at newest-first.
  const listRes = useApi(
    () =>
      vehicles.list({
        mine: '1',
        page_size: 100,
        search: search || undefined,
        state: filters.state || undefined,
        category: filters.category || undefined,
        status: filters.status || undefined,
      }),
    [search, filters.state, filters.category, filters.status],
  )

  const rows = listRes.data?.results ?? []
  const stats = useMemo(() => {
    const open = rows.reduce((sum, v) => sum + Number(v.open_requests || 0), 0)
    return {
      total: rows.length,
      available: rows.filter((v) => v.status === 'available').length,
      maintenance: rows.filter((v) => v.status === 'maintenance').length,
      open,
    }
  }, [rows])

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await vehicles.remove(deleting.id)
      toast.success(`${deleting.name} removed from your fleet.`)
      setDeleting(null)
      listRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="My Fleet"
        description="The vehicles your account puts up for hire. Farmers, buyers and other transporters book trips against them from the transport market."
        breadcrumbs={[
          { label: 'Home', to: '/dashboard' },
          { label: 'Transport', to: '/transport' },
          { label: 'My Vehicles' },
        ]}
        actions={
          canManage ? (
            <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>
              Add vehicle
            </Button>
          ) : null
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Vehicles listed" value={listRes.loading ? '…' : stats.total} icon={Truck} />
        <StatCard label="Available for hire" value={listRes.loading ? '…' : stats.available} icon={MapPin} tone="earth" />
        <StatCard label="Under maintenance" value={listRes.loading ? '…' : stats.maintenance} icon={Wrench} tone="harvest" />
        <StatCard
          label="Open trip requests"
          value={listRes.loading ? '…' : stats.open}
          icon={Hourglass}
          tone="danger"
          hint="Requested, accepted or in transit across the whole fleet."
        />
      </div>

      <Card
        title="Vehicles on my account"
        subtitle="Newest first — the vehicles API exposes no sort parameter"
        action={<SearchBox value={searchDraft} onChange={setSearchDraft} placeholder="Search name or registration…" className="w-64" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <Field label="Category" htmlFor="fl-category">
            <Select
              id="fl-category"
              value={filters.category}
              placeholder="All categories"
              options={VEHICLE_CATEGORIES}
              onChange={(e) => setFilters((f) => ({ ...f, category: e.target.value }))}
            />
          </Field>
          <Field label="Status" htmlFor="fl-status">
            <Select
              id="fl-status"
              value={filters.status}
              placeholder="Any status"
              options={STATUS_OPTIONS}
              onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value }))}
            />
          </Field>
          <Field label="Home state (exact name)" htmlFor="fl-state">
            <TextInput
              id="fl-state"
              value={filters.state}
              placeholder="e.g. Maharashtra"
              onChange={(e) => setFilters((f) => ({ ...f, state: e.target.value }))}
            />
          </Field>
        </div>

        {listRes.loading ? (
          <Loading label="Loading your vehicles…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Truck}
            title={search || filters.state || filters.category || filters.status ? 'No vehicle matches these filters' : 'No vehicles listed yet'}
            message={
              search || filters.state || filters.category || filters.status
                ? 'Clear the filters above to see the whole fleet.'
                : 'Add a truck, trailer or pickup with its capacity and published tariff, and trip requests will start arriving.'
            }
            action={
              canManage ? (
                <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>
                  List your first vehicle
                </Button>
              ) : null
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'name',
                header: 'Vehicle',
                render: (v) => (
                  <div>
                    <p className="font-semibold text-forest-900">{v.name}</p>
                    <p className="text-xs text-forest-500">
                      {v.registration_no} · {v.category?.replace(/_/g, ' ')}
                    </p>
                  </div>
                ),
              },
              {
                key: 'capacity_tonnes',
                header: 'Capacity',
                align: 'right',
                render: (v) => `${num(v.capacity_tonnes)} t`,
              },
              {
                key: 'tariff',
                header: 'Published tariff',
                align: 'right',
                render: (v) => (
                  <div>
                    <p>{money(v.rate_per_km)} /km</p>
                    <p className="text-xs text-forest-500">+ {money(v.base_per_trip)} fixed per trip</p>
                  </div>
                ),
              },
              {
                key: 'home',
                header: 'Home base',
                render: (v) => (
                  <span>
                    {v.home_location}
                    {v.home_state ? `, ${v.home_state}` : ''}
                  </span>
                ),
              },
              {
                key: 'open_requests',
                header: 'Open trips',
                align: 'right',
                render: (v) =>
                  Number(v.open_requests) > 0 ? (
                    <Badge tone="warning">
                      <ClipboardList size={12} aria-hidden="true" />
                      {num(v.open_requests, 0)} open
                    </Badge>
                  ) : (
                    <span className="text-forest-400">—</span>
                  ),
              },
              { key: 'status', header: 'Status', render: (v) => <StatusBadge status={v.status} /> },
              { key: 'created_at', header: 'Listed', render: (v) => dateOnly(v.created_at) },
            ]}
            rows={rows}
            actions={
              canManage
                ? (v) => (
                    <span className="inline-flex gap-1">
                      <button
                        type="button"
                        onClick={() => setModal({ open: true, item: v })}
                        aria-label={`Edit ${v.name}`}
                        className="rounded-lg p-2 text-forest-500 hover:bg-haul-50 hover:text-haul-700"
                      >
                        <Edit3 size={16} />
                      </button>
                      <button
                        type="button"
                        onClick={() => setDeleting(v)}
                        aria-label={`Delete ${v.name}`}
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

        <p className="mt-4 text-xs leading-relaxed text-forest-500">
          A vehicle in maintenance is refused by the booking endpoint, and its card stops offering a
          trip request. Only the account that registered a vehicle may change or delete it — the API
          checks that on the row itself, so hiding these buttons is presentation only.
        </p>
      </Card>

      <VehicleFormModal
        open={modal.open}
        item={modal.item}
        onClose={() => setModal({ open: false, item: null })}
        onSaved={() => {
          setModal({ open: false, item: null })
          listRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete ${deleting?.name || 'vehicle'}?`}
        message="Nobody can book a trip on it any more. Trips already raised on it stay in the records. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
