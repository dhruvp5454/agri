import { useEffect, useMemo, useState } from 'react'
import { Building2, CalendarDays, MapPin, Package, Snowflake, Store, Warehouse } from 'lucide-react'
import { facilities, storageBookings } from '../../services'
import { useList } from '../../hooks/useList'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { SearchBox } from '../../layouts/AppLayout'
import {
  Badge,
  Button,
  Card,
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

/** StorageFacility.FacilityType — the values the `facility_type` filter accepts. */
const FACILITY_TYPES = [
  { value: 'ambient', label: 'Ambient' },
  { value: 'cold', label: 'Cold storage' },
  { value: 'hermetic', label: 'Hermetic' },
  { value: 'grain_silo', label: 'Grain silo' },
  { value: 'other', label: 'Other' },
]

/** `status` accepts exactly these two; `min_free_tonnes` accepts any number. */
const STATUSES = [
  { value: 'available', label: 'Available' },
  { value: 'maintenance', label: 'Under maintenance' },
]

const typeLabel = (value) => FACILITY_TYPES.find((t) => t.value === value)?.label || value || '—'

/** StorageBooking.quantity_tonnes is DecimalField(max_digits=7, decimal_places=2). */
const MAX_QUOTE = 99999.99

/** `?min_free_tonnes=` is read with Decimal(); a non-number is a 400 from the API. */
const FREE_PARAM = /^\d{1,6}(\.\d{1,2})?$/

function BookStorageModal({ facility, onClose, onBooked }) {
  const toast = useToast()
  const { hasWorkspace } = useAuth()
  const [form, setForm] = useState({ commodity: '', quantity_tonnes: '', deposit_date: '', expected_release_date: '', message: '' })
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setForm({ commodity: '', quantity_tonnes: '', deposit_date: '', expected_release_date: '', message: '' })
    setError(null)
    setClientErrors({})
  }, [facility?.id])

  if (!facility) return null

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const serverErrors = fieldErrors(error)
  const errors = { ...clientErrors, ...serverErrors }
  const today = toDateInputValue(new Date())
  const quantity = Number(form.quantity_tonnes)
  const free = Number(facility.free_tonnes)

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.commodity.trim()) client.commodity = 'Say what you want to store.'
    else if (form.commodity.trim().length > 100) client.commodity = 'Keep the commodity under 100 characters.'
    if (form.quantity_tonnes === '' || Number.isNaN(quantity) || quantity < 0.01) {
      client.quantity_tonnes = 'Enter the load in tonnes, at least 0.01.'
    } else if (quantity > MAX_QUOTE) {
      client.quantity_tonnes = `A single deposit cannot exceed ${MAX_QUOTE} tonnes.`
    }
    if (!form.deposit_date) client.deposit_date = 'Deposit date is required.'
    else if (form.deposit_date < today) client.deposit_date = 'Deposit must be today or later.'
    if (form.expected_release_date && form.deposit_date && form.expected_release_date < form.deposit_date) {
      client.expected_release_date = 'Expected release cannot be before the deposit date.'
    }
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      // Charges and storage days are not sent: the server writes them at release time.
      const created = await storageBookings.create({
        facility: facility.id,
        commodity: form.commodity.trim(),
        quantity_tonnes: quantity,
        deposit_date: form.deposit_date,
        expected_release_date: form.expected_release_date || undefined,
        message: form.message,
      })
      toast.success(
        `Deposit request sent to ${created.facility_owner_username}. It waits as ${created.status_display} until the operator decides.`,
      )
      onBooked()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const tooBig = form.quantity_tonnes !== '' && !Number.isNaN(quantity) && quantity > free

  return (
    <Modal open onClose={onClose} title={`Book storage at ${facility.name}`} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <div className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
          {money(facility.rate_per_tonne_day)} per tonne-day · {typeLabel(facility.facility_type)} ·{' '}
          {facility.location}
          {facility.state ? `, ${facility.state}` : ''} · operated by{' '}
          <span className="font-semibold">{facility.owner_username}</span>
          <p className="mt-1 text-xs text-forest-500">
            {num(facility.free_tonnes)} t free of {num(facility.capacity_tonnes)} t rated capacity, counted from the
            deposits already approved or stored.
          </p>
          {serverErrors.facility ? (
            <p className="mt-1 text-xs font-semibold text-red-700" role="alert">
              {Array.isArray(serverErrors.facility) ? serverErrors.facility.join(' ') : String(serverErrors.facility)}
            </p>
          ) : null}
        </div>
        <Field label="Commodity" htmlFor="sb-commodity" error={errors.commodity} required hint="Free text, stored exactly as you write it.">
          <TextInput id="sb-commodity" value={form.commodity} onChange={update('commodity')} error={errors.commodity} required placeholder="e.g. Onion" />
        </Field>
        <Field
          label="Quantity (tonnes)"
          htmlFor="sb-quantity"
          error={errors.quantity_tonnes}
          required
          hint={
            tooBig
              ? `More than the ${num(facility.free_tonnes)} t this site reports free. The server refuses the request and gives its own figures.`
              : 'The space is only held once the operator approves; requests reserve nothing.'
          }
        >
          <TextInput id="sb-quantity" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.quantity_tonnes} onChange={update('quantity_tonnes')} error={errors.quantity_tonnes} required />
        </Field>
        <Field label="Deposit date" htmlFor="sb-deposit" error={errors.deposit_date} required>
          <TextInput id="sb-deposit" type="date" min={today} value={form.deposit_date} onChange={update('deposit_date')} error={errors.deposit_date} required />
        </Field>
        <Field label="Expected release date" htmlFor="sb-release" error={errors.expected_release_date} hint="Optional, and only an intention. The server counts storage days from the deposit date to the day the operator releases the load.">
          <TextInput id="sb-release" type="date" min={form.deposit_date || today} value={form.expected_release_date} onChange={update('expected_release_date')} error={errors.expected_release_date} />
        </Field>
        <Field label="Message to the operator" htmlFor="sb-message" error={errors.message}>
          <TextArea id="sb-message" rows={3} value={form.message} onChange={update('message')} placeholder="Bags or loose, loading access, handling needs…" />
        </Field>
        <p className="text-xs text-forest-500">
          A deposit needs the Farmer workspace on your account; the server refuses otherwise and the reason
          appears above. Nothing is charged now — the rate is applied by AgriSathi when the load is released,
          and payment is settled directly with the operator.
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            Send deposit request
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function StorageMarket() {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const [bookingTarget, setBookingTarget] = useState(null)

  // Every control below maps to a query parameter the facilities endpoint really reads:
  // search (name/location), state, facility_type, status, min_free_tonnes. Sorting is not
  // supported by the API, so the list stays newest-first.
  const list = useList(
    ({ page, page_size, search, ...f }) =>
      facilities.list({
        page,
        page_size,
        search: search || undefined,
        state: f.state || undefined,
        facility_type: f.facility_type || undefined,
        status: f.status || undefined,
        min_free_tonnes: f.minFree || undefined,
      }),
    { pageSize: 12 },
  )

  const [minFree, setMinFree] = useState('')
  const minFreeInvalid = minFree !== '' && !FREE_PARAM.test(minFree)

  function applyMinFree(value) {
    setMinFree(value)
    // Only a well-formed figure is sent: the API answers 400 for anything else.
    list.setFilter('minFree', value && FREE_PARAM.test(value) ? value : '')
  }

  const stats = useMemo(() => {
    const rows = list.rows
    // Raw sum of what the API reports, so a site whose capacity was cut below what is inside
    // shows its negative free figure instead of hiding it.
    const free = rows.reduce((sum, f) => sum + Number(f.free_tonnes || 0), 0)
    return {
      sites: rows.length,
      open: rows.filter((f) => f.status === 'available').length,
      cold: rows.filter((f) => f.facility_type === 'cold').length,
      free,
    }
  }, [list.rows])

  return (
    <div>
      <PageHeader
        title="Cold Storage & Godowns"
        description="Every storage site operators offer, with the space the API says is free. Send a deposit request and the operator approves, checks it in and releases it."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Cold Storage & Godowns' }]}
        actions={
          hasWorkspace('warehouse') ? (
            <LinkButton to="/storage/facilities" variant="secondary" icon={Building2}>
              Manage my sites
            </LinkButton>
          ) : null
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Sites on this page" value={list.loading ? '…' : stats.sites} icon={Warehouse} hint={`of ${list.count} matching in total`} />
        <StatCard label="Open for deposits" value={list.loading ? '…' : stats.open} icon={CalendarDays} tone="harvest" />
        <StatCard label="Cold storage sites" value={list.loading ? '…' : stats.cold} icon={Snowflake} />
        <StatCard
          label="Free tonnes on this page"
          value={list.loading ? '…' : num(stats.free)}
          icon={Package}
          tone="earth"
          hint="Sum of the free_tonnes the API reports for the sites listed here"
        />
      </div>

      <Card
        title="Storage sites"
        action={<SearchBox value={list.search} onChange={list.setSearch} placeholder="Search site name or location…" className="w-64" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="State (exact name)" htmlFor="sm-state">
            <TextInput id="sm-state" value={list.filters.state || ''} onChange={(e) => list.setFilter('state', e.target.value)} placeholder="e.g. Maharashtra" />
          </Field>
          <Field label="Facility type" htmlFor="sm-type">
            <Select id="sm-type" value={list.filters.facility_type || ''} onChange={(e) => list.setFilter('facility_type', e.target.value)} placeholder="All types" options={FACILITY_TYPES} />
          </Field>
          <Field label="Status" htmlFor="sm-status">
            <Select id="sm-status" value={list.filters.status || ''} onChange={(e) => list.setFilter('status', e.target.value)} placeholder="Any status" options={STATUSES} />
          </Field>
          <Field
            label="At least this many tonnes free"
            htmlFor="sm-free"
            error={minFreeInvalid ? 'Enter a number of tonnes, e.g. 10.' : undefined}
            hint="Checked against the deposits already inside, in the database."
          >
            <TextInput
              id="sm-free"
              value={minFree}
              onChange={(e) => applyMinFree(e.target.value)}
              error={minFreeInvalid ? 'Enter a number of tonnes, e.g. 10.' : undefined}
              inputMode="decimal"
              placeholder="e.g. 5"
            />
          </Field>
        </div>

        {list.loading ? (
          <Loading label="Loading storage sites…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : list.rows.length === 0 ? (
          <EmptyState
            icon={Store}
            title="No storage site matches"
            message="Try widening the state name or the free-tonnes figure, or clear the filters. If nobody has listed a site yet, that really is the market."
            action={
              hasWorkspace('warehouse') ? (
                <LinkButton to="/storage/facilities" variant="secondary">
                  List a site of your own
                </LinkButton>
              ) : undefined
            }
          />
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.rows.map((item) => {
                const isMine = user && item.owner_id === user.id
                const bookable = item.status === 'available'
                const free = Number(item.free_tonnes)
                return (
                  <div key={item.id} className="card flex flex-col gap-3 p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="flex items-center gap-1.5 font-semibold text-forest-900">
                          <Warehouse size={16} className="shrink-0 text-chill-600" aria-hidden="true" />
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
                        {money(item.rate_per_tonne_day)} <span className="text-sm font-medium text-forest-500">/ tonne-day</span>
                      </p>
                      <p className="mt-0.5 text-xs text-forest-500">
                        {typeLabel(item.facility_type)} · {num(item.capacity_tonnes)} t rated
                        {item.power_backup_hours != null ? ` · ${num(item.power_backup_hours, 1)} h backup` : ' · backup not measured'}
                      </p>
                      <p className="mt-2 flex flex-wrap items-center gap-1.5">
                        <Badge tone={free >= 0.01 ? 'success' : 'danger'}>{num(item.free_tonnes)} t free</Badge>
                        <Badge tone="neutral">{num(item.used_tonnes)} t in</Badge>
                        {isMine ? <Badge tone="info">Your site</Badge> : null}
                      </p>
                      {item.certification ? (
                        <p className="mt-1.5 text-xs text-forest-500">
                          Declared licence: {item.certification}{' '}
                          <span className="text-forest-400">(not verified by AgriSathi)</span>
                        </p>
                      ) : null}
                    </div>

                    {item.description ? <p className="line-clamp-3 text-sm text-forest-600">{item.description}</p> : null}

                    <div className="mt-auto flex items-center justify-between gap-2 border-t border-forest-100 pt-3">
                      <span className="truncate text-xs text-forest-500">Operator: {item.owner_username}</span>
                      {bookable ? (
                        <Button
                          icon={Package}
                          onClick={() => {
                            if (!user) {
                              toast.info('Please sign in to request a deposit.')
                              return
                            }
                            setBookingTarget(item)
                          }}
                        >
                          Book storage
                        </Button>
                      ) : (
                        <span className="text-xs font-medium text-forest-400">Closed for deposits</span>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
            <Pagination page={list.page} next={list.next} previous={list.previous} onPage={list.setPage} count={list.count} />
          </>
        )}
      </Card>

      <p className="mt-4 rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        Free tonnes is what the database reports: rated capacity minus the deposits whose status is approved
        or stored at that site. A request you send reserves nothing until the operator approves it, and
        approval fails when the space has gone in the meantime. AgriSathi does not weigh loads, does not
        read temperature sensors and does not take payment — the figures below each site are what operators
        typed, and the charge is computed by the server only when a load is released.
      </p>

      <BookStorageModal
        facility={bookingTarget}
        onClose={() => setBookingTarget(null)}
        onBooked={() => {
          setBookingTarget(null)
          list.reload()
        }}
      />
    </div>
  )
}
