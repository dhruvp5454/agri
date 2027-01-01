import { useMemo, useState } from 'react'
import { ExternalLink, Landmark, RefreshCw, ShieldCheck } from 'lucide-react'
import { schemes } from '../services'
import { useApi, useDebounced } from '../hooks/useApi'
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
  Select,
  TextInput,
} from '../components/ui'
import { SCHEME_CATEGORIES } from '../utils/constants'
import { dateOnly } from '../utils/format'

function toList(value) {
  if (!value) return []
  return value
    .split('\n')
    .map((line) => line.replace(/^[-*•]\s*/, '').trim())
    .filter(Boolean)
}

function SchemeCard({ scheme }) {
  const documents = toList(scheme.required_documents)
  const steps = toList(scheme.application_steps)
  const scopeLabel = scheme.is_all_india ? 'All India' : scheme.state_scope

  return (
    <article className="card flex h-full flex-col gap-3">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-base font-semibold text-forest-900">{scheme.name}</h3>
          <p className="mt-0.5 text-xs text-forest-500">
            {scheme.short_code ? `${scheme.short_code} · ` : ''}
            {scheme.ministry || 'Government of India'}
          </p>
        </div>
        <Badge tone="info">{scheme.category_display || scheme.category}</Badge>
      </header>

      <div className="flex flex-wrap gap-1.5">
        <Badge tone="neutral">{scopeLabel}</Badge>
        <Badge tone={scheme.is_all_india ? 'success' : 'warning'}>
          {scheme.is_all_india ? 'All-India scheme' : 'State-specific'}
        </Badge>
      </div>

      <p className="whitespace-pre-line text-sm text-forest-700">{scheme.description}</p>

      <dl className="space-y-2 text-sm">
        {scheme.eligibility && (
          <div>
            <dt className="font-semibold text-forest-800">Eligibility</dt>
            <dd className="mt-0.5 whitespace-pre-line text-forest-600">{scheme.eligibility}</dd>
          </div>
        )}
        {scheme.benefits && (
          <div>
            <dt className="font-semibold text-forest-800">Benefits</dt>
            <dd className="mt-0.5 whitespace-pre-line text-forest-600">{scheme.benefits}</dd>
          </div>
        )}
        {documents.length > 0 && (
          <div>
            <dt className="font-semibold text-forest-800">Documents required</dt>
            <dd className="mt-1">
              <ul className="list-disc space-y-0.5 pl-5 text-forest-600">
                {documents.map((doc, i) => (
                  <li key={i}>{doc}</li>
                ))}
              </ul>
            </dd>
          </div>
        )}
        {steps.length > 0 && (
          <div>
            <dt className="font-semibold text-forest-800">How to apply</dt>
            <dd className="mt-1">
              <ol className="list-decimal space-y-0.5 pl-5 text-forest-600">
                {steps.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ol>
            </dd>
          </div>
        )}
      </dl>

      <div className="rounded-lg border border-cream-300 bg-cream-50 px-3 py-2">
        <p className="flex items-start gap-2 text-xs text-forest-700">
          <ShieldCheck size={14} className="mt-0.5 shrink-0 text-forest-600" aria-hidden="true" />
          <span>{scheme.disclaimer}</span>
        </p>
      </div>

      <footer className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-forest-100 pt-3">
        <span className="text-xs text-forest-500">Verified against source on {dateOnly(scheme.source_verified_on)}</span>
        <a
          href={scheme.official_url}
          target="_blank"
          rel="noopener noreferrer"
          className="btn-primary inline-flex items-center gap-1.5 text-sm"
        >
          Official site <ExternalLink size={14} aria-hidden="true" />
        </a>
      </footer>
    </article>
  )
}

export default function Schemes() {
  const [query, setQuery] = useState('')
  const debouncedQuery = useDebounced(query, 350)
  const [category, setCategory] = useState('')
  const [state, setState] = useState('')

  const params = useMemo(
    () => ({ search: debouncedQuery || undefined, category: category || undefined, state: state || undefined, page_size: 100 }),
    [debouncedQuery, category, state],
  )
  const listRes = useApi(() => schemes.list(params), [params])
  const rows = listRes.data?.results ?? []

  function resetFilters() {
    setQuery('')
    setCategory('')
    setState('')
  }

  const filtersActive = Boolean(query || category || state)

  return (
    <div>
      <PageHeader
        title="Government Schemes"
        description="Curated central and state schemes for credit, subsidy, insurance and income support — each checked against its official source."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Government Schemes' }]}
        actions={
          <Button variant="secondary" icon={RefreshCw} onClick={listRes.reload}>
            Refresh
          </Button>
        }
      />

      <div className="mb-6 flex items-start gap-2 rounded-xl2 border border-harvest-400/40 bg-cream-100 px-4 py-3 text-sm text-forest-800">
        <Landmark size={18} className="mt-0.5 shrink-0 text-harvest-600" aria-hidden="true" />
        <p>
          AgriSathi lists scheme details verified against official sources, but it is not a government portal.
          <strong> Always confirm eligibility and apply through the official authority</strong> — listing here is
          for information only and does not guarantee approval or benefit.
        </p>
      </div>

      <Card
        title="Browse schemes"
        action={<SearchBox value={query} onChange={setQuery} placeholder="Search name or code…" className="w-56" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Category">
            <Select value={category} onChange={(e) => setCategory(e.target.value)} placeholder="All categories" options={SCHEME_CATEGORIES} />
          </Field>
          <Field label="State" hint="All-India schemes always appear; enter your state to see local ones.">
            <TextInput value={state} onChange={(e) => setState(e.target.value)} placeholder="e.g. Gujarat" />
          </Field>
          <div className="flex items-end">
            <Button variant="secondary" onClick={resetFilters} disabled={!filtersActive}>
              Clear filters
            </Button>
          </div>
        </div>

        {listRes.loading ? (
          <Loading label="Loading schemes…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Landmark}
            title={filtersActive ? 'No schemes match your filters' : 'No schemes published yet'}
            message={
              filtersActive
                ? 'Try a different category, state or search term.'
                : 'Verified government schemes will appear here once they are published.'
            }
            action={filtersActive ? <Button variant="secondary" onClick={resetFilters}>Clear filters</Button> : undefined}
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {rows.map((scheme) => (
              <SchemeCard key={scheme.id} scheme={scheme} />
            ))}
          </div>
        )}
      </Card>
    </div>
  )
}
