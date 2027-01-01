import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Check,
  CheckCircle2,
  Eye,
  Flag,
  MessageCircle,
  Pin,
  Send,
  ShieldAlert,
  ThumbsUp,
  Trash2,
} from 'lucide-react'
import { community } from '../services'
import { api } from '../services/api'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  ErrorState,
  Field,
  FormErrors,
  Loading,
  Modal,
  PageHeader,
  TextArea,
} from '../components/ui'
import { errorMessage, fieldErrors, num, relativeTime } from '../utils/format'

export default function PostDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()

  const postRes = useApi(() => community.posts.get(id), [id])
  const repliesRes = useApi(() => community.replies(id), [id])

  const [replyText, setReplyText] = useState('')
  const [replyErr, setReplyErr] = useState(null)
  const [replyBusy, setReplyBusy] = useState(false)

  const [acceptErr, setAcceptErr] = useState(null)
  const [acceptBusy, setAcceptBusy] = useState(null)

  const [reportOpen, setReportOpen] = useState(false)
  const [reportReason, setReportReason] = useState('')
  const [reportErr, setReportErr] = useState(null)
  const [reportBusy, setReportBusy] = useState(false)

  const [likeBusy, setLikeBusy] = useState(false)
  const [likeOverride, setLikeOverride] = useState(null)

  const [deleting, setDeleting] = useState(false)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const post = postRes.data
  const liked = likeOverride ? likeOverride.is_liked_by_me : post?.is_liked_by_me
  const likesCount = likeOverride ? likeOverride.likes_count : post?.likes_count
  const isAuthor = Boolean(user && post && post.author === user.username)

  // Clear the optimistic like overlay whenever a fresh post load lands.
  useEffect(() => setLikeOverride(null), [postRes.data])

  async function toggleLike() {
    setLikeBusy(true)
    try {
      const res = await api.post(`/community/posts/${id}/like/`)
      setLikeOverride({ is_liked_by_me: res.data.liked, likes_count: res.data.likes_count })
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setLikeBusy(false)
    }
  }

  async function submitReply(event) {
    event.preventDefault()
    const content = replyText.trim()
    if (content.length < 3) {
      setReplyErr({ friendly: { errors: { content: ['Write a real reply before submitting.'] } } })
      return
    }
    setReplyBusy(true)
    setReplyErr(null)
    try {
      await community.addReply(id, { content })
      setReplyText('')
      toast.success('Reply posted.')
      repliesRes.reload()
      postRes.reload()
    } catch (err) {
      setReplyErr(err)
      toast.error(errorMessage(err))
    } finally {
      setReplyBusy(false)
    }
  }

  async function setAccepted(reply, accepted) {
    setAcceptBusy(reply.id)
    setAcceptErr(null)
    try {
      if (accepted) await community.acceptReply(reply.id)
      else await api.post(`/community/replies/${reply.id}/accept/`, { accepted: false })
      repliesRes.reload()
      toast.success(accepted ? 'Answer accepted.' : 'Acceptance withdrawn.')
    } catch (err) {
      const friendly = err.friendly || { message: err.message }
      setAcceptErr({ message: friendly.message || 'Could not update the accepted answer.' })
      toast.error(errorMessage(err))
    } finally {
      setAcceptBusy(null)
    }
  }

  async function submitReport(event) {
    event.preventDefault()
    const reason = reportReason.trim()
    if (reason.length < 5) {
      setReportErr({ friendly: { errors: { reason: ['Tell moderators what is wrong (at least 5 characters).'] } } })
      return
    }
    setReportBusy(true)
    setReportErr(null)
    try {
      const res = await community.report(id, reason)
      toast.success(res?.message || 'Report saved for the moderation team.')
      setReportOpen(false)
      setReportReason('')
    } catch (err) {
      setReportErr(err)
      toast.error(errorMessage(err))
    } finally {
      setReportBusy(false)
    }
  }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await community.posts.remove(id)
      toast.success('Post deleted.')
      navigate('/community')
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  if (postRes.loading) {
    return (
      <div>
        <PageHeader title="Post" breadcrumbs={[{ label: 'Community', to: '/community' }, { label: 'Post' }]} />
        <Loading label="Loading this discussion…" rows={5} />
      </div>
    )
  }

  if (postRes.error) {
    return (
      <div>
        <PageHeader title="Post" breadcrumbs={[{ label: 'Community', to: '/community' }, { label: 'Post' }]} />
        <ErrorState error={postRes.error} onRetry={postRes.reload} />
        <Link to="/community" className="btn-secondary mt-4 inline-flex">Back to community</Link>
      </div>
    )
  }

  const replies = repliesRes.data?.results ?? []

  return (
    <div>
      <PageHeader
        title={post.title}
        breadcrumbs={[{ label: 'Community', to: '/community' }, { label: 'Post' }]}
        actions={
          <Link to="/community" className="btn-secondary">
            <ArrowLeft size={16} aria-hidden="true" /> Back
          </Link>
        }
      />

      <Card className="mb-6">
        <div className="flex flex-wrap items-center gap-2">
          {post.is_pinned && <Badge tone="success"><Pin size={12} aria-hidden="true" /> Pinned</Badge>}
          {post.is_removed && <Badge tone="danger"><ShieldAlert size={12} aria-hidden="true" /> Hidden by moderator</Badge>}
          <Badge tone="info">{post.category_display}</Badge>
          {post.crop ? <Badge tone="neutral">{post.crop}</Badge> : null}
        </div>

        <p className="mt-3 whitespace-pre-line text-forest-800">{post.content}</p>

        <p className="mt-3 text-xs text-forest-500">
          Posted by <span className="font-semibold text-forest-700">{post.author}</span> · {relativeTime(post.created_at)} ·{' '}
          <span className="inline-flex items-center gap-1"><Eye size={12} aria-hidden="true" /> {num(post.views, 0)} views</span> ·{' '}
          <span className="inline-flex items-center gap-1"><MessageCircle size={12} aria-hidden="true" /> {num(post.reply_count, 0)} replies</span>
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          {user ? (
            <Button variant={liked ? 'primary' : 'secondary'} icon={ThumbsUp} loading={likeBusy} onClick={toggleLike} aria-pressed={Boolean(liked)}>
              {liked ? 'Liked' : 'Like'} · {num(likesCount, 0)}
            </Button>
          ) : (
            <span className="text-xs text-forest-500">
              <ThumbsUp size={14} className="mr-1 inline" aria-hidden="true" />{num(likesCount, 0)} likes — sign in to like
            </span>
          )}
          {user && !isAuthor && (
            <Button variant="ghost" icon={Flag} onClick={() => setReportOpen(true)}>Report</Button>
          )}
          {isAuthor && (
            <Button variant="ghost" icon={Trash2} className="text-red-600 hover:bg-red-50" onClick={() => setDeleting(true)}>
              Delete
            </Button>
          )}
        </div>
      </Card>

      <Card title={`${num(post.reply_count, 0)} ${Number(post.reply_count) === 1 ? 'reply' : 'replies'}`} subtitle={isAuthor ? 'You asked this — accept the answer that helped you.' : undefined}>
        {acceptErr && (
          <div className="mb-3">
            <ErrorState error={acceptErr} onRetry={() => setAcceptErr(null)} />
          </div>
        )}

        {repliesRes.loading ? (
          <Loading label="Loading replies…" rows={2} />
        ) : repliesRes.error ? (
          <ErrorState error={repliesRes.error} onRetry={repliesRes.reload} />
        ) : replies.length === 0 ? (
          <p className="rounded-lg border border-dashed border-forest-200 bg-cream-50 px-4 py-6 text-center text-sm text-forest-500">
            No replies yet. Be the first to help.
          </p>
        ) : (
          <ul className="divide-y divide-forest-100">
            {replies.map((reply) => (
              <li key={reply.id} className={`py-4 ${reply.is_accepted_answer ? 'rounded-lg bg-forest-50/60 px-3' : ''}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-forest-800">{reply.author}</p>
                  {reply.is_accepted_answer && <Badge tone="success"><CheckCircle2 size={12} aria-hidden="true" /> Accepted answer</Badge>}
                </div>
                <p className="mt-1 whitespace-pre-line text-sm text-forest-700">{reply.content}</p>
                <div className="mt-2 flex items-center gap-3">
                  <span className="text-xs text-forest-500">{relativeTime(reply.created_at)}</span>
                  {isAuthor && (
                    reply.is_accepted_answer ? (
                      <button type="button" onClick={() => setAccepted(reply, false)} disabled={acceptBusy === reply.id} className="text-xs font-semibold text-forest-600 hover:underline disabled:opacity-50">
                        Withdraw acceptance
                      </button>
                    ) : (
                      <button type="button" onClick={() => setAccepted(reply, true)} disabled={Boolean(acceptBusy)} className="inline-flex items-center gap-1 text-xs font-semibold text-forest-700 hover:underline disabled:opacity-50">
                        <Check size={14} aria-hidden="true" /> Accept as answer
                      </button>
                    )
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}

        <div className="mt-5 border-t border-forest-100 pt-4">
          {user ? (
            post.is_removed ? (
              <p className="text-sm text-forest-500">Replies are closed on this post — a moderator has hidden it.</p>
            ) : (
              <form onSubmit={submitReply} noValidate className="space-y-2">
                <FormErrors errors={fieldErrors(replyErr)} />
                <Field label="Your reply" htmlFor="reply" error={fieldErrors(replyErr).content}>
                  <TextArea id="reply" rows={3} value={replyText} onChange={(e) => setReplyText(e.target.value)} error={fieldErrors(replyErr).content} placeholder="Share what worked on your farm…" />
                </Field>
                <div className="flex justify-end">
                  <Button type="submit" icon={Send} loading={replyBusy}>Post reply</Button>
                </div>
              </form>
            )
          ) : (
            <p className="text-sm text-forest-500">
              <Link to="/login" className="link font-semibold">Sign in</Link> to join this discussion.
            </p>
          )}
        </div>
      </Card>

      <Modal open={reportOpen} onClose={() => setReportOpen(false)} title="Report this post" size="sm"
        footer={
          <>
            <Button variant="secondary" onClick={() => setReportOpen(false)}>Cancel</Button>
            <Button variant="danger" onClick={submitReport} loading={reportBusy}>Submit report</Button>
          </>
        }
      >
        <form onSubmit={submitReport} noValidate className="space-y-2">
          <FormErrors errors={fieldErrors(reportErr)} />
          <Field label="Reason" htmlFor="report-reason" error={fieldErrors(reportErr).reason}>
            <TextArea id="report-reason" rows={3} value={reportReason} onChange={(e) => setReportReason(e.target.value)} error={fieldErrors(reportErr).reason} placeholder="Spam, abusive, misinformation…" />
          </Field>
        </form>
      </Modal>

      <ConfirmDialog
        open={deleting}
        title="Delete this post?"
        message="This removes the post and all its replies. This cannot be undone."
        confirmLabel="Delete post"
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(false)}
      />
    </div>
  )
}
