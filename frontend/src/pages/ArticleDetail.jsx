import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  Bookmark,
  BookmarkCheck,
  BookOpen,
  CalendarDays,
  ChevronLeft,
  ExternalLink,
  Eye,
  FileQuestion,
  Languages,
  Layers,
  Lightbulb,
  RefreshCw,
  User,
} from 'lucide-react'
import { learning } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  LinkButton,
  Loading,
  PageHeader,
} from '../components/ui'
import { LANGUAGES, LEARNING_CATEGORIES } from '../utils/constants'
import { dateOnly, dateTime, errorMessage } from '../utils/format'

const LANGUAGE_LABELS = LANGUAGES.reduce((acc, opt) => ({ ...acc, [opt.value]: opt.label }), {})
const CATEGORY_LABELS = LEARNING_CATEGORIES.reduce((acc, opt) => ({ ...acc, [opt.value]: opt.label }), {})

/* ----------------------------------------------------- markdown-lite reader */

function renderInline(text, keyPrefix = 'p') {
  return String(text)
    .split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
    .filter((part) => part !== '')
    .map((part, index) => {
      const key = `${keyPrefix}-${index}`
      if (part.startsWith('**') && part.endsWith('**')) {
        return (
          <strong key={key} className="font-semibold text-forest-900">
            {part.slice(2, -2)}
          </strong>
        )
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        return (
          <code key={key} className="rounded bg-cream-100 px-1 py-0.5 font-mono text-[0.85em]">
            {part.slice(1, -1)}
          </code>
        )
      }
      return part
    })
}

/**
 * The stored body is markdown text (Article.body_markdown). We render it as safe
 * React nodes — headings, lists, code blocks, paragraphs — never as raw HTML.
 */
function splitMarkdown(source) {
  const lines = String(source ?? '').replace(/\r\n/g, '\n').split('\n')
  const blocks = []
  let paragraph = []

  const flush = () => {
    const text = paragraph.join('\n').trim()
    if (text) blocks.push({ type: 'paragraph', text })
    paragraph = []
  }

  let i = 0
  while (i < lines.length) {
    const line = lines[i].trim()

    if (line.startsWith('```')) {
      flush()
      const buffer = []
      i += 1
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        buffer.push(lines[i])
        i += 1
      }
      i += 1
      blocks.push({ type: 'code', text: buffer.join('\n') })
      continue
    }

    if (!line) {
      flush()
      i += 1
      continue
    }

    const heading = line.match(/^(#{1,6})\s+(.*)$/)
    if (heading) {
      flush()
      blocks.push({ type: 'heading', text: heading[2] })
      i += 1
      continue
    }

    if (/^[-*+]\s+/.test(line)) {
      flush()
      const items = []
      while (i < lines.length) {
        const match = lines[i].trim().match(/^[-*+]\s+(.*)$/)
        if (!match) break
        items.push(match[1])
        i += 1
      }
      blocks.push({ type: 'bullets', items })
      continue
    }

    if (/^\d+[.)]\s+/.test(line)) {
      flush()
      const items = []
      while (i < lines.length) {
        const match = lines[i].trim().match(/^\d+[.)]\s+(.*)$/)
        if (!match) break
        items.push(match[1])
        i += 1
      }
      blocks.push({ type: 'numbers', items })
      continue
    }

    paragraph.push(line)
    i += 1
  }
  flush()
  return blocks
}

function ArticleBody({ source }) {
  const blocks = useMemo(() => splitMarkdown(source), [source])
  if (blocks.length === 0) {
    return (
      <p className="text-sm text-forest-500">
        This article has no body text recorded yet — the stored body field is empty.
      </p>
    )
  }
  return (
    <div className="space-y-4">
      {blocks.map((block, index) => {
        if (block.type === 'heading') {
          return (
            <h2 key={`b-${index}`} className="text-lg font-semibold text-forest-900">
              {renderInline(block.text, `h-${index}`)}
            </h2>
          )
        }
        if (block.type === 'bullets') {
          return (
            <ul key={`b-${index}`} className="list-disc space-y-1 pl-5 text-sm leading-relaxed text-forest-700">
              {block.items.map((item, j) => (
                <li key={`li-${index}-${j}`}>{renderInline(item, `li-${index}-${j}`)}</li>
              ))}
            </ul>
          )
        }
        if (block.type === 'numbers') {
          return (
            <ol key={`b-${index}`} className="list-decimal space-y-1 pl-5 text-sm leading-relaxed text-forest-700">
              {block.items.map((item, j) => (
                <li key={`ol-${index}-${j}`}>{renderInline(item, `ol-${index}-${j}`)}</li>
              ))}
            </ol>
          )
        }
        if (block.type === 'code') {
          return (
            <pre key={`b-${index}`} className="overflow-x-auto rounded-lg border border-forest-100 bg-cream-50 p-3 text-xs text-forest-800">
              {block.text}
            </pre>
          )
        }
        return (
          <p key={`b-${index}`} className="whitespace-pre-line text-sm leading-relaxed text-forest-700">
            {renderInline(block.text, `p-${index}`)}
          </p>
        )
      })}
    </div>
  )
}

