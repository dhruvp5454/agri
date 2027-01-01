import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeftRight, MapPin, MessageCircle, PackageSearch, ShoppingCart, Sprout, Star } from 'lucide-react'
import { deliveryAddresses, inquiries, listings, orders } from '../services'
import { useApi } from '../hooks/useApi'
import { useList } from '../hooks/useList'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { SearchBox } from '../layouts/AppLayout'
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
  StatusBadge,
  Tabs,
  TextArea,
  TextInput,
} from '../components/ui'
import { LISTING_STATUSES, QUANTITY_UNITS } from '../utils/constants'
import { dateOnly, errorMessage, fieldErrors, money, num } from '../utils/format'

const ORDERING_OPTIONS = [
  { value: '-created_at', label: 'Newest listings first' },
  { value: 'price_per_unit', label: 'Price: low to high' },
  { value: '-price_per_unit', label: 'Price: high to low' },
  { value: '-harvest_date', label: 'Harvest date (newest first)' },
]

const STATUS_TAB_OPTIONS = [
  { value: '', label: 'All statuses' },
  ...LISTING_STATUSES.filter((s) => s.value !== 'removed').map((s) => ({ ...s, label: s.label })),
]

function unitLabel(unit) {
  return QUANTITY_UNITS.find((u) => u.value === unit)?.label ?? unit
}

