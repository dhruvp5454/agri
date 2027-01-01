import { useEffect, useMemo, useState } from 'react'
import { CalendarDays, Edit3, MapPin, Plus, Trash2, Wrench } from 'lucide-react'
import { bookings, equipment } from '../services'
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
  StatCard,
  StatusBadge,
  Table,
  Tabs,
  TextArea,
  TextInput,
} from '../components/ui'
import { EQUIPMENT_CATEGORIES } from '../utils/constants'
import { dateOnly, errorMessage, fieldErrors, money, num, toDateInputValue } from '../utils/format'

const STATUS_OPTIONS = [
  { value: 'available', label: 'Available' },
  { value: 'maintenance', label: 'Under maintenance' },
]

const ORDERING_OPTIONS = [
  { value: '-created_at', label: 'Newest first' },
  { value: 'rental_price_per_day', label: 'Price per day: low to high' },
  { value: '-rental_price_per_day', label: 'Price per day: high to low' },
  { value: 'name', label: 'Name (A–Z)' },
]

const EMPTY_FORM = {
  name: '',
  category: 'tractor',
  rental_price_per_day: '',
  deposit: '',
  location: '',
  state: '',
  available_from: '',
  available_to: '',
  status: 'available',
  description: '',
}

function EquipmentFormModal({ open, item, onClose, onSaved }) {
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
            category: item.category ?? 'tractor',
            rental_price_per_day: item.rental_price_per_day != null ? String(item.rental_price_per_day) : '',
            deposit: item.deposit != null ? String(item.deposit) : '',
            location: item.location ?? '',
            state: item.state ?? '',
            available_from: toDateInputValue(item.available_from),
            available_to: toDateInputValue(item.available_to),
            status: item.status ?? 'available',
            description: item.description ?? '',
          }
        : EMPTY_FORM,
    )
  }, [open, item])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const price = Number(form.rental_price_per_day)
    const deposit = form.deposit === '' ? null : Number(form.deposit)
    const client = {}
    if (!form.name.trim()) client.name = 'Equipment name is required.'
    if (!form.location.trim()) client.location = 'Location is required.'
    if (!form.state.trim()) client.state = 'State is required.'
    if (!form.rental_price_per_day || Number.isNaN(price) || price <= 0) client.rental_price_per_day = 'Daily rental must be greater than 0.'
    if (deposit !== null && (Number.isNaN(deposit) || deposit < 0)) client.deposit = 'Deposit cannot be negative.'
    if (form.available_from && form.available_to && form.available_to < form.available_from) {
      client.available_to = 'Unavailable window ends before it starts.'
    }
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        name: form.name.trim(),
        category: form.category,
        rental_price_per_day: price,
        location: form.location.trim(),
        state: form.state.trim(),
        status: form.status,
        description: form.description,
      }
      if (deposit !== null) payload.deposit = deposit
      if (form.available_from) payload.available_from = form.available_from
      if (form.available_to) payload.available_to = form.available_to
      if (item) await equipment.update(item.id, payload)
      else await equipment.create(payload)
      toast.success(item ? 'Equipment updated.' : 'Equipment listed for rent.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={item ? `Edit ${item.name}` : 'List equipment for rent'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Equipment name" htmlFor="eq-name" error={errors.name} required>
          <TextInput id="eq-name" value={form.name} onChange={update('name')} error={errors.name} required />
        </Field>
        <Field label="Category" htmlFor="eq-category" error={errors.category}>
          <Select id="eq-category" value={form.category} options={EQUIPMENT_CATEGORIES} onChange={update('category')} error={errors.category} />
        </Field>
        <Field label="Rental price per day (₹)" htmlFor="eq-price" error={errors.rental_price_per_day} required>
          <TextInput id="eq-price" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.rental_price_per_day} onChange={update('rental_price_per_day')} error={errors.rental_price_per_day} required />
        </Field>
        <Field label="Security deposit (₹)" htmlFor="eq-deposit" error={errors.deposit} hint="Optional. Settled directly with the renter — not through AgriSathi.">
          <TextInput id="eq-deposit" type="number" min="0" step="0.01" inputMode="decimal" value={form.deposit} onChange={update('deposit')} />
        </Field>
        <Field label="Location" htmlFor="eq-location" error={errors.location} required>
          <TextInput id="eq-location" value={form.location} onChange={update('location')} error={errors.location} required />
        </Field>
        <Field label="State" htmlFor="eq-state" error={errors.state} required>
          <TextInput id="eq-state" value={form.state} onChange={update('state')} error={errors.state} required />
        </Field>
        <Field label="Available from" htmlFor="eq-from" error={errors.available_from}>
          <TextInput id="eq-from" type="date" value={form.available_from} onChange={update('available_from')} />
        </Field>
        <Field label="Available to" htmlFor="eq-to" error={errors.available_to}>
          <TextInput id="eq-to" type="date" value={form.available_to} onChange={update('available_to')} error={errors.available_to} />
        </Field>
        <Field label="Status" htmlFor="eq-status" error={errors.status}>
          <Select id="eq-status" value={form.status} options={STATUS_OPTIONS} onChange={update('status')} error={errors.status} />
        </Field>
        <Field label="Description" htmlFor="eq-description" error={errors.description} className="sm:col-span-2" hint="Capacity, operator availability, fuel terms… (photo upload is not offered by the API over JSON)">
          <TextArea id="eq-description" rows={3} value={form.description} onChange={update('description')} />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            {item ? 'Save changes' : 'List equipment'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function BookingRequestModal({ item, onClose }) {
  const toast = useToast()
  const [form, setForm] = useState({ start_date: '', end_date: '', message: '' })
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setForm({ start_date: '', end_date: '', message: '' })
    setError(null)
    setClientErrors({})
  }, [item?.id])

  if (!item) return null

  const errors = { ...clientErrors, ...fieldErrors(error) }
  const today = toDateInputValue(new Date())

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.start_date) client.start_date = 'Start date is required.'
    if (!form.end_date) client.end_date = 'End date is required.'
    if (form.start_date && form.start_date < today) client.start_date = 'Rental must start today or later.'
    if (form.start_date && form.end_date && form.end_date < form.start_date) client.end_date = 'End date cannot be before the start date.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const created = await bookings.create({
        equipment: item.id,
        start_date: form.start_date,
        end_date: form.end_date,
        message: form.message,
      })
      toast.success(`Booking request sent to ${item.owner_username}. Quoted total: ${money(created.quoted_total)}. The owner confirms availability.`)
      onClose()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const days =
    form.start_date && form.end_date && form.end_date >= form.start_date
      ? Math.round((new Date(form.end_date) - new Date(form.start_date)) / 86400000) + 1
      : null

  return (
    <Modal open onClose={onClose} title={`Request ${item.name}`} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <div className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
          {money(item.rental_price_per_day)}/day · owned by <span className="font-semibold">{item.owner_username}</span> · {item.location}
          {item.state ? `, ${item.state}` : ''}
        </div>
        <Field label="Start date" htmlFor="bk-start" error={errors.start_date} required>
          <TextInput id="bk-start" type="date" min={today} value={form.start_date} onChange={(e) => setForm((f) => ({ ...f, start_date: e.target.value }))} error={errors.start_date} required />
        </Field>
        <Field label="End date" htmlFor="bk-end" error={errors.end_date} required hint={days ? `${days} day(s) ≈ ${money(Number(item.rental_price_per_day) * days)} quoted` : 'Inclusive rental window.'}>
          <TextInput id="bk-end" type="date" min={form.start_date || today} value={form.end_date} onChange={(e) => setForm((f) => ({ ...f, end_date: e.target.value }))} error={errors.end_date} required />
        </Field>
        <Field label="Message to the owner" htmlFor="bk-message" error={errors.message}>
          <TextArea id="bk-message" rows={3} value={form.message} onChange={(e) => setForm((f) => ({ ...f, message: e.target.value }))} placeholder="Operator needs, fuel, pickup…" />
        </Field>
        <p className="text-xs text-forest-500">
          Requests do not block the calendar — the owner&apos;s approval confirms the dates, and overlapping
          confirmed bookings are rejected by the server.
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            Send booking request
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Equipment() {
  const toast = useToast()
  const { user } = useAuth()
  const [tab, setTab] = useState('browse')
  const [modal, setModal] = useState({ open: false, item: null })
  const [bookingTarget, setBookingTarget] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const browse = useList(
    ({ page, page_size, search, ...f }) =>
      equipment.list({
        page,
        page_size,
        search: search || undefined,
        category: f.category || undefined,
        state: f.state || undefined,
        location: f.location || undefined,
        status: f.status || undefined,
        ordering: f.ordering || '-created_at',
      }),
    { pageSize: 12 },
  )

  const mineRes = useApi(() => equipment.list({ page_size: 100 }), [])
  const mine = useMemo(
    () => (mineRes.data?.results ?? []).filter((e) => user && e.owner_id === user.id),
    [mineRes.data, user],
  )

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await equipment.remove(deleting.id)
      toast.success(`${deleting.name} removed from your rentals.`)
      setDeleting(null)
      mineRes.reload()
      browse.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Equipment Rental"
        description="Rent farm equipment from other farmers, or list your own. Requests are confirmed by the owner; no payment is processed by AgriSathi."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Equipment Rental' }]}
        actions={
          <Button
            icon={Plus}
            onClick={() => {
              if (!user) {
                toast.info('Please sign in to list equipment.')
                return
              }
              setModal({ open: true, item: null })
            }}
          >
            List equipment
          </Button>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard label="Marketplace listings" value={browse.loading ? '…' : browse.count} icon={Wrench} />
        <StatCard label="My equipment" value={mineRes.loading ? '…' : mine.length} icon={Wrench} tone="harvest" />
        <StatCard
          label="My available for rent"
          value={mineRes.loading ? '…' : mine.filter((e) => e.status === 'available').length}
          icon={CalendarDays}
          tone="earth"
        />
      </div>

      <Tabs
        tabs={[
          { value: 'browse', label: 'Browse rental market' },
          { value: 'mine', label: 'My equipment' },
        ]}
        active={tab}
        onChange={setTab}
      />

      {tab === 'browse' ? (
        <Card
          title="Equipment for rent"
          action={<SearchBox value={browse.search} onChange={browse.setSearch} placeholder="Search name or description…" className="w-64" />}
        >
          <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Category" htmlFor="br-category">
              <Select id="br-category" value={browse.filters.category || ''} onChange={(e) => browse.setFilter('category', e.target.value)} placeholder="All categories" options={EQUIPMENT_CATEGORIES} />
            </Field>
            <Field label="Location (partial)" htmlFor="br-location">
              <TextInput id="br-location" value={browse.filters.location || ''} onChange={(e) => browse.setFilter('location', e.target.value)} placeholder="e.g. Nashik" />
            </Field>
            <Field label="State (exact name)" htmlFor="br-state">
              <TextInput id="br-state" value={browse.filters.state || ''} onChange={(e) => browse.setFilter('state', e.target.value)} placeholder="e.g. Maharashtra" />
            </Field>
            <Field label="Sort by" htmlFor="br-order">
              <Select id="br-order" value={browse.filters.ordering || '-created_at'} onChange={(e) => browse.setFilter('ordering', e.target.value)} options={ORDERING_OPTIONS} />
            </Field>
          </div>

          {browse.loading ? (
            <Loading label="Loading equipment…" />
          ) : browse.error ? (
            <ErrorState error={browse.error} onRetry={browse.reload} />
          ) : browse.rows.length === 0 ? (
            <EmptyState
              icon={Wrench}
              title="No equipment matches"
              message="Try clearing filters, or list your own equipment so neighbours can rent it."
              action={<Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>List equipment</Button>}
            />
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {browse.rows.map((item) => {
                  const isMine = user && item.owner_id === user.id
                  const bookable = !isMine && item.status === 'available'
                  return (
                    <div key={item.id} className="card flex flex-col gap-3 p-4">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="flex items-center gap-1.5 font-semibold text-forest-900">
                            <Wrench size={16} className="shrink-0 text-forest-500" aria-hidden="true" />
                            <span className="truncate">{item.name}</span>
                          </p>
                          <p className="mt-0.5 flex items-center gap-1 text-xs text-forest-500">
                            <MapPin size={12} aria-hidden="true" />
                            {item.location}
                            {item.state ? `, ${item.state}` : ''}
                          </p>
                        </div>
                        <StatusBadge status={item.status} />
                      </div>

                      <div className="text-sm text-forest-700">
                        <p className="text-lg font-bold text-forest-900">
                          {money(item.rental_price_per_day)} <span className="text-sm font-medium text-forest-500">/ day</span>
                        </p>
                        <p className="mt-0.5 text-xs text-forest-500">
                          Deposit {item.deposit ? money(item.deposit) : '—'} · Category: {item.category}
                        </p>
                        {item.available_from || item.available_to ? (
                          <p className="mt-0.5 text-xs text-forest-500">
                            Window: {item.available_from ? dateOnly(item.available_from) : 'open'} – {item.available_to ? dateOnly(item.available_to) : 'open'}
                          </p>
                        ) : null}
                        {item.upcoming_approved_bookings > 0 ? (
                          <Badge tone="warning" className="mt-1">
                            {item.upcoming_approved_bookings} approved booking{item.upcoming_approved_bookings === 1 ? '' : 's'} upcoming
                          </Badge>
                        ) : null}
                      </div>

                      {item.description ? <p className="line-clamp-3 text-sm text-forest-600">{item.description}</p> : null}

                      <div className="mt-auto flex items-center justify-between gap-2 border-t border-forest-100 pt-3">
                        <span className="truncate text-xs text-forest-500">Owner: {item.owner_username}</span>
                        {isMine ? (
                          <Button variant="secondary" onClick={() => setTab('mine')}>
                            Manage
                          </Button>
                        ) : bookable ? (
                          <Button
                            icon={CalendarDays}
                            onClick={() => {
                              if (!user) {
                                toast.info('Please sign in to request a booking.')
                                return
                              }
                              setBookingTarget(item)
                            }}
                          >
                            Request booking
                          </Button>
                        ) : (
                          <span className="text-xs font-medium text-forest-400">Not bookable right now</span>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
              <Pagination page={browse.page} next={browse.next} previous={browse.previous} onPage={browse.setPage} count={browse.count} />
            </>
          )}
        </Card>
      ) : (
        <Card
          title="My equipment"
          action={<Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>Add equipment</Button>}
        >
          {mineRes.loading ? (
            <Loading label="Loading your equipment…" />
          ) : mineRes.error ? (
            <ErrorState error={mineRes.error} onRetry={mineRes.reload} />
          ) : mine.length === 0 ? (
            <EmptyState
              icon={Wrench}
              title="No equipment listed yet"
              message="List tractors, pumps, sprayers and more so nearby farmers can request them by date."
              action={<Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>List your first machine</Button>}
            />
          ) : (
            <Table
              columns={[
                {
                  key: 'name',
                  header: 'Equipment',
                  render: (item) => (
                    <div>
                      <p className="font-semibold text-forest-900">{item.name}</p>
                      <p className="text-xs text-forest-500">
                        {item.category} · {item.location}
                        {item.state ? `, ${item.state}` : ''}
                      </p>
                    </div>
                  ),
                },
                {
                  key: 'rental_price_per_day',
                  header: 'Rental/day',
                  align: 'right',
                  render: (item) => `${money(item.rental_price_per_day)}${item.deposit ? ` (+ ${money(item.deposit)} deposit)` : ''}`,
                },
                {
                  key: 'window',
                  header: 'Available window',
                  render: (item) =>
                    item.available_from || item.available_to
                      ? `${item.available_from ? dateOnly(item.available_from) : 'open'} – ${item.available_to ? dateOnly(item.available_to) : 'open'}`
                      : 'Always',
                },
                { key: 'status', header: 'Status', render: (item) => <StatusBadge status={item.status} /> },
                {
                  key: 'upcoming',
                  header: 'Upcoming bookings',
                  align: 'right',
                  render: (item) => num(item.upcoming_approved_bookings ?? 0, 0),
                },
              ]}
              rows={mine}
              actions={(item) => (
                <span className="inline-flex gap-1">
                  <button
                    type="button"
                    onClick={() => setModal({ open: true, item })}
                    aria-label={`Edit ${item.name}`}
                    className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700"
                  >
                    <Edit3 size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeleting(item)}
                    aria-label={`Delete ${item.name}`}
                    className="rounded-lg p-2 text-red-500 hover:bg-red-50"
                  >
                    <Trash2 size={16} />
                  </button>
                </span>
              )}
            />
          )}
        </Card>
      )}

      <EquipmentFormModal
        open={modal.open}
        item={modal.item}
        onClose={() => setModal({ open: false, item: null })}
        onSaved={() => {
          setModal({ open: false, item: null })
          mineRes.reload()
          browse.reload()
        }}
      />

      <BookingRequestModal item={bookingTarget} onClose={() => setBookingTarget(null)} />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete ${deleting?.name || 'equipment'}?`}
        message="Renters can no longer request it. Existing booking records are kept for history. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
