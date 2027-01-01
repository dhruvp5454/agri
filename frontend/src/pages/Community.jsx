import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Flag,
  MessageCircle,
  Pin,
  Plus,
  ShieldAlert,
  ThumbsUp,
  Users,
} from 'lucide-react'
import { community } from '../services'
import { api } from '../services/api'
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
  Loading,
  Modal,
  PageHeader,
  Pagination,
  Select,
  TextArea,
  TextInput,
} from '../components/ui'
import { COMMUNITY_CATEGORIES } from '../utils/constants'
import { errorMessage, fieldErrors, num, relativeTime } from '../utils/format'

const ORDERING_OPTIONS = [
  { value: '', label: 'Latest activity (default)' },
  { value: 'created_at', label: 'Oldest first' },
  { value: '-created_at', label: 'Newest first' },
  { value: '-likes_count', label: 'Most liked' },
  { value: 'likes_count', label: 'Least liked' },
  { value: '-views', label: 'Most viewed' },
  { value: 'views', label: 'Least viewed' },
]

const EMPTY_FORM = { title: '', content: '', category: 'general', crop: '' }

function PostFormModal({ open, onClose, onCreated }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (open) {
      setForm(EMPTY_FORM)
      setError(null)
    }
  }, [open])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  const errors = fieldErrors(error)

  async function submit(event) {
    event.preventDefault()
    const payload = {
      title: form.title.trim(),
      content: form.content.trim(),
      category: form.category,
    }
    if (form.crop.trim()) payload.crop = form.crop.trim()
    if (!payload.title) {
      setError({ friendly: { errors: { title: ['Title is required.'] } } })
      return
    }
    if (payload.content.length < 5) {
      setError({ friendly: { errors: { content: ['Add some detail so others can help (at least 5 characters).'] } } })
      return
    }
    setBusy(true)
    setError(null)
    try {
      await community.posts.create(payload)
      toast.success('Your post is live in the community feed.')
      onCreated()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Share with the community" size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Title" htmlFor="title" error={errors.title} required className="sm:col-span-2">
          <TextInput id="title" value={form.title} onChange={update('title')} error={errors.title} placeholder="What do you want to ask or show?" />
        </Field>
        <Field label="Category" htmlFor="category" error={errors.category}>
          <Select id="category" value={form.category} options={COMMUNITY_CATEGORIES} onChange={update('category')} />
        </Field>
        <Field label="Crop" htmlFor="crop" error={errors.crop} hint="Optional — helps other growers of the same crop find you.">
          <TextInput id="crop" value={form.crop} onChange={update('crop')} placeholder="e.g. cotton, tomato" />
        </Field>
        <Field label="Details" htmlFor="content" error={errors.content} required className="sm:col-span-2">
          <TextArea id="content" rows={5} value={form.content} onChange={update('content')} error={errors.content} placeholder="Describe your situation, what you have tried and what you need." />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy}>Post</Button>
        </div>
      </form>
    </Modal>
  )
}

