import { useEffect, useState } from 'react'
import { CalendarPlus, MapPin, Store, Truck } from 'lucide-react'
import { farms, transportRequests, vehicles } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useList } from '../../hooks/useList'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { SearchBox } from '../../layouts/AppLayout'
import {
  Badge,
  Button,
  Card,
  Checkbox,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  LinkButton,
  Loading,
  Modal,
  PageHeader,
  Pagination,
  Select,
  StatCard,
  StatusBadge,
  TextArea,
  TextInput,
} from '../../components/ui'
import { errorMessage, fieldErrors, money, num, toDateInputValue } from '../../utils/format'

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

const EMPTY_TRIP = {
  cargo: '',
  quantity_tonnes: '',
  pickup_location: '',
  drop_location: '',
  distance_km: '',
  pickup_date: '',
  delivery_by: '',
  farm: '',
  message: '',
}

function TripRequestModal({ vehicle, onClose }) {
  const toast = useToast()
  const { hasWorkspace } = useAuth()
  const [form, setForm] = useState(EMPTY_TRIP)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  // /farms/ is a farmer endpoint, so it is only fetched for accounts that hold that workspace.
  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [], {
    skip: !hasWorkspace('farmer'),
  })

  useEffect(() => {
    setForm(EMPTY_TRIP)
    setError(null)
    setClientErrors({})
  }, [vehicle?.id])

  if (!vehicle) return null

  const today = toDateInputValue(new Date())
  const errors = { ...clientErrors, ...fieldErrors(error) }
  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const farmOptions = (farmsRes.data?.results ?? []).map((farm) => ({
    value: String(farm.id),
    label: `${farm.name}${farm.location ? ` — ${farm.location}` : ''}`,
  }))

  async function submit(event) {
    event.preventDefault()
    const quantity = Number(form.quantity_tonnes)
    const distance = form.distance_km === '' ? null : Number(form.distance_km)
    const capacity = Number(vehicle.capacity_tonnes)
    const client = {}
    if (!form.cargo.trim()) client.cargo = 'What is being carried is required.'
    if (!form.quantity_tonnes || Number.isNaN(quantity) || quantity <= 0) {
      client.quantity_tonnes = 'Load must be greater than 0 tonnes.'
    } else if (quantity > capacity) {
      client.quantity_tonnes = `${vehicle.name} is registered for ${num(capacity)} t; the server refuses a heavier load.`
    }
    if (!form.pickup_location.trim()) client.pickup_location = 'Pickup location is required.'
    if (!form.drop_location.trim()) client.drop_location = 'Drop location is required.'
    if (!form.pickup_date) client.pickup_date = 'Pickup date is required.'
    else if (form.pickup_date < today) client.pickup_date = 'Pickup must be today or later.'
    if (form.delivery_by && form.pickup_date && form.delivery_by < form.pickup_date) {
      client.delivery_by = 'Delivery date cannot be before pickup date.'
    }
    if (distance !== null && (Number.isNaN(distance) || distance < 0)) {
      client.distance_km = 'Distance cannot be negative.'
    }
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        vehicle: vehicle.id,
        cargo: form.cargo.trim(),
        quantity_tonnes: quantity,
        pickup_location: form.pickup_location.trim(),
        drop_location: form.drop_location.trim(),
        pickup_date: form.pickup_date,
        message: form.message,
      }
      if (distance !== null) payload.distance_km = distance
      if (form.delivery_by) payload.delivery_by = form.delivery_by
      if (form.farm) payload.farm = Number(form.farm)
      const trip = await transportRequests.create(payload)
      toast.success(
        `Trip request sent to ${trip.owner_username}. Quoted at ${money(trip.quoted_cost)} — the owner still has to accept it.`,
      )
      onClose()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open onClose={onClose} title={`Request a trip on ${vehicle.name}`} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <div className="rounded-lg bg-haul-50 px-3 py-2 text-sm text-haul-800 sm:col-span-2">
          {vehicle.registration_no} · based at {vehicle.home_location}
          {vehicle.home_state ? `, ${vehicle.home_state}` : ''} · takes {num(vehicle.capacity_tonnes)} t
          <br />
          <span className="text-xs text-haul-700">
            Published tariff: {money(vehicle.rate_per_km)} per km plus {money(vehicle.base_per_trip)} fixed
            per trip. AgriSathi works the quote out on the server and returns it with the request — the
            figure you see after sending is the stored quote, not an estimate.
          </span>
        </div>
        <Field label="Cargo" htmlFor="tr-cargo" error={errors.cargo} required>
          <TextInput id="tr-cargo" value={form.cargo} onChange={update('cargo')} error={errors.cargo} placeholder="e.g. 4 t tomatoes" required />
        </Field>
        <Field label="Load (tonnes)" htmlFor="tr-quantity" error={errors.quantity_tonnes} required hint={`Registered capacity ${num(vehicle.capacity_tonnes)} t.`}>
          <TextInput id="tr-quantity" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.quantity_tonnes} onChange={update('quantity_tonnes')} error={errors.quantity_tonnes} required />
        </Field>
        <Field label="Pickup location" htmlFor="tr-pickup" error={errors.pickup_location} required>
          <TextInput id="tr-pickup" value={form.pickup_location} onChange={update('pickup_location')} error={errors.pickup_location} required />
        </Field>
        <Field label="Drop location" htmlFor="tr-drop" error={errors.drop_location} required>
          <TextInput id="tr-drop" value={form.drop_location} onChange={update('drop_location')} error={errors.drop_location} required />
        </Field>
        <Field label="Pickup date" htmlFor="tr-pickup-date" error={errors.pickup_date} required>
          <TextInput id="tr-pickup-date" type="date" min={today} value={form.pickup_date} onChange={update('pickup_date')} error={errors.pickup_date} required />
        </Field>
        <Field label="Deliver by" htmlFor="tr-delivery" error={errors.delivery_by} hint="Optional.">
          <TextInput id="tr-delivery" type="date" min={form.pickup_date || today} value={form.delivery_by} onChange={update('delivery_by')} error={errors.delivery_by} />
        </Field>
        <Field label="Distance (km)" htmlFor="tr-distance" error={errors.distance_km} hint="Optional — without it the quote holds only the fixed trip charge, because nothing is guessed about your route.">
          <TextInput id="tr-distance" type="number" min="0" step="0.01" inputMode="decimal" value={form.distance_km} onChange={update('distance_km')} error={errors.distance_km} />
        </Field>
        {farmOptions.length > 0 ? (
          <Field label="Link one of your farms" htmlFor="tr-farm" error={errors.farm} hint="Optional.">
            <Select id="tr-farm" value={form.farm} onChange={update('farm')} placeholder="No linked farm" options={farmOptions} error={errors.farm} />
          </Field>
        ) : null}
        <Field label="Message to the vehicle owner" htmlFor="tr-message" error={errors.message} className="sm:col-span-2" hint="Loading arrangements, bags or crates, tarpaulin, contact number…">
          <TextArea id="tr-message" rows={3} value={form.message} onChange={update('message')} />
        </Field>
        <p className="text-xs text-forest-500 sm:col-span-2">
          A request does not reserve the vehicle. {vehicle.owner_username} accepts or rejects it, and
          Django answers 403 or 400 if the trip cannot be booked.
        </p>
        <div className="flex justify-end gap-2 pt-1 sm:col-span-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" icon={CalendarPlus} loading={busy}>
            Send trip request
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function TransportMarket() {
  const { user, hasWorkspace } = useAuth()
  const canBook = hasWorkspace('farmer') || hasWorkspace('buyer') || hasWorkspace('transporter')
  const [target, setTarget] = useState(null)

  // These are exactly the parameters VehicleViewSet.get_queryset reads; there is no sort
  // parameter on the endpoint, so none is offered.
  const browse = useList(
    ({ page, page_size, search, ...f }) =>
      vehicles.list({
        page,
        page_size,
        search: search || undefined,
        state: f.state || undefined,
        category: f.category || undefined,
        status: f.status || undefined,
        mine: f.mine || undefined,
      }),
    { pageSize: 12 },
  )

  const mineRes = useApi(() => vehicles.list({ mine: '1', page_size: 100 }), [])
  const mineCount = mineRes.data?.results?.length ?? 0

  return (
    <div>
      <PageHeader
        title="Transport Market"
        description="Every goods vehicle registered on AgriSathi, with the tariff its owner publishes. Request a trip and the server returns the quote; the owner then decides."
        breadcrumbs={[
          { label: 'Home', to: '/dashboard' },
          // /transport is the transporter dashboard, so it is only a link for accounts that hold it.
          ...(hasWorkspace('transporter') ? [{ label: 'Transport', to: '/transport' }] : []),
          { label: 'All Vehicles' },
        ]}
        actions={
          <span className="flex flex-wrap gap-2">
            {hasWorkspace('transporter') ? (
              <LinkButton to="/transport/fleet" variant="secondary" icon={Truck}>
                My fleet
              </LinkButton>
            ) : null}
            <LinkButton to="/transport/trips" icon={CalendarPlus}>
              My trips
            </LinkButton>
          </span>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2">
        <StatCard label="Vehicles in the catalogue" value={browse.loading ? '…' : browse.count} icon={Store} />
        <StatCard label="Listed on my account" value={mineRes.loading ? '…' : mineCount} icon={Truck} tone="earth" />
      </div>

      {!canBook ? (
        <p className="mb-4 rounded-xl border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700 shadow-card">
          Booking a trip needs the farmer, buyer or transporter workspace on your account, so this
          catalogue is read-only here. Django rejects the request itself with HTTP 403 — hiding the
          button changes nothing about that.
        </p>
      ) : null}

      <Card
        title="Vehicles for hire"
        action={<SearchBox value={browse.search} onChange={browse.setSearch} placeholder="Search name or registration…" className="w-64" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Category" htmlFor="mk-category">
            <Select id="mk-category" value={browse.filters.category || ''} onChange={(e) => browse.setFilter('category', e.target.value)} placeholder="All categories" options={VEHICLE_CATEGORIES} />
          </Field>
          <Field label="Status" htmlFor="mk-status">
            <Select id="mk-status" value={browse.filters.status || ''} onChange={(e) => browse.setFilter('status', e.target.value)} placeholder="Any status" options={STATUS_OPTIONS} />
          </Field>
          <Field label="Home state (exact name)" htmlFor="mk-state">
            <TextInput id="mk-state" value={browse.filters.state || ''} onChange={(e) => browse.setFilter('state', e.target.value)} placeholder="e.g. Maharashtra" />
          </Field>
          <div className="flex items-end pb-1">
            <Checkbox
              id="mk-mine"
              label="Only vehicles on my account"
              checked={Boolean(browse.filters.mine)}
              onChange={(e) => browse.setFilter('mine', e.target.checked ? '1' : '')}
            />
          </div>
        </div>

        {browse.loading ? (
          <Loading label="Loading vehicles…" />
        ) : browse.error ? (
          <ErrorState error={browse.error} onRetry={browse.reload} />
        ) : browse.rows.length === 0 ? (
          <EmptyState
            icon={Truck}
            title="No vehicle matches"
            message="Transporters list their vehicles from the fleet screen; widen the search or clear the filters to see the whole catalogue."
            action={
              hasWorkspace('transporter') ? (
                <LinkButton to="/transport/fleet" variant="secondary">
                  List a vehicle
                </LinkButton>
              ) : null
            }
          />
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {browse.rows.map((item) => {
                const isMine = user && item.owner_id === user.id
                const bookable = canBook && !isMine && item.status === 'available'
                return (
                  <div key={item.id} className="card flex flex-col gap-3 p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="flex items-center gap-1.5 font-semibold text-forest-900">
                          <Truck size={16} className="shrink-0 text-haul-500" aria-hidden="true" />
                          <span className="truncate">{item.name}</span>
                        </p>
                        <p className="mt-0.5 flex items-center gap-1 text-xs text-forest-500">
                          <MapPin size={12} aria-hidden="true" />
                          {item.home_location}
                          {item.home_state ? `, ${item.home_state}` : ''}
                        </p>
                      </div>
                      <StatusBadge status={item.status} />
                    </div>

                    <div className="text-sm text-forest-700">
                      <p className="text-lg font-bold text-forest-900">
                        {money(item.rate_per_km)} <span className="text-sm font-medium text-forest-500">/ km</span>
                      </p>
                      <p className="mt-0.5 text-xs text-forest-500">
                        + {money(item.base_per_trip)} fixed per trip · takes {num(item.capacity_tonnes)} t ·{' '}
                        {item.category?.replace(/_/g, ' ')}
                      </p>
                      <p className="mt-0.5 text-xs text-forest-500">{item.registration_no}</p>
                      {Number(item.open_requests) > 0 ? (
                        <Badge tone="warning" className="mt-1">
                          {num(item.open_requests, 0)} open trip request{Number(item.open_requests) === 1 ? '' : 's'}
                        </Badge>
                      ) : null}
                    </div>

                    {item.notes ? <p className="line-clamp-3 text-sm text-forest-600">{item.notes}</p> : null}

                    <div className="mt-auto flex items-center justify-between gap-2 border-t border-forest-100 pt-3">
                      <span className="truncate text-xs text-forest-500">Owner: {item.owner_username}</span>
                      {isMine ? (
                        <LinkButton to="/transport/fleet" variant="secondary">
                          Manage
                        </LinkButton>
                      ) : bookable ? (
                        <Button icon={CalendarPlus} onClick={() => setTarget(item)}>
                          Request this trip
                        </Button>
                      ) : (
                        <span className="text-xs font-medium text-forest-400">
                          {item.status === 'maintenance' ? 'Under maintenance' : 'Not bookable right now'}
                        </span>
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

      <TripRequestModal vehicle={target} onClose={() => setTarget(null)} />
    </div>
  )
}