function PlaceOrderModal({ listing, onClose, onPlaced, addresses = [], addressesLoading = false }) {
  const toast = useToast()
  const [form, setForm] = useState({ quantity: '', buyer_message: '', delivery_address: '' })
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setForm({ quantity: '', buyer_message: '', delivery_address: '' })
    setError(null)
    setClientErrors({})
  }, [listing?.id])

  if (!listing) return null

  const errors = { ...clientErrors, ...fieldErrors(error) }
  const available = Number(listing.available_quantity ?? listing.quantity ?? 0)

  async function submit(event) {
    event.preventDefault()
    const qty = Number(form.quantity)
    const client = {}
    if (!form.quantity || Number.isNaN(qty) || qty <= 0) client.quantity = 'Enter a quantity greater than 0.'
    else if (qty > available) client.quantity = `Only ${num(available)} ${listing.unit} are still available.`
    setClientErrors(client)
    if (Object.keys(client).length > 0) return
    setBusy(true)
    setError(null)
    try {
      await orders.create({
        listing: listing.id,
        quantity: qty,
        buyer_message: form.buyer_message,
        delivery_address: form.delivery_address ? Number(form.delivery_address) : null,
      })
      toast.success(`Order request sent to ${listing.seller_username}. Track it under Orders → Placed.`)
      onPlaced()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={Boolean(listing)} onClose={onClose} title={`Order ${listing.crop_name}`} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <div className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
          {num(listing.quantity)} {listing.unit} listed at {money(listing.price_per_unit)}/{listing.unit} ·{' '}
          <strong>{num(available)} {listing.unit}</strong> still available · sold by{' '}
          <span className="font-semibold">{listing.seller_username}</span>
        </div>
        <Field
          label={`Quantity (${unitLabel(listing.unit)})`}
          htmlFor="order-quantity"
          error={errors.quantity}
          required
          hint={`Max ${num(available)} ${listing.unit} currently available. The seller confirms stock at their own risk of oversubscription.`}
        >
          <TextInput
            id="order-quantity"
            type="number"
            min="0.01"
            step="0.01"
            inputMode="decimal"
            value={form.quantity}
            onChange={(e) => setForm((f) => ({ ...f, quantity: e.target.value }))}
            error={errors.quantity}
            required
          />
        </Field>
        <Field
          label="Delivery address"
          htmlFor="order-address"
          error={errors.delivery_address}
          hint="Optional at this stage. The seller needs a drop-off point before dispatch; the order keeps a snapshot if you edit the address later."
        >
          <Select
            id="order-address"
            value={form.delivery_address}
            disabled={addressesLoading}
            options={addresses.map((address) => ({
              value: String(address.id),
              label: `${address.label || 'Address'} — ${address.city}${address.is_default ? ' (default)' : ''}`,
            }))}
            placeholder={
              addressesLoading
                ? 'Loading saved addresses…'
                : addresses.length
                  ? 'No saved address — arrange with the seller'
                  : 'No saved address yet'
            }
            onChange={(e) => setForm((f) => ({ ...f, delivery_address: e.target.value }))}
          />
        </Field>
        <p className="-mt-2 text-xs text-forest-500">
          <Link to="/addresses" className="link">Manage delivery addresses</Link>
        </p>
        <Field label="Message to the seller" htmlFor="order-message" error={errors.buyer_message}>
          <TextArea
            id="order-message"
            rows={3}
            value={form.buyer_message}
            onChange={(e) => setForm((f) => ({ ...f, buyer_message: e.target.value }))}
            placeholder="Delivery expectations, packaging, timing…"
          />
        </Field>
        <p className="text-xs text-forest-500">
          This sends a booking request only — no payment is processed by AgriSathi. You and the seller
          settle price, delivery and payment directly.
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy} icon={ShoppingCart}>
            Send order request
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function AskQuestionModal({ listing, onClose }) {
  const toast = useToast()
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    setMessage('')
    setError(null)
  }, [listing?.id])

  if (!listing) return null
  const errors = fieldErrors(error)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await inquiries.create({ listing: listing.id, message })
      toast.success(`Question sent to ${listing.seller_username}. The reply appears under Product Questions.`)
      onClose()
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open onClose={onClose} title={`Ask about ${listing.crop_name}`} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <p className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
          The question goes only to <span className="font-semibold">{listing.seller_username}</span> and the
          AgriSathi team. It is not published publicly.
        </p>
        <Field label="Your question" htmlFor="inquiry-message" error={errors.message} required>
          <TextArea
            id="inquiry-message"
            rows={4}
            required
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Ask about grade, packaging, minimum quantity or delivery…"
            error={errors.message}
          />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy} icon={MessageCircle}>Send question</Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Marketplace() {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const [orderTarget, setOrderTarget] = useState(null)
  const [askTarget, setAskTarget] = useState(null)
  const canBuy = hasWorkspace('buyer')
  const addressRes = useApi(() => deliveryAddresses.list({ page_size: 100 }), [], { skip: !canBuy })
  const addresses = addressRes.data?.results ?? []

  const list = useList(
    ({ page, page_size, search, ...f }) =>
      listings.list({
        page,
        page_size,
        search: search || undefined,
        crop: f.crop || undefined,
        state: f.state || undefined,
        location: f.location || undefined,
        status: f.status || undefined,
        ordering: f.ordering || '-created_at',
      }),
    { pageSize: 12 },
  )

  function startOrder(listing) {
    if (!user) {
      toast.info('Please sign in to place an order request.')
      return
    }
    setOrderTarget(listing)
  }

  return (
    <div>
      <PageHeader
        title="Marketplace"
        description="Produce listed by farmers across the network. Public browse; place an order request on any listing that is not your own."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Marketplace' }]}
        actions={
          <>
            <LinkButton to="/my-listings" variant="secondary" icon={ArrowLeftRight}>
              My listings
            </LinkButton>
            <LinkButton to="/orders" variant="secondary" icon={ShoppingCart}>
              My orders
            </LinkButton>
            <LinkButton to="/inquiries" variant="secondary" icon={MessageCircle}>
              Product questions
            </LinkButton>
          </>
        }
      />

      <Card
        title="Fresh produce listings"
        subtitle="Search covers crop, variety, description and location."
        action={<SearchBox value={list.search} onChange={list.setSearch} placeholder="Search crop or location…" className="w-64" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Crop (exact name)" htmlFor="mk-crop">
            <TextInput id="mk-crop" value={list.filters.crop || ''} onChange={(e) => list.setFilter('crop', e.target.value)} placeholder="e.g. Tomato" />
          </Field>
          <Field label="Location (partial)" htmlFor="mk-location">
            <TextInput id="mk-location" value={list.filters.location || ''} onChange={(e) => list.setFilter('location', e.target.value)} placeholder="e.g. Nashik" />
          </Field>
          <Field label="State (exact name)" htmlFor="mk-state">
            <TextInput id="mk-state" value={list.filters.state || ''} onChange={(e) => list.setFilter('state', e.target.value)} placeholder="e.g. Maharashtra" />
          </Field>
          <Field label="Sort by" htmlFor="mk-order">
            <Select id="mk-order" value={list.filters.ordering || '-created_at'} onChange={(e) => list.setFilter('ordering', e.target.value)} options={ORDERING_OPTIONS} />
          </Field>
        </div>

        <Tabs
          tabs={STATUS_TAB_OPTIONS.map((t) => ({ value: t.value || 'all', label: t.label }))}
          active={list.filters.status || 'all'}
          onChange={(v) => list.setFilter('status', v === 'all' ? '' : v)}
        />

        {list.loading ? (
          <Loading label="Loading listings…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : list.rows.length === 0 ? (
          <EmptyState
            icon={PackageSearch}
            title="No listings match"
            message="No produce matches these filters yet. Clear the filters, or list your own harvest on My Listings."
            action={
              <LinkButton to="/my-listings">List your produce</LinkButton>
            }
          />
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.rows.map((listing) => {
                const mine = user && listing.seller_id === user.id
                const available = Number(listing.available_quantity ?? 0)
                const orderable = !mine && listing.status === 'available' && available > 0
                return (
                  <div key={listing.id} className="card flex flex-col gap-3 p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="flex items-center gap-1.5 font-semibold text-forest-900">
                          <Sprout size={16} className="shrink-0 text-forest-500" aria-hidden="true" />
                          <span className="truncate">
                            {listing.crop_name}
                            {listing.variety ? <span className="text-forest-500"> · {listing.variety}</span> : null}
                          </span>
                        </p>
                        <p className="mt-0.5 flex items-center gap-1 text-xs text-forest-500">
                          <MapPin size={12} aria-hidden="true" />
                          {listing.location}
                          {listing.state ? `, ${listing.state}` : ''}
                        </p>
                      </div>
                      <StatusBadge status={listing.status} />
                    </div>

                    <div className="text-sm text-forest-700">
                      <p className="text-lg font-bold text-forest-900">
                        {money(listing.price_per_unit)} <span className="text-sm font-medium text-forest-500">/ {listing.unit}</span>
                      </p>
                      <p className="mt-0.5 text-xs text-forest-500">
                        {num(listing.quantity)} {listing.unit} listed · {num(available)} {listing.unit} still available
                      </p>
                      {listing.harvest_date ? <p className="mt-0.5 text-xs text-forest-500">Harvest: {dateOnly(listing.harvest_date)}</p> : null}
                      {listing.review_count > 0 ? (
                        <p className="mt-1 flex items-center gap-1 text-xs text-forest-500">
                          <Star size={12} className="text-harvest-500" fill="currentColor" aria-hidden="true" />
                          {listing.rating_average} · {listing.review_count}{' '}
                          {listing.review_count === 1 ? 'review' : 'reviews'}
                        </p>
                      ) : null}
                    </div>

                    {listing.description ? (
                      <p className="line-clamp-3 text-sm text-forest-600">{listing.description}</p>
                    ) : null}

                    <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-forest-100 pt-3">
                      <span className="truncate text-xs text-forest-500">Seller: {listing.seller_username}</span>
                      {mine ? (
                        <Badge tone="info">Your listing</Badge>
                      ) : canBuy ? (
                        <span className="inline-flex flex-wrap items-center justify-end gap-1.5">
                          <Button
                            variant="ghost"
                            icon={MessageCircle}
                            onClick={() => setAskTarget(listing)}
                            disabled={listing.status !== 'available'}
                          >
                            Ask
                          </Button>
                          {orderable ? (
                            <Button icon={ShoppingCart} onClick={() => startOrder(listing)}>
                              Place interest
                            </Button>
                          ) : (
                            <span className="text-xs font-medium text-forest-400">
                              {listing.status === 'sold_out' ? 'Sold out' : 'Not open to orders'}
                            </span>
                          )}
                        </span>
                      ) : (
                        <span className="text-xs font-medium text-forest-400">
                          {listing.status === 'sold_out' ? 'Sold out' : 'Buyer workspace required to order'}
                        </span>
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

      <PlaceOrderModal
        listing={orderTarget}
        addresses={addresses}
        addressesLoading={addressRes.loading}
        onClose={() => setOrderTarget(null)}
        onPlaced={() => {
          setOrderTarget(null)
          list.reload()
        }}
      />
      <AskQuestionModal listing={askTarget} onClose={() => setAskTarget(null)} />
    </div>
  )
}
