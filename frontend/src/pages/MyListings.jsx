import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeftRight, Edit3, Package, Plus, ShoppingCart, Trash2 } from 'lucide-react'
import { farms, listings } from '../services'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  LinkButton,
  Loading,
  Modal,
  PageHeader,
  Select,
  StatCard,
  StatusBadge,
  Table,
  TextArea,
  TextInput,
} from '../components/ui'
import { LISTING_STATUSES, QUANTITY_UNITS } from '../utils/constants'
import { dateOnly, errorMessage, fieldErrors, money, num, toDateInputValue } from '../utils/format'

const EMPTY_FORM = {
  crop_name: '',
  variety: '',
  description: '',
  quantity: '',
  unit: 'quintal',
  price_per_unit: '',
  harvest_date: '',
  location: '',
  state: '',
  status: 'available',
  farm: '',
}

function ListingFormModal({ open, listing, farmOptions, onClose, onSaved }) {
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
      listing
        ? {
            crop_name: listing.crop_name ?? '',
            variety: listing.variety ?? '',
            description: listing.description ?? '',
            quantity: listing.quantity != null ? String(listing.quantity) : '',
            unit: listing.unit ?? 'quintal',
            price_per_unit: listing.price_per_unit != null ? String(listing.price_per_unit) : '',
            harvest_date: toDateInputValue(listing.harvest_date),
            location: listing.location ?? '',
            state: listing.state ?? '',
            status: listing.status ?? 'available',
            farm: listing.farm != null ? String(listing.farm) : '',
          }
        : EMPTY_FORM,
    )
  }, [open, listing])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.crop_name.trim()) client.crop_name = 'Crop name is required.'
    if (!form.location.trim()) client.location = 'Location is required.'
    if (!form.state.trim()) client.state = 'State is required.'
    const qty = Number(form.quantity)
    if (!form.quantity || Number.isNaN(qty) || qty <= 0) client.quantity = 'Quantity must be greater than 0.'
    const price = Number(form.price_per_unit)
    if (!form.price_per_unit || Number.isNaN(price) || price <= 0) client.price_per_unit = 'Price per unit must be greater than 0.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        crop_name: form.crop_name.trim(),
        variety: form.variety,
        description: form.description,
        quantity: qty,
        unit: form.unit,
        price_per_unit: price,
        location: form.location.trim(),
        state: form.state.trim(),
        status: form.status,
      }
      if (form.harvest_date) payload.harvest_date = form.harvest_date
      if (form.farm) payload.farm = Number(form.farm)
      if (listing) await listings.update(listing.id, payload)
      else await listings.create(payload)
      toast.success(listing ? 'Listing updated.' : 'Listing published to the marketplace.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={listing ? `Edit ${listing.crop_name}` : 'List your produce'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Crop name" htmlFor="crop_name" error={errors.crop_name} required>
          <TextInput id="crop_name" value={form.crop_name} onChange={update('crop_name')} error={errors.crop_name} required />
        </Field>
        <Field label="Variety" htmlFor="variety" error={errors.variety} hint="Optional, e.g. GW-366">
          <TextInput id="variety" value={form.variety} onChange={update('variety')} />
        </Field>
        <Field label="Quantity" htmlFor="quantity" error={errors.quantity} required>
          <TextInput id="quantity" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.quantity} onChange={update('quantity')} error={errors.quantity} required />
        </Field>
        <Field label="Unit" htmlFor="unit" error={errors.unit}>
          <Select id="unit" value={form.unit} options={QUANTITY_UNITS} onChange={update('unit')} />
        </Field>
        <Field label="Price per unit (₹)" htmlFor="price_per_unit" error={errors.price_per_unit} required>
          <TextInput id="price_per_unit" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.price_per_unit} onChange={update('price_per_unit')} error={errors.price_per_unit} required />
        </Field>
        <Field label="Harvest date" htmlFor="harvest_date" error={errors.harvest_date}>
          <TextInput id="harvest_date" type="date" value={form.harvest_date} onChange={update('harvest_date')} />
        </Field>
        <Field label="Location" htmlFor="location" error={errors.location} required hint="Village / market yard buyers would pick up from.">
          <TextInput id="location" value={form.location} onChange={update('location')} error={errors.location} required />
        </Field>
        <Field label="State" htmlFor="state" error={errors.state} required>
          <TextInput id="state" value={form.state} onChange={update('state')} error={errors.state} required />
        </Field>
        <Field label="Status" htmlFor="status" error={errors.status} hint="‘Removed’ is final — a removed listing can never be relisted. Mark ‘Sold out’ instead if you may list again.">
          <Select id="status" value={form.status} options={LISTING_STATUSES} onChange={update('status')} error={errors.status} />
        </Field>
        <Field label="Linked farm" htmlFor="farm" error={errors.farm} hint="Optional — links the listing to one of your farms.">
          <Select
            id="farm"
            value={form.farm}
            onChange={update('farm')}
            placeholder="Not linked"
            options={(farmOptions || []).map((f) => ({ value: String(f.id), label: f.name }))}
          />
        </Field>
        <Field label="Description" htmlFor="description" error={errors.description} className="sm:col-span-2">
          <TextArea id="description" rows={3} value={form.description} onChange={update('description')} placeholder="Grade, moisture, packaging, delivery terms…" />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            {listing ? 'Save changes' : 'Publish listing'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function MyListings() {
  const toast = useToast()
  const { user } = useAuth()
  const [modal, setModal] = useState({ open: false, listing: null })
  const [statusFilter, setStatusFilter] = useState('')
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  // Backend has no "mine" filter on listings — fetch and keep rows whose seller_id is us.
  const listRes = useApi(() => listings.list({ page_size: 100 }), [])

  const mine = useMemo(
    () => (listRes.data?.results ?? []).filter((l) => user && l.seller_id === user.id),
    [listRes.data, user],
  )
  const rows = statusFilter ? mine.filter((l) => l.status === statusFilter) : mine

  const stats = useMemo(() => {
    const openOrders = mine.filter((l) => l.status === 'available' || l.status === 'partially_sold').length
    const soldOut = mine.filter((l) => l.status === 'sold_out').length
    return { total: mine.length, openOrders, soldOut }
  }, [mine])

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await listings.remove(deleting.id)
      toast.success(`Listing for ${deleting.crop_name} deleted.`)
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
        title="My Listings"
        description="Every produce listing you have published on the marketplace — create, update status, or remove."
        breadcrumbs={[{ label: 'Marketplace', to: '/marketplace' }, { label: 'My Listings' }]}
        actions={
          <>
            <LinkButton to="/orders" variant="secondary" icon={ShoppingCart}>
              Orders
            </LinkButton>
            <Button icon={Plus} onClick={() => setModal({ open: true, listing: null })}>
              New listing
            </Button>
          </>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard label="My listings" value={listRes.loading ? '…' : stats.total} icon={Package} />
        <StatCard label="Open to orders" value={listRes.loading ? '…' : stats.openOrders} icon={ShoppingCart} tone="harvest" />
        <StatCard label="Sold out" value={listRes.loading ? '…' : stats.soldOut} icon={ArrowLeftRight} tone="earth" />
      </div>

      <Card
        title="Your produce listings"
        action={
          <div className="w-48">
            <Select
              aria-label="Filter listings by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              placeholder="All statuses"
              options={LISTING_STATUSES}
            />
          </div>
        }
      >
        {listRes.loading ? (
          <Loading label="Loading your listings…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : mine.length === 0 ? (
          <EmptyState
            icon={Package}
            title="You have no listings yet"
            message="List your harvest with a quantity, unit and price per unit. Buyers browse the public marketplace and send you order requests."
            action={<Button icon={Plus} onClick={() => setModal({ open: true, listing: null })}>Create your first listing</Button>}
          />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Package}
            title="No listings with this status"
            message="Nothing matches the selected status filter. Switch filters to see your other listings."
            action={<Button variant="secondary" onClick={() => setStatusFilter('')}>Clear status filter</Button>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'crop_name',
                header: 'Listing',
                render: (l) => (
                  <div>
                    <p className="font-semibold text-forest-900">
                      {l.crop_name}
                      {l.variety ? <span className="text-forest-500"> · {l.variety}</span> : null}
                    </p>
                    <p className="text-xs text-forest-500">
                      {l.location}
                      {l.state ? `, ${l.state}` : ''}
                    </p>
                  </div>
                ),
              },
              {
                key: 'quantity',
                header: 'Quantity',
                align: 'right',
                render: (l) => (
                  <div>
                    <p>
                      {num(l.quantity)} {l.unit}
                    </p>
                    <p className="text-xs text-forest-500">{num(l.available_quantity)} {l.unit} available</p>
                  </div>
                ),
              },
              {
                key: 'price_per_unit',
                header: 'Price',
                align: 'right',
                render: (l) => `${money(l.price_per_unit)}/${l.unit}`,
              },
              { key: 'harvest_date', header: 'Harvest', render: (l) => dateOnly(l.harvest_date) },
              {
                key: 'status',
                header: 'Status',
                render: (l) => (
                  <span className="inline-flex items-center gap-1.5">
                    <StatusBadge status={l.status} />
                    {l.status === 'removed' ? <Badge tone="danger">Final</Badge> : null}
                  </span>
                ),
              },
              {
                key: 'orders',
                header: 'Orders',
                render: (l) => (
                  <Link to={`/orders?listing=${l.id}`} className="link text-sm">
                    View orders
                  </Link>
                ),
              },
            ]}
            rows={rows}
            actions={(l) => (
              <span className="inline-flex gap-1">
                <button
                  type="button"
                  onClick={() => setModal({ open: true, listing: l })}
                  aria-label={`Edit ${l.crop_name} listing`}
                  className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700"
                >
                  <Edit3 size={16} />
                </button>
                <button
                  type="button"
                  onClick={() => setDeleting(l)}
                  aria-label={`Delete ${l.crop_name} listing`}
                  className="rounded-lg p-2 text-red-500 hover:bg-red-50"
                >
                  <Trash2 size={16} />
                </button>
              </span>
            )}
          />
        )}
      </Card>

      <ListingFormModal
        open={modal.open}
        listing={modal.listing}
        farmOptions={farmsRes.data?.results ?? []}
        onClose={() => setModal({ open: false, listing: null })}
        onSaved={() => {
          setModal({ open: false, listing: null })
          listRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete ${deleting?.crop_name || 'listing'}?`}
        message="Buyers can no longer find or order this listing. Existing order records are kept for history. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
