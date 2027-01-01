import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { BookOpen, Bookmark, BookmarkCheck, ExternalLink, Eye, RotateCcw, RefreshCw } from 'lucide-react'
import { learning } from '../services'
import { useList } from '../hooks/useList'
import { useToast } from '../context/ToastContext'
import { SearchBox } from '../layouts/AppLayout'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Loading,
  PageHeader,
  Pagination,
  Select,
  Tabs,
  TextInput,
} from '../components/ui'
import { LANGUAGES, LEARNING_CATEGORIES } from '../utils/constants'
import { dateOnly, errorMessage } from '../utils/format'

const LANGUAGE_LABELS = LANGUAGES.reduce((acc, opt) => ({ ...acc, [opt.value]: opt.label }), {})

/** Every value here is in learning/views.py _ALLOWED_ORDERING. */
const ORDERING_OPTIONS = [
  { value: '-created_at', label: 'Newest first' },
  { value: 'created_at', label: 'Oldest first' },
  { value: '-views', label: 'Most read' },
  { value: 'views', label: 'Least read' },
  { value: 'title', label: 'Title A–Z' },
  { value: '-title', label: 'Title Z–A' },
]

const TABS = [
  { value: 'all', label: 'All articles' },
  { value: 'saved', label: 'My saved articles' },
]

/** Markdown body shown as a plain-text preview line — no invented summary. */
function plainExcerpt(markdown, limit = 180) {
  const text = String(markdown ?? '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/[*_`>#]/g, ' ')
    .replace(/^\s*[-+]\s+/gm, '')
    .replace(/\s+/g, ' ')
    .trim()
  if (!text) return ''
  return text.length > limit ? `${text.slice(0, limit).trimEnd()}…` : text
}

function ArticleCard({ article, bookmarked, busy, onToggle }) {
  const excerpt = plainExcerpt(article.body_markdown)
  return (
    <article className="card flex h-full flex-col gap-3">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-base font-semibold text-forest-900">
            <Link to={`/learning/${article.id}`} className="hover:underline">
              {article.title}
            </Link>
          </h3>
          <p className="mt-0.5 text-xs text-forest-500">
            {article.category_display || article.category}
            {article.crop ? ` · ${article.crop}` : ''}
            {article.language ? ` · ${LANGUAGE_LABELS[article.language] || article.language}` : ''}
          </p>
        </div>
        <Badge tone="neutral">{article.difficulty_display || article.difficulty}</Badge>
      </header>

      <p className="text-sm text-forest-600">{excerpt || 'No body text recorded for this article.'}</p>

      <footer className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-forest-100 pt-3">
        <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-forest-500">
          <span>{dateOnly(article.created_at)}</span>
          <span className="inline-flex items-center gap-1" title="Views counted by the server on each article open">
            <Eye size={13} aria-hidden="true" /> {article.views ?? 0}
          </span>
          {article.source_reference && (
            <a
              href={article.source_reference}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-forest-600 hover:underline"
            >
              Source <ExternalLink size={12} aria-hidden="true" />
            </a>
          )}
        </span>
        <span className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onToggle(article)}
            disabled={busy}
            aria-label={bookmarked ? `Remove bookmark from ${article.title}` : `Bookmark ${article.title}`}
            aria-pressed={bookmarked}
            className={`rounded-lg border p-2 transition ${
              bookmarked
                ? 'border-forest-200 bg-forest-50 text-forest-700'
                : 'border-forest-200 bg-white text-forest-400 hover:bg-forest-50 hover:text-forest-700'
            }`}
          >
            {bookmarked ? <BookmarkCheck size={16} /> : <Bookmark size={16} />}
          </button>
          <Link to={`/learning/${article.id}`} className="btn-secondary px-3 py-1.5 text-xs">
            Read
          </Link>
        </span>
      </footer>
    </article>
  )
}

