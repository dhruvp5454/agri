import { useState } from 'react'
import { MessageCircle, Send, Store } from 'lucide-react'
import { Link } from 'react-router-dom'
import { inquiries } from '../services'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  PageHeader,
  StatusBadge,
  Tabs,
  TextArea,
} from '../components/ui'
import { dateTime, errorMessage } from '../utils/format'

const TABS = [
  { value: 'all', label: 'All questions' },
  { value: 'received', label: 'Asked me' },
  { value: 'asked', label: 'I asked' },
]

export default function Inquiries() {
  const toast = useToast()
  const { user } = useAuth()
  const [tab, setTab] = useState('all')
  const list = useApi(
    () =>
      inquiries.list({
        page_size: 100,
        role: tab === 'received' ? 'seller' : tab === 'asked' ? 'buyer' : undefined,
      }),
    [tab],
  )
  const [drafts, setDrafts] = useState({})
  const [busyId, setBusyId] = useState(null)

  const rows = list.data?.results ?? []

  async function sendReply(inquiry) {
    const text = (drafts[inquiry.id] || '').trim()
    if (text.length < 2) {
      toast.error('Write an answer before sending.')
      return
    }
    setBusyId(inquiry.id)
    try {
      await inquiries.reply(inquiry.id, text)
      toast.success('Answer sent to the buyer.')
      setDrafts((value) => ({ ...value, [inquiry.id]: '' }))
      list.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function close(inquiry) {
    setBusyId(inquiry.id)
    try {
      await inquiries.close(inquiry.id)
      toast.success('Question closed.')
      list.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div>
      <PageHeader
        title="Product Questions"
        description="Private questions about a marketplace listing, between the buyer, the seller and the AgriSathi team."
        breadcrumbs={[{ label: 'Marketplace', to: '/marketplace' }, { label: 'Product Questions' }]}
        actions={
          <Link to="/marketplace" className="btn-secondary">
            <Store size={16} aria-hidden="true" /> Browse listings
          </Link>
        }
      />

      <Card title="Questions" subtitle="Only the two participants can read a thread.">
        <Tabs tabs={TABS} active={tab} onChange={setTab} />
        {list.loading ? (
          <Loading label="Loading questions…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={MessageCircle}
            title="No questions here yet"
            message={
              tab === 'asked'
                ? 'Open a listing in the marketplace and use Ask to send the seller a question.'
                : 'When a buyer asks about one of your listings, the thread appears here so you can answer it.'
            }
          />
        ) : (
          <ul className="space-y-4">
            {rows.map((inquiry) => {
              const isSeller = user?.username === inquiry.seller_username
              const canReply = isSeller && !inquiry.reply && inquiry.status !== 'closed'
              return (
                <li key={inquiry.id} className="rounded-xl border border-forest-100 bg-white p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-forest-900">{inquiry.listing_crop}</p>
                      <p className="mt-0.5 text-xs text-forest-500">
                        {isSeller ? `From ${inquiry.buyer_username}` : `To ${inquiry.seller_username}`} ·{' '}
                        {dateTime(inquiry.created_at)}
                      </p>
                    </div>
                    <StatusBadge status={inquiry.status} />
                  </div>
                  <p className="mt-3 whitespace-pre-line rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
                    {inquiry.message}
                  </p>
                  {inquiry.reply ? (
                    <div className="mt-3 rounded-lg border border-forest-100 bg-forest-50/50 px-3 py-2">
                      <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">
                        Answer from {inquiry.seller_username}
                        {inquiry.replied_at ? ` · ${dateTime(inquiry.replied_at)}` : ''}
                      </p>
                      <p className="mt-1 whitespace-pre-line text-sm text-forest-800">{inquiry.reply}</p>
                    </div>
                  ) : canReply ? (
                    <div className="mt-3 space-y-2">
                      <TextArea
                        rows={3}
                        aria-label={`Answer ${inquiry.buyer_username}`}
                        placeholder="Answer grade, quantity, packaging or delivery questions…"
                        value={drafts[inquiry.id] || ''}
                        onChange={(event) =>
                          setDrafts((value) => ({ ...value, [inquiry.id]: event.target.value }))
                        }
                      />
                      <Button
                        icon={Send}
                        loading={busyId === inquiry.id}
                        onClick={() => sendReply(inquiry)}
                      >
                        Send answer
                      </Button>
                    </div>
                  ) : (
                    <p className="mt-2 text-xs text-forest-400">
                      {inquiry.status === 'closed' ? 'This thread is closed.' : 'Awaiting the seller’s answer.'}
                    </p>
                  )}
                  <div className="mt-3 flex items-center justify-between gap-2">
                    <span className="text-xs text-forest-400">
                      {isSeller ? 'You are the seller' : 'You are the buyer'}
                    </span>
                    {inquiry.status !== 'closed' && (
                      <Button
                        variant="ghost"
                        onClick={() => close(inquiry)}
                        loading={busyId === inquiry.id}
                      >
                        Close thread
                      </Button>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        )}
        <p className="mt-4 text-xs text-forest-500">
          <Badge tone="info">No payments</Badge>{' '}
          Questions and answers are a record only. AgriSathi does not collect payment or guarantee the deal.
        </p>
      </Card>
    </div>
  )
}
