import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CheckCircle2, ShoppingBag, ShoppingCart, Star, Store, XCircle, Ban } from 'lucide-react'
import { listingReviews, orders } from '../services'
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
  Tabs,
  TextArea,
} from '../components/ui'
import { ORDER_STATUSES } from '../utils/constants'
import { dateTime, errorMessage, fieldErrors, money, num } from '../utils/format'

const TABS = [
  { value: 'received', label: 'Received (as seller)' },
  { value: 'placed', label: 'Placed (as buyer)' },
]

const ACTION_LABELS = {
  accept: 'Order accepted — the buyer has been notified.',
  reject: 'Order rejected.',
  complete: 'Order marked completed.',
  cancel: 'Order cancelled.',
}

export default function Orders() {
  const toast = useToast()
  const { user } = useAuth()
  const [searchParams] = useSearchParams()
  const listingParam = searchParams.get('listing') ? Number(searchParams.get('listing')) : null

  const [tab, setTab] = useState('received')
  const [statusFilter, setStatusFilter] = useState('')
  const [busyKey, setBusyKey] = useState(null)
  const [confirm, setConfirm] = useState(null) // { order, action, title, message }
  const [reviewTarget, setReviewTarget] = useState(null)
  const [reviewForm, setReviewForm] = useState({ rating: 5, comment: '' })
  const [reviewError, setReviewError] = useState(null)
  const [reviewBusy, setReviewBusy] = useState(false)

  // Backend returns orders where the user is buyer OR seller; role split is done here.
  const listRes = useApi(() => orders.list({ page_size: 100 }), [])
  const reviewsRes = useApi(() => listingReviews.list({ mine: 1, page_size: 100 }), [])
  const reviewedOrders = useMemo(
    () => new Set((reviewsRes.data?.results ?? []).map((review) => review.order)),
    [reviewsRes.data],
  )

  const allRows = useMemo(() => {
    let rows = listRes.data?.results ?? []
    if (listingParam) rows = rows.filter((o) => o.listing === listingParam)
    return rows
  }, [listRes.data, listingParam])

  const asSeller = useMemo(() => allRows.filter((o) => user && o.seller_username === user.username), [allRows, user])
  const asBuyer = useMemo(() => allRows.filter((o) => user && o.buyer_username === user.username), [allRows, user])

  const tabRows = tab === 'received' ? asSeller : asBuyer
  const rows = statusFilter ? tabRows.filter((o) => o.status === statusFilter) : tabRows

  const stats = useMemo(() => {
    const pending = tabRows.filter((o) => o.status === 'pending').length
    const accepted = tabRows.filter((o) => o.status === 'accepted').length
    const completed = tabRows.filter((o) => o.status === 'completed').length
    const inProgressValue = tabRows
      .filter((o) => o.status === 'pending' || o.status === 'accepted')
      .reduce((sum, o) => sum + Number(o.total || 0), 0)
    return { pending, accepted, completed, inProgressValue, total: tabRows.length }
  }, [tabRows])

  const paymentNote = allRows[0]?.payment_note || 'Order record only - no payment is processed by AgriSathi.'

  async function runAction(order, action) {
    setBusyKey(`${order.id}:${action}`)
    try {
      await orders[action](order.id)
      toast.success(ACTION_LABELS[action])
      listRes.reload()
    } catch (err) {
      toast.error(errorMessage(err, `Could not ${action} this order.`))
    } finally {
      setBusyKey(null)
    }
  }

  function askConfirm(order, action) {
    setConfirm({
      order,
      action,
      title: action === 'reject' ? `Reject order from ${order.buyer_username}?` : `Cancel order for ${order.listing_crop}?`,
      message:
        action === 'reject'
          ? 'The buyer will be notified that you rejected this order. This cannot be undone.'
          : 'The seller will be notified that you cancelled. This cannot be undone.',
    })
  }

  function startReview(order) {
    setReviewTarget(order)
    setReviewForm({ rating: 5, comment: '' })
    setReviewError(null)
  }

  async function submitReview(event) {
    event.preventDefault()
    setReviewBusy(true)
    setReviewError(null)
    try {
      await listingReviews.create({
        order: reviewTarget.id,
        rating: Number(reviewForm.rating),
        comment: reviewForm.comment,
      })
      toast.success('Review published. The seller has been notified.')
      setReviewTarget(null)
      reviewsRes.reload()
    } catch (err) {
      setReviewError(err)
    } finally {
      setReviewBusy(false)
    }
  }

  const reviewErrors = fieldErrors(reviewError)

  async function runConfirmed() {
    setBusyKey(`${confirm.order.id}:${confirm.action}`)
    try {
      await orders[confirm.action](confirm.order.id)
      toast.success(ACTION_LABELS[confirm.action])
      setConfirm(null)
      listRes.reload()
    } catch (err) {
      toast.error(errorMessage(err, 'Status change failed.'))
    } finally {
      setBusyKey(null)
    }
  }

  return (
    <div>
      <PageHeader
        title="Orders"
        description="Buy and sell requests matched through marketplace listings. The seller accepts, rejects and completes; the buyer can cancel while pending."
        breadcrumbs={[{ label: 'Marketplace', to: '/marketplace' }, { label: 'Orders' }]}
        actions={
          <LinkButton to="/marketplace" variant="secondary" icon={Store}>
            Browse marketplace
          </LinkButton>
        }
      />

      <div className="mb-4 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700">
        <Badge tone="warning">No payments here</Badge>
        <span className="ml-2">{paymentNote} Settle price, delivery and payment directly with the counterparty.</span>
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label={tab === 'received' ? 'Orders received' : 'Orders placed'} value={listRes.loading ? '…' : stats.total} icon={ShoppingBag} />
        <StatCard label="Pending" value={listRes.loading ? '…' : stats.pending} icon={ShoppingCart} tone="harvest" />
        <StatCard label="Accepted" value={listRes.loading ? '…' : stats.accepted} icon={CheckCircle2} />
        <StatCard label="Pending + accepted value" value={listRes.loading ? '…' : money(stats.inProgressValue, { compact: true })} icon={ShoppingBag} tone="earth" hint="Deal value only — not collected by AgriSathi." />
      </div>

      <Card title="Order records">
        <Tabs tabs={TABS} active={tab} onChange={setTab} />

        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Status" htmlFor="order-status-filter">
            <Select id="order-status-filter" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} placeholder="All statuses" options={ORDER_STATUSES} />
          </Field>
          {listingParam ? (
            <p className="self-end text-xs text-forest-500 pb-1">Filtered to listing #{listingParam}. Clear the ?listing= URL parameter to see all orders.</p>
          ) : null}
        </div>

        {listRes.loading ? (
          <Loading label="Loading orders…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : tabRows.length === 0 ? (
          <EmptyState
            icon={ShoppingBag}
            title={tab === 'received' ? 'No orders received yet' : 'You have not placed any orders'}
            message={
              tab === 'received'
                ? 'When a buyer sends an interest on one of your marketplace listings, it appears here for you to accept or reject.'
                : 'Browse the marketplace and place an order request on a listing you want to buy.'
            }
            action={<LinkButton to="/marketplace" variant="secondary">Browse marketplace</LinkButton>}
          />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={ShoppingBag}
            title="No orders with this status"
            message="Nothing matches the selected status filter in this tab."
            action={<Button variant="secondary" onClick={() => setStatusFilter('')}>Clear status filter</Button>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'produce',
                header: 'Produce',
                render: (o) => (
                  <div>
                    <p className="font-semibold text-forest-900">{o.listing_crop}</p>
                    <p className="text-xs text-forest-500">
                      {num(o.quantity)} {o.listing_unit} @ {money(o.agreed_unit_price)}/{o.listing_unit}
                    </p>
                  </div>
                ),
              },
              {
                key: 'counterparty',
                header: tab === 'received' ? 'Buyer' : 'Seller',
                render: (o) => (tab === 'received' ? o.buyer_username : o.seller_username),
              },
              { key: 'total', header: 'Total', align: 'right', render: (o) => money(o.total) },
              { key: 'status', header: 'Status', render: (o) => <StatusBadge status={o.status} /> },
              {
                key: 'buyer_message',
                header: 'Message',
                render: (o) => (o.buyer_message ? <span className="line-clamp-2 max-w-xs text-sm text-forest-600">{o.buyer_message}</span> : <span className="text-sm text-forest-400">—</span>),
              },
              {
                key: 'delivery',
                header: 'Delivery',
                render: (o) =>
                  o.delivery_address_text ? (
                    <div className="max-w-xs">
                      <p className="text-sm font-medium text-forest-800">
                        {o.delivery_name || o.delivery_address_label || 'Saved address'}
                      </p>
                      <p className="line-clamp-2 text-xs text-forest-500">{o.delivery_address_text}</p>
                      {o.delivery_phone && <p className="text-xs text-forest-400">{o.delivery_phone}</p>}
                    </div>
                  ) : (
                    <span className="text-sm text-forest-400">Not set</span>
                  ),
              },
              { key: 'created_at', header: 'Placed', render: (o) => dateTime(o.created_at) },
              { key: 'updated_at', header: 'Last change', render: (o) => dateTime(o.updated_at) },
            ]}
            rows={rows}
            actions={(o) => {
              const busy = (action) => busyKey === `${o.id}:${action}`
              if (tab === 'received') {
                return (
                  <span className="inline-flex flex-wrap justify-end gap-1.5">
                    {o.status === 'pending' ? (
                      <>
                        <Button variant="secondary" icon={CheckCircle2} loading={busy('accept')} disabled={Boolean(busyKey) && !busy('accept')} onClick={() => runAction(o, 'accept')}>
                          Accept
                        </Button>
                        <Button variant="danger" icon={XCircle} loading={busy('reject')} disabled={Boolean(busyKey) && !busy('reject')} onClick={() => askConfirm(o, 'reject')}>
                          Reject
                        </Button>
                      </>
                    ) : null}
                    {o.status === 'accepted' ? (
                      <Button icon={CheckCircle2} loading={busy('complete')} disabled={Boolean(busyKey) && !busy('complete')} onClick={() => runAction(o, 'complete')}>
                        Complete
                      </Button>
                    ) : null}
                  </span>
                )
              }
              if (o.status === 'pending') {
                return (
                  <span className="inline-flex justify-end">
                    <Button variant="danger" icon={Ban} loading={busy('cancel')} disabled={Boolean(busyKey) && !busy('cancel')} onClick={() => askConfirm(o, 'cancel')}>
                      Cancel
                    </Button>
                  </span>
                )
              }
              if (o.status === 'completed') {
                return reviewedOrders.has(o.id) ? (
                  <Badge tone="success">Reviewed</Badge>
                ) : (
                  <span className="inline-flex justify-end">
                    <Button variant="secondary" icon={Star} onClick={() => startReview(o)}>
                      Review
                    </Button>
                  </span>
                )
              }
              return null
            }}
          />
        )}
      </Card>

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.title}
        message={confirm?.message}
        confirmLabel={confirm?.action === 'reject' ? 'Reject order' : 'Cancel order'}
        loading={Boolean(confirm) && busyKey === `${confirm.order.id}:${confirm.action}`}
        onConfirm={runConfirmed}
        onCancel={() => setConfirm(null)}
      />

      <Modal
        open={Boolean(reviewTarget)}
        title={`Review ${reviewTarget?.listing_crop || 'this order'}`}
        onClose={() => setReviewTarget(null)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setReviewTarget(null)}>Cancel</Button>
            <Button type="submit" form="review-form" loading={reviewBusy} icon={Star}>
              Publish review
            </Button>
          </>
        }
      >
        <form id="review-form" className="space-y-4" onSubmit={submitReview} noValidate>
          <FormErrors errors={reviewErrors} />
          <p className="text-sm text-forest-600">
            Rate the produce quality and how the seller handled the order. Reviews are public on the
            listing and cannot be edited later.
          </p>
          <div>
            <span className="label">Rating</span>
            <div role="radiogroup" aria-label="Star rating" className="flex items-center gap-1">
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  key={value}
                  type="button"
                  role="radio"
                  aria-checked={Number(reviewForm.rating) === value}
                  aria-label={`${value} star${value === 1 ? '' : 's'}`}
                  onClick={() => setReviewForm((form) => ({ ...form, rating: value }))}
                  className="rounded p-1 text-harvest-500 hover:bg-cream-100"
                >
                  <Star
                    size={24}
                    fill={value <= Number(reviewForm.rating) ? 'currentColor' : 'none'}
                    aria-hidden="true"
                  />
                </button>
              ))}
              <span className="ml-2 text-sm text-forest-500">{reviewForm.rating} / 5</span>
            </div>
            {reviewErrors.rating && (
              <p className="mt-1 text-xs font-medium text-red-600" role="alert">
                {Array.isArray(reviewErrors.rating) ? reviewErrors.rating.join(', ') : reviewErrors.rating}
              </p>
            )}
          </div>
          <Field label="Comment (optional)" htmlFor="review-comment" error={reviewErrors.comment}>
            <TextArea
              id="review-comment"
              rows={3}
              maxLength={1000}
              value={reviewForm.comment}
              onChange={(event) => setReviewForm((form) => ({ ...form, comment: event.target.value }))}
              placeholder="Was the grade as described? How was the communication and delivery?"
            />
          </Field>
        </form>
      </Modal>
    </div>
  )
}