export default function Learning() {
  const toast = useToast()
  const [pendingId, setPendingId] = useState(null)
  const [bookmarkOverrides, setBookmarkOverrides] = useState({})

  // The bookmarks endpoint accepts only `category` (+ pagination), so params it does
  // not implement are never sent to it — what you see filtered is what really ran.
  const list = useList(
    ({ tab, search, language, crop, ordering, ...shared }) =>
      tab === 'saved'
        ? learning.bookmarks.list(shared)
        : learning.articles.list({ ...shared, search, language, crop, ordering }),
    { initialFilters: { tab: 'all', ordering: '-created_at' }, pageSize: 12 },
  )

  const isSavedTab = list.filters.tab === 'saved'
  const rows = useMemo(
    () => (isSavedTab ? list.rows.map((bookmark) => bookmark.article).filter(Boolean) : list.rows),
    [isSavedTab, list.rows],
  )

  async function toggleBookmark(article) {
    setPendingId(article.id)
    try {
      const result = await learning.toggleBookmark(article.id)
      const bookmarked = Boolean(result?.bookmarked)
      setBookmarkOverrides((prev) => ({ ...prev, [article.id]: bookmarked }))
      toast.success(bookmarked ? 'Saved to your bookmarks.' : 'Removed from your bookmarks.')
      // The saved list is a server-side collection, so it must be re-read after removal.
      if (isSavedTab) list.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setPendingId(null)
    }
  }

  function switchTab(value) {
    list.setFilter('tab', value)
  }

  function clearFilters() {
    list.setSearch('')
    list.setFilterBatch({ category: '', language: '', crop: '', ordering: '-created_at' })
  }

  const filtersActive = Boolean(
    list.filters.category ||
      (!isSavedTab && (list.search || list.filters.language || list.filters.crop)),
  )

  return (
    <div>
      <PageHeader
        title="Learning Center"
        description="Extension-style agronomy articles published in AgriSathi. Search, filter and save what you want to revisit."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Learning Center' }]}
        actions={
          <Button variant="secondary" icon={RefreshCw} onClick={list.reload}>
            Refresh
          </Button>
        }
      />

      <Card className="mb-6">
        <Tabs tabs={TABS} active={list.filters.tab || 'all'} onChange={switchTab} />

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {!isSavedTab && (
            <div>
              <SearchBox value={list.search} onChange={list.setSearch} placeholder="Search title or body…" />
              <p className="mt-1 text-xs text-forest-500">Matches the article title and body text.</p>
            </div>
          )}
          <Field label="Category" htmlFor="learning-category">
            <Select
              id="learning-category"
              value={list.filters.category || ''}
              onChange={(e) => list.setFilter('category', e.target.value)}
              placeholder="All categories"
              options={LEARNING_CATEGORIES}
            />
          </Field>
          {!isSavedTab && (
            <Field label="Language" htmlFor="learning-language">
              <Select
                id="learning-language"
                value={list.filters.language || ''}
                onChange={(e) => list.setFilter('language', e.target.value)}
                placeholder="All languages"
                options={LANGUAGES}
              />
            </Field>
          )}
          {!isSavedTab && (
            <Field label="Crop" htmlFor="learning-crop" hint="Exact crop name as stored, e.g. Rice.">
              <TextInput
                id="learning-crop"
                value={list.filters.crop || ''}
                onChange={(e) => list.setFilter('crop', e.target.value)}
                placeholder="e.g. Cotton"
              />
            </Field>
          )}
          {isSavedTab && (
            <p className="self-center text-xs text-forest-500">
              Your saved list is served by <code className="font-mono">/learning/bookmarks/</code>, which only accepts a
              category filter — search, language, crop and sorting apply to the all-articles list.
            </p>
          )}
        </div>

        <div className="mt-4 flex flex-wrap items-end gap-3">
          {!isSavedTab && (
            <Field label="Sort by" htmlFor="learning-ordering" className="w-56">
              <Select
                id="learning-ordering"
                value={list.filters.ordering || '-created_at'}
                onChange={(e) => list.setFilter('ordering', e.target.value)}
                options={ORDERING_OPTIONS}
              />
            </Field>
          )}
          <Button variant="ghost" icon={RotateCcw} onClick={clearFilters} disabled={!filtersActive}>
            Clear filters
          </Button>
          <span className="ml-auto text-xs text-forest-500">
            {list.loading ? 'Loading…' : `${list.count} ${isSavedTab ? 'saved article' : 'article'}${list.count === 1 ? '' : 's'}`}
          </span>
        </div>
      </Card>

      <Card title={isSavedTab ? 'Your saved articles' : 'Published articles'}>
        {list.loading ? (
          <Loading label="Loading articles…" rows={4} />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={BookOpen}
            title={
              isSavedTab
                ? 'No saved articles yet'
                : filtersActive
                  ? 'No articles match these filters'
                  : 'No articles published yet'
            }
            message={
              isSavedTab
                ? 'Use the bookmark button on any article and it will appear here.'
                : filtersActive
                  ? 'Try another category, language, crop or search term.'
                  : 'Staff-published extension articles will appear here as soon as they are published.'
            }
            action={
              isSavedTab ? (
                <Button variant="secondary" onClick={() => switchTab('all')}>
                  Browse all articles
                </Button>
              ) : filtersActive ? (
                <Button variant="secondary" icon={RotateCcw} onClick={clearFilters}>
                  Clear filters
                </Button>
              ) : (
                <Button variant="secondary" icon={RefreshCw} onClick={list.reload}>
                  Reload articles
                </Button>
              )
            }
          />
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {rows.map((article) => (
                <ArticleCard
                  key={article.id}
                  article={article}
                  bookmarked={bookmarkOverrides[article.id] ?? Boolean(article.is_bookmarked)}
                  busy={pendingId === article.id}
                  onToggle={toggleBookmark}
                />
              ))}
            </div>
            <Pagination
              page={list.page}
              next={list.next}
              previous={list.previous}
              count={list.count}
              onPage={list.setPage}
            />
            <p className="mt-4 text-xs text-forest-500">
              Page {list.page} shows {rows.length} of {list.count} record{list.count === 1 ? '' : 's'}. Prev/Next follow the
              server&rsquo;s own pagination links.
            </p>
          </>
        )}
      </Card>
    </div>
  )
}