function LikeButton({ post, onChanged }) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  async function toggle() {
    setBusy(true)
    try {
      const res = await api.post(`/community/posts/${post.id}/like/`)
      onChanged(post.id, res.data)
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }
  return (
    <button
      type="button"
      onClick={toggle}
      disabled={busy}
      aria-pressed={Boolean(post.is_liked_by_me)}
      aria-label={post.is_liked_by_me ? 'Remove your like' : 'Like this post'}
      className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-semibold transition ${
        post.is_liked_by_me
          ? 'border-forest-300 bg-forest-50 text-forest-800'
          : 'border-forest-200 bg-white text-forest-600 hover:bg-forest-50'
      }`}
    >
      <ThumbsUp size={14} aria-hidden="true" />
      <span className="tabular-nums">{num(post.likes_count, 0)}</span>
    </button>
  )
}

export default function Community() {
  const { user } = useAuth()
  const [modalOpen, setModalOpen] = useState(false)
  const [overrides, setOverrides] = useState({})

  const list = useList((p) => community.posts.list(p), { initialFilters: { ordering: '', category: '' }, pageSize: 12 })

  useEffect(() => setOverrides({}), [list.page, list.filters, list.search])

  const rows = (list.rows || []).map((p) => ({ ...p, ...(overrides[p.id] || {}) }))
  const myUsername = user?.username

  function applyLike(id, res) {
    setOverrides((prev) => ({ ...prev, [id]: { likes_count: res.likes_count, is_liked_by_me: res.liked } }))
  }

  return (
    <div>
      <PageHeader
        title="Community"
        description="Ask questions, share farm showcases and discuss prices with other AgriSathi farmers."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Community' }]}
        actions={
          user ? (
            <Button icon={Plus} onClick={() => setModalOpen(true)}>New post</Button>
          ) : (
            <LinkButtonToLogin />
          )
        }
      />

      <Card
        title="Posts"
        action={<SearchBox value={list.search} onChange={list.setSearch} placeholder="Search posts…" className="w-56" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Category">
            <Select value={list.filters.category ?? ''} onChange={(e) => list.setFilter('category', e.target.value)} placeholder="All categories" options={COMMUNITY_CATEGORIES} />
          </Field>
          <Field label="Sort by">
            <Select value={list.filters.ordering ?? ''} onChange={(e) => list.setFilter('ordering', e.target.value)} options={ORDERING_OPTIONS} />
          </Field>
          <Field label="Scope">
            <Select
              value={list.filters.author === 'mine' ? 'mine' : ''}
              onChange={(e) => list.setFilter('author', e.target.value)}
              placeholder="Everyone"
              options={[{ value: 'mine', label: 'Only my posts' }]}
            />
          </Field>
        </div>

        {list.loading ? (
          <Loading label="Loading the community feed…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Users}
            title="No posts match your filters"
            message="Try clearing the search or category filter, or start the first discussion."
            action={user ? <Button icon={Plus} onClick={() => setModalOpen(true)}>New post</Button> : undefined}
          />
        ) : (
          <ul className="divide-y divide-forest-100">
            {rows.map((post) => (
              <li key={post.id} className="py-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      {post.is_pinned && (
                        <Badge tone="success"><Pin size={12} aria-hidden="true" /> Pinned</Badge>
                      )}
                      {post.is_removed && (
                        <Badge tone="danger"><ShieldAlert size={12} aria-hidden="true" /> Hidden by moderator</Badge>
                      )}
                      <Link to={`/community/${post.id}`} className="font-semibold text-forest-900 hover:underline">
                        {post.title}
                      </Link>
                    </div>
                    <p className="mt-1 line-clamp-2 text-sm text-forest-600">{post.content}</p>
                    <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-forest-500">
                      <span className="font-medium text-forest-600">{post.author}</span>
                      <span>{post.category_display}</span>
                      {post.crop ? <span>· {post.crop}</span> : null}
                      <span>· {relativeTime(post.created_at)}</span>
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {user ? (
                      <LikeButton post={post} onChanged={applyLike} />
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs text-forest-500">
                        <ThumbsUp size={14} aria-hidden="true" /> {num(post.likes_count, 0)}
                      </span>
                    )}
                    <Link to={`/community/${post.id}`} className="inline-flex items-center gap-1 text-xs text-forest-600 hover:underline" aria-label={`Open post ${post.title}`}>
                      <MessageCircle size={14} aria-hidden="true" /> {num(post.reply_count, 0)}
                    </Link>
                    {user && myUsername && post.author !== myUsername && (
                      <ReportLink postId={post.id} />
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}

        <Pagination page={list.page} next={list.next} previous={list.previous} onPage={list.setPage} count={list.count} />
      </Card>

      {user && (
        <PostFormModal
          open={modalOpen}
          onClose={() => setModalOpen(false)}
          onCreated={() => {
            setModalOpen(false)
            list.reload()
          }}
        />
      )}
    </div>
  )
}

function LinkButtonToLogin() {
  return (
    <Link to="/login" className="btn-primary">
      Sign in to post
    </Link>
  )
}

/** Inline report control that performs the real report call when confirmed. */
function ReportLink({ postId }) {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const errors = fieldErrors(error)

  async function submit(event) {
    event.preventDefault()
    if (reason.trim().length < 5) {
      setError({ friendly: { errors: { reason: ['Tell moderators what is wrong (at least 5 characters).'] } } })
      return
    }
    setBusy(true)
    setError(null)
    try {
      const res = await community.report(postId, reason.trim())
      toast.success(res?.message || 'Report saved for the moderation team.')
      setOpen(false)
      setReason('')
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <button type="button" onClick={() => setOpen(true)} aria-label="Report this post" className="rounded-lg p-1.5 text-forest-400 hover:bg-forest-50 hover:text-forest-700">
        <Flag size={14} />
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title="Report this post" size="sm"
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
            <Button variant="danger" onClick={submit} loading={busy}>Submit report</Button>
          </>
        }
      >
        <form onSubmit={submit} noValidate className="space-y-2">
          <FormErrors errors={errors} />
          <Field label="Reason" htmlFor={`reason-${postId}`} error={errors.reason}>
            <TextArea id={`reason-${postId}`} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} error={errors.reason} placeholder="Spam, abusive, misinformation…" />
          </Field>
        </form>
      </Modal>
    </>
  )
}
