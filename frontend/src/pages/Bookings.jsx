import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { CalendarCheck, CalendarDays, CheckCircle2, HandCoins, Star, Wrench, XCircle, Ban } from 'lucide-react'
import { bookings, equipmentReviews } from '../services'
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
import { dateOnly, errorMessage, fieldErrors, money, num } from '../utils/format'

const BOOKING_STATUSES = [
  { value: 'requested', label: 'Requested' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'completed', label: 'Completed' },
  { value: 'cancelled', label: 'Cancelled' },
]

const TABS = [
  { value: 'renter', label: 'Renting from others' },
  { value: 'owner', label: 'On my equipment' },
]

const ACTION_LABELS = {
  approve: 'Booking approved — dates are now confirmed.',
  reject: 'Booking request rejected.',
  complete: 'Booking marked completed.',
  cancel: 'Booking cancelled.',
}

export default function Bookings() {
  const toast = useToast()
  const { user } = useAuth()
  const [tab, setTab] = useState('renter')
  const [statusFilter, setStatusFilter] = useState('')
  const [busyKey, setBusyKey] = useState(null)
  const [confirm, setConfirm] = useState(null) // { booking, action, title, message }
  const [actionError, setActionError] = useState(null) // { id, error } surfaced backend 400/403
  const [reviewTarget, setReviewTarget] = useState(null)
  const [reviewForm, setReviewForm] = useState({ rating: 5, comment: '' })
  const [reviewError, setReviewError] = useState(null)
  const [reviewBusy, setReviewBusy] = useState(false)

  // Backend supports ?status= and filters to bookings where the user is renter or owner.
  const listRes = useApi(
    () => bookings.list({ page_size: 100, status: statusFilter || undefined }),
    [statusFilter],
  )
  const reviewsRes = useApi(() => equipmentReviews.list({ role: 'renter', page_size: 100 }), [])
  const reviewedBookings = useMemo(
    () => new Set((reviewsRes.data?.results ?? []).map((review) => review.booking)),
    [reviewsRes.data],
  )

  const allRows = listRes.data?.results ?? []
  const asRenter = useMemo(() => allRows.filter((b) => user && b.renter_username === user.username), [allRows, user])
  const asOwner = useMemo(() => allRows.filter((b) => user && b.owner_username === user.username), [allRows, user])
  const rows = tab === 'renter' ? asRenter : asOwner

  const stats = useMemo(() => {
    const requested = rows.filter((b) => b.status === 'requested').length
    const approved = rows.filter((b) => b.status === 'approved').length
    const approvedValue = rows
      .filter((b) => b.status === 'approved')
      .reduce((sum, b) => sum + Number(b.quoted_total || 0), 0)
    return { requested, approved, approvedValue, total: rows.length }
  }, [rows])

  async function runAction(booking, action) {
    setBusyKey(`${booking.id}:${action}`)
    setActionError(null)
    try {
      await bookings[action](booking.id)
      toast.success(ACTION_LABELS[action])
      listRes.reload()
    } catch (err) {
      const friendly = err.friendly || { message: errorMessage(err, `Could not ${action} the booking.`) }
      setActionError({ id: booking.id, booking, error: friendly })
      toast.error(friendly.message)
    } finally {
      setBusyKey(null)
    }
  }

  function askConfirm(booking, action) {
    setConfirm({
      booking,
      action,
      title: action === 'reject' ? `Reject ${booking.renter_username}'s request?` : `Cancel booking of ${booking.equipment_name}?`,
      message:
        action === 'reject'
          ? 'The renter will be notified the request was rejected. This cannot be undone.'
          : 'The equipment owner will be notified. This cannot be undone.',
    })
  }

  async function runConfirmed() {
    setBusyKey(`${confirm.booking.id}:${confirm.action}`)
    try {
      await bookings[confirm.action](confirm.booking.id)
      toast.success(ACTION_LABELS[confirm.action])
      setConfirm(null)
      listRes.reload()
    } catch (err) {
      const friendly = err.friendly || { message: errorMessage(err, 'Status change failed.') }
      setActionError({ id: confirm.booking.id, booking: confirm.booking, error: friendly })
      toast.error(friendly.message)
    } finally {
      setBusyKey(null)
    }
  }

  function startReview(booking) {
    setReviewTarget(booking)
    setReviewForm({ rating: 5, comment: '' })
    setReviewError(null)
  }

  async function submitReview(event) {
    event.preventDefault()
    setReviewBusy(true)
    setReviewError(null)
    try {
      await equipmentReviews.create({
        booking: reviewTarget.id,
        rating: Number(reviewForm.rating),
        comment: reviewForm.comment,
      })
      toast.success('Review published. The equipment owner has been notified.')
      setReviewTarget(null)
      reviewsRes.reload()
    } catch (err) {
      setReviewError(err)
    } finally {
      setReviewBusy(false)
    }
  }

  const reviewErrors = fieldErrors(reviewError)

  return (
    <div>
      <PageHeader
        title="Rental Bookings"
        description="Equipment rental requests and confirmations. Owners approve, reject and complete; renters cancel. Approval checks for date conflicts server-side."
        breadcrumbs={[{ label: 'Equipment Rental', to: '/equipment' }, { label: 'Rental Bookings' }]}
        actions={
          <LinkButton to="/equipment" variant="secondary" icon={Wrench}>
            Equipment market
          </LinkButton>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label={tab === 'renter' ? 'My requests' : 'Requests on my equipment'} value={listRes.loading ? '…' : stats.total} icon={CalendarDays} />
        <StatCard label="Awaiting decision" value={listRes.loading ? '…' : stats.requested} icon={CalendarCheck} tone="harvest" />
        <StatCard label="Approved" value={listRes.loading ? '…' : stats.approved} icon={CheckCircle2} />
        <StatCard
          label="Approved rental value"
          value={listRes.loading ? '…' : money(stats.approvedValue, { compact: true })}
          icon={HandCoins}
          tone="earth"
          hint="Quoted totals only — payment is settled directly, not via AgriSathi."
        />
      </div>

      <Card title="Booking records">
        <Tabs tabs={TABS} active={tab} onChange={setTab} />

        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Status" htmlFor="bk-status-filter">
            <Select id="bk-status-filter" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} placeholder="All statuses" options={BOOKING_STATUSES} />
          </Field>
        </div>

        {actionError ? (
          <div className="mb-4">
            <ErrorState compact error={actionError.error} onRetry={() => setActionError(null)} />
            <p className="mt-1 text-xs text-forest-500">
              Booking #{actionError.id} for {actionError.booking?.equipment_name} ({dateOnly(actionError.booking?.start_date)} –{' '}
              {dateOnly(actionError.booking?.end_date)}). Approval conflicts with an already confirmed booking when the dates
              overlap — <Link to="/equipment" className="link">pick different dates</Link> or dismiss this message.
            </p>
          </div>
        ) : null}

        {listRes.loading ? (
          <Loading label="Loading bookings…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={CalendarDays}
            title={tab === 'renter' ? 'No rental requests yet' : 'No requests on your equipment yet'}
            message={
              tab === 'renter'
                ? 'Find equipment on the rental market and send a booking request for the dates you need.'
                : 'When another farmer requests your equipment, the booking appears here for you to approve or reject.'
            }
            action={<LinkButton to="/equipment" variant="secondary">Browse equipment</LinkButton>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'equipment_name',
                header: 'Equipment',
                render: (b) => (
                  <div>
                    <p className="font-semibold text-forest-900">{b.equipment_name}</p>
                    <p className="text-xs text-forest-500">
                      {tab === 'renter' ? `Owner: ${b.owner_username}` : `Renter: ${b.renter_username}`}
                    </p>
                  </div>
                ),
              },
              {
                key: 'dates',
                header: 'Rental dates',
                render: (b) => (
                  <div>
                    <p>
                      {dateOnly(b.start_date)} – {dateOnly(b.end_date)}
                    </p>
                    <p className="text-xs text-forest-500">{num(b.total_days ?? 0, 0)} day(s)</p>
                  </div>
                ),
              },
              { key: 'quoted_total', header: 'Quoted total', align: 'right', render: (b) => money(b.quoted_total) },
              { key: 'status', header: 'Status', render: (b) => <StatusBadge status={b.status} /> },
              {
                key: 'message',
                header: 'Message',
                render: (b) => (b.message ? <span className="line-clamp-2 max-w-xs text-sm text-forest-600">{b.message}</span> : <span className="text-sm text-forest-400">—</span>),
              },
              { key: 'created_at', header: 'Requested', render: (b) => dateOnly(b.created_at) },
            ]}
            rows={rows}
            actions={(b) => {
              const busy = (action) => busyKey === `${b.id}:${action}`
              const iAmOwner = tab === 'owner'
              const controls = []
              if (iAmOwner && b.status === 'requested') {
                controls.push(
                  <Button
                    key="approve"
                    variant="secondary"
                    icon={CheckCircle2}
                    loading={busy('approve')}
                    disabled={Boolean(busyKey) && !busy('approve')}
                    onClick={() => runAction(b, 'approve')}
                  >
                    Approve
                  </Button>,
                  <Button
                    key="reject"
                    variant="danger"
                    icon={XCircle}
                    loading={busy('reject')}
                    disabled={Boolean(busyKey) && !busy('reject')}
                    onClick={() => askConfirm(b, 'reject')}
                  >
                    Reject
                  </Button>,
                )
              }
              if (iAmOwner && b.status === 'approved') {
                controls.push(
                  <Button key="complete" icon={CheckCircle2} loading={busy('complete')} disabled={Boolean(busyKey) && !busy('complete')} onClick={() => runAction(b, 'complete')}>
                    Complete
                  </Button>,
                )
              }
              if (!iAmOwner && (b.status === 'requested' || b.status === 'approved')) {
                controls.push(
                  <Button key="cancel" variant="danger" icon={Ban} loading={busy('cancel')} disabled={Boolean(busyKey) && !busy('cancel')} onClick={() => askConfirm(b, 'cancel')}>
                    Cancel
                  </Button>,
                )
              }
              if (!iAmOwner && b.status === 'completed') {
                if (reviewedBookings.has(b.id)) {
                  return <Badge tone="success">Reviewed</Badge>
                }
                controls.push(
                  <Button key="review" variant="secondary" icon={Star} onClick={() => startReview(b)}>
                    Review
                  </Button>,
                )
              }
              return controls.length ? <span className="inline-flex flex-wrap justify-end gap-1.5">{controls}</span> : <Badge>—</Badge>
            }}
          />
        )}
      </Card>

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.title}
        message={confirm?.message}
        confirmLabel={confirm?.action === 'reject' ? 'Reject request' : 'Cancel booking'}
        loading={Boolean(confirm) && busyKey === `${confirm.booking.id}:${confirm.action}`}
        onConfirm={runConfirmed}
        onCancel={() => setConfirm(null)}
      />

      <Modal
        open={Boolean(reviewTarget)}
        onClose={() => setReviewTarget(null)}
        title={reviewTarget ? `Review ${reviewTarget.equipment_name}` : 'Review rental'}
        size="md"
        footer={
          <>
            <Button variant="secondary" onClick={() => setReviewTarget(null)}>Cancel</Button>
            <Button type="submit" form="equipment-review-form" loading={reviewBusy} icon={Star}>
              Publish review
            </Button>
          </>
        }
      >
        <form id="equipment-review-form" className="space-y-4" onSubmit={submitReview} noValidate>
          <FormErrors errors={reviewErrors} />
          <p className="text-sm text-forest-600">
            Rate the machine&apos;s condition and the owner&apos;s handling of the rental. Reviews are public on
            the machine page and cannot be edited later.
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
          <Field label="Comment (optional)" htmlFor="equipment-review-comment" error={reviewErrors.comment}>
            <TextArea
              id="equipment-review-comment"
              rows={3}
              maxLength={1000}
              value={reviewForm.comment}
              onChange={(event) => setReviewForm((form) => ({ ...form, comment: event.target.value }))}
              placeholder="Was the machine in the stated condition? How was pickup and the owner's communication?"
            />
          </Field>
        </form>
      </Modal>
    </div>
  )
}
