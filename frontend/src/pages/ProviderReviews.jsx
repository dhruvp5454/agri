import { useMemo, useState } from 'react'
import { ClipboardList, MessageSquareReply, Star, Wrench } from 'lucide-react'
import { equipmentReviews } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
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
  StatCard,
  TextArea,
} from '../components/ui'
import { dateTime, errorMessage, fieldErrors, num } from '../utils/format'

function Stars({ rating }) {
  return (
    <span className="inline-flex items-center gap-0.5 text-harvest-500" aria-label={`${rating} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((value) => (
        <Star key={value} size={14} fill={value <= rating ? 'currentColor' : 'none'} aria-hidden="true" />
      ))}
    </span>
  )
}

export default function ProviderReviews() {
  const toast = useToast()
  const [replyTarget, setReplyTarget] = useState(null)
  const [replyText, setReplyText] = useState('')
  const [replyError, setReplyError] = useState(null)
  const [replyBusy, setReplyBusy] = useState(false)

  const listRes = useApi(() => equipmentReviews.list({ mine: 1, page_size: 100 }), [])
  const rows = listRes.data?.results ?? []

  const stats = useMemo(() => {
    if (rows.length === 0) return { total: 0, average: null, unanswered: 0 }
    const total = rows.length
    const average = rows.reduce((sum, review) => sum + Number(review.rating || 0), 0) / total
    const unanswered = rows.filter((review) => !review.provider_reply).length
    return { total, average, unanswered }
  }, [rows])

  function openReply(review) {
    setReplyTarget(review)
    setReplyText(review.provider_reply || '')
    setReplyError(null)
  }

  async function submitReply(event) {
    event.preventDefault()
    if (!replyText.trim()) return
    setReplyBusy(true)
    setReplyError(null)
    try {
      await equipmentReviews.reply(replyTarget.id, replyText.trim())
      toast.success('Reply published under the review.')
      setReplyTarget(null)
      listRes.reload()
    } catch (err) {
      setReplyError(err)
    } finally {
      setReplyBusy(false)
    }
  }

  const replyErrors = fieldErrors(replyError)

  return (
    <div>
      <PageHeader
        title="Rental Reviews"
        description="Feedback renters left after completed bookings of your machines. Reply once to add your side of the story."
        breadcrumbs={[{ label: 'Provider Dashboard', to: '/provider' }, { label: 'Rental Reviews' }]}
        actions={
          <>
            <LinkButton to="/provider/maintenance" variant="secondary" icon={Wrench}>
              Maintenance log
            </LinkButton>
            <LinkButton to="/bookings" variant="secondary" icon={ClipboardList}>
              Bookings
            </LinkButton>
          </>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard label="Reviews received" value={listRes.loading ? '…' : num(stats.total, 0)} icon={Star} />
        <StatCard
          label="Average rating"
          value={listRes.loading ? '…' : stats.average == null ? '—' : stats.average.toFixed(1)}
          icon={Star}
          tone="harvest"
          hint={stats.total ? `${stats.total} completed rental${stats.total === 1 ? '' : 's'} reviewed` : 'No completed rentals reviewed yet.'}
        />
        <StatCard label="Awaiting your reply" value={listRes.loading ? '…' : num(stats.unanswered, 0)} icon={MessageSquareReply} tone="earth" />
      </div>

      <Card title="Reviews on my machines" subtitle="Only the renter of a completed booking can review, once per booking.">
        {listRes.loading ? (
          <Loading label="Loading reviews…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Star}
            title="No reviews yet"
            message="When a renter completes a booking and reviews the machine, their feedback appears here for you to answer."
            action={<LinkButton to="/bookings" variant="secondary">See booking requests</LinkButton>}
          />
        ) : (
          <ul className="grid gap-4">
            {rows.map((review) => (
              <li key={review.id} className="rounded-xl2 border border-forest-100 bg-white p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold text-forest-900">{review.equipment_name}</p>
                    <p className="mt-0.5 text-xs text-forest-500">
                      By {review.renter_username} · {dateTime(review.created_at)}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-2">
                    <Stars rating={Number(review.rating)} />
                    <Badge tone="harvest">{review.rating} / 5</Badge>
                  </span>
                </div>

                {review.comment ? (
                  <p className="mt-3 text-sm text-forest-700">{review.comment}</p>
                ) : (
                  <p className="mt-3 text-sm text-forest-400">No written comment.</p>
                )}

                {review.provider_reply ? (
                  <div className="mt-3 rounded-lg border-l-2 border-forest-300 bg-cream-50 px-3 py-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Your reply</p>
                    <p className="mt-1 text-sm text-forest-700">{review.provider_reply}</p>
                  </div>
                ) : null}

                <div className="mt-3 flex justify-end">
                  <Button variant="secondary" icon={MessageSquareReply} onClick={() => openReply(review)}>
                    {review.provider_reply ? 'Edit reply' : 'Reply'}
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Modal
        open={Boolean(replyTarget)}
        onClose={() => setReplyTarget(null)}
        title={replyTarget ? `Reply about ${replyTarget.equipment_name}` : 'Reply to review'}
        size="md"
        footer={
          <>
            <Button variant="secondary" onClick={() => setReplyTarget(null)}>Cancel</Button>
            <Button
              type="submit"
              form="review-reply-form"
              loading={replyBusy}
              icon={MessageSquareReply}
              disabled={!replyText.trim()}
            >
              Publish reply
            </Button>
          </>
        }
      >
        <form id="review-reply-form" className="space-y-4" onSubmit={submitReply} noValidate>
          <FormErrors errors={replyErrors} />
          {replyTarget?.comment ? (
            <div className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
              <span className="font-semibold">{replyTarget.renter_username} wrote:</span> {replyTarget.comment}
            </div>
          ) : null}
          <Field
            label="Your reply"
            htmlFor="review-reply"
            error={replyErrors.reply}
            required
            hint="Public under the review. Keep it factual — you can edit it later."
          >
            <TextArea
              id="review-reply"
              rows={4}
              maxLength={2000}
              value={replyText}
              onChange={(event) => setReplyText(event.target.value)}
              error={replyErrors.reply}
              placeholder="Thanks for the feedback — the hydraulic hose was replaced before your next rental…"
            />
          </Field>
        </form>
      </Modal>
    </div>
  )
}