/* ------------------------------------------------------------------- page */

export default function ArticleDetail() {
  const { id } = useParams()
  const toast = useToast()
  const [bookmarked, setBookmarked] = useState(false)
  const [toggleBusy, setToggleBusy] = useState(false)

  const articleRes = useApi(() => learning.articles.get(id), [id])
  const article = articleRes.data

  useEffect(() => {
    setBookmarked(Boolean(article?.is_bookmarked))
  }, [article])

  const relatedRes = useApi(
    () => learning.articles.list({ category: article?.category, ordering: '-created_at', page_size: 6 }),
    [article?.id, article?.category],
    { skip: !article },
  )
  const related = (relatedRes.data?.results ?? []).filter((row) => String(row.id) !== String(article?.id))

  async function toggleBookmark() {
    if (!article) return
    setToggleBusy(true)
    try {
      const result = await learning.toggleBookmark(article.id)
      const next = Boolean(result?.bookmarked)
      setBookmarked(next)
      toast.success(next ? 'Saved to your bookmarks.' : 'Removed from your bookmarks.')
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setToggleBusy(false)
    }
  }

  if (articleRes.loading) {
    return (
      <div>
        <PageHeader
          title="Article"
          breadcrumbs={[{ label: 'Learning Center', to: '/learning' }, { label: 'Loading…' }]}
        />
        <Loading label="Loading article…" rows={6} />
      </div>
    )
  }

  if (articleRes.error) {
    const notFound = articleRes.error.status === 404
    return (
      <div>
        <PageHeader
          title={notFound ? 'Article not found' : 'Could not open this article'}
          description={
            notFound
              ? 'The learning API returned 404 for this address, so no published article exists with it.'
              : 'The learning API refused this request. The message below is the server’s own answer.'
          }
          breadcrumbs={[{ label: 'Learning Center', to: '/learning' }, { label: notFound ? 'Not found' : 'Error' }]}
          actions={
            <LinkButton to="/learning" variant="secondary" icon={ChevronLeft}>
              Back to Learning Center
            </LinkButton>
          }
        />
        {notFound ? (
          <EmptyState
            icon={FileQuestion}
            title={`No article “${id}”`}
            message="Unpublished and deleted articles are both reported as 404 by the API, so this link may be out of date or the article may not be published yet."
            action={
              <Button variant="secondary" icon={RefreshCw} onClick={articleRes.reload}>
                Try again
              </Button>
            }
          />
        ) : (
          <ErrorState error={articleRes.error} onRetry={articleRes.reload} />
        )}
      </div>
    )
  }

  return (
    <div>
      <PageHeader
        title={article.title}
        description={`${article.category_display || CATEGORY_LABELS[article.category] || article.category}${
          article.crop ? ` · ${article.crop}` : ''
        }`}
        breadcrumbs={[
          { label: 'Learning Center', to: '/learning' },
          { label: article.category_display || CATEGORY_LABELS[article.category] || article.category, to: '/learning' },
          { label: article.title },
        ]}
        actions={
          <>
            <LinkButton to="/learning" variant="secondary" icon={ChevronLeft}>
              Back to Learning Center
            </LinkButton>
            <Button
              variant={bookmarked ? 'primary' : 'secondary'}
              icon={bookmarked ? BookmarkCheck : Bookmark}
              onClick={toggleBookmark}
              loading={toggleBusy}
              aria-pressed={bookmarked}
            >
              {bookmarked ? 'Saved' : 'Bookmark'}
            </Button>
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card
            title="Article body"
            subtitle="Published as stored in AgriSathi — markdown text, rendered without editing the content."
          >
            <ArticleBody source={article.body_markdown} />
          </Card>

          {article.reading_note && (
            <div className="mt-4 flex items-start gap-2 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-800">
              <Lightbulb size={16} className="mt-0.5 shrink-0 text-harvest-600" aria-hidden="true" />
              <p>{article.reading_note}</p>
            </div>
          )}

          {relatedRes.error ? (
            <div className="mt-4">
              <ErrorState compact error={relatedRes.error} onRetry={relatedRes.reload} />
            </div>
          ) : (
            related.length > 0 && (
              <Card
                title={`More in ${article.category_display || CATEGORY_LABELS[article.category] || article.category}`}
                className="mt-4"
              >
                <ul className="divide-y divide-forest-100">
                  {related.map((row) => (
                    <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                      <Link to={`/learning/${row.id}`} className="min-w-0 flex-1 text-sm font-medium text-forest-800 hover:underline">
                        {row.title}
                      </Link>
                      <span className="flex items-center gap-3 text-xs text-forest-500">
                        <span className="inline-flex items-center gap-1">
                          <Eye size={13} aria-hidden="true" /> {row.views ?? 0}
                        </span>
                        <span>{dateOnly(row.created_at)}</span>
                      </span>
                    </li>
                  ))}
                </ul>
              </Card>
            )
          )}
        </div>

        <aside className="space-y-4">
          <Card title="Details">
            <dl className="space-y-3 text-sm">
              <div className="flex items-start justify-between gap-3">
                <dt className="flex items-center gap-1.5 text-forest-500">
                  <Layers size={14} aria-hidden="true" /> Category
                </dt>
                <dd className="text-right font-medium text-forest-800">
                  {article.category_display || CATEGORY_LABELS[article.category] || article.category}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="flex items-center gap-1.5 text-forest-500">
                  <Languages size={14} aria-hidden="true" /> Language
                </dt>
                <dd className="text-right font-medium text-forest-800">
                  {LANGUAGE_LABELS[article.language] || article.language || '—'}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="flex items-center gap-1.5 text-forest-500">
                  <BookOpen size={14} aria-hidden="true" /> Level
                </dt>
                <dd className="text-right font-medium text-forest-800">
                  {article.difficulty_display || article.difficulty || '—'}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="flex items-center gap-1.5 text-forest-500">
                  <User size={14} aria-hidden="true" /> Author
                </dt>
                <dd className="text-right font-medium text-forest-800">{article.author || 'No author recorded'}</dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="flex items-center gap-1.5 text-forest-500">
                  <CalendarDays size={14} aria-hidden="true" /> Published on
                </dt>
                <dd className="text-right font-medium text-forest-800">{dateTime(article.created_at)}</dd>
              </div>
              {article.updated_at && article.updated_at !== article.created_at && (
                <div className="flex items-start justify-between gap-3">
                  <dt className="flex items-center gap-1.5 text-forest-500">
                    <CalendarDays size={14} aria-hidden="true" /> Last edited
                  </dt>
                  <dd className="text-right font-medium text-forest-800">{dateTime(article.updated_at)}</dd>
                </div>
              )}
              <div className="flex items-start justify-between gap-3">
                <dt className="flex items-center gap-1.5 text-forest-500">
                  <Eye size={14} aria-hidden="true" /> Server views
                </dt>
                <dd className="text-right font-medium text-forest-800">
                  {article.views ?? 0}
                  <span className="block text-xs font-normal text-forest-500">
                    Counted by the API on every article open (this one included).
                  </span>
                </dd>
              </div>
            </dl>

            <div className="mt-4 flex flex-wrap gap-1.5">
              <Badge tone={article.published ? 'success' : 'warning'}>
                {article.published ? 'Published' : 'Unpublished'}
              </Badge>
              {article.crop && <Badge tone="neutral">{article.crop}</Badge>}
              <Badge tone={bookmarked ? 'info' : 'neutral'}>{bookmarked ? 'Bookmarked' : 'Not bookmarked'}</Badge>
            </div>
          </Card>

          <Card title="Source">
            {article.source_reference ? (
              <>
                <a
                  href={article.source_reference}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-secondary inline-flex items-center gap-1.5 text-sm"
                >
                  Open official source <ExternalLink size={14} aria-hidden="true" />
                </a>
                <p className="mt-2 break-all text-xs text-forest-500">{article.source_reference}</p>
              </>
            ) : (
              <p className="text-sm text-forest-600">
                No source reference is recorded for this article — the learning serializer returns an empty
                <span className="font-mono"> source_reference</span>. Treat the guidance as general advice and confirm it
                with your local KVK or agriculture department.
              </p>
            )}
            <p className="mt-3 border-t border-forest-100 pt-3 text-xs text-forest-500">
              AgriSathi does not add a separate “verified” flag to articles; the fields above are exactly what the learning
              API exposes for this record.
            </p>
          </Card>
        </aside>
      </div>
    </div>
  )
}
