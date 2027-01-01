import { useMemo, useState } from 'react'
import { CalendarClock, IndianRupee, RefreshCw, TrendingUp } from 'lucide-react'
import { marketPrices } from '../services'
import { api, unwrapList } from '../services/api'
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
  StatCard,
  Table,
  Tabs,
  TextInput,
} from '../components/ui'
import { QUANTITY_UNITS } from '../utils/constants'
import { dateOnly, dateTime, errorMessage, money, relativeTime } from '../utils/format'

const ORDERING_OPTIONS = [
  { value: '-obs_date', label: 'Observation date (newest first)' },
  { value: 'obs_date', label: 'Observation date (oldest first)' },
  { value: '-modal_price', label: 'Modal price (high to low)' },
  { value: 'modal_price', label: 'Modal price (low to high)' },
]

const VIEW_TABS = [
  { value: 'all', label: 'All observations' },
  { value: 'latest', label: 'Latest per mandi' },
]

function isAfter(a, b) {
  if (!a) return false
  if (!b) return true
  return new Date(a).getTime() > new Date(b).getTime()
}

export default function MandiPrices() {
  const toast = useToast()
  const [refreshing, setRefreshing] = useState(false)

  const list = useList(
    ({ page, page_size, search, ...f }) => {
      const params = {
        page,
        page_size,
        // Backend: market is a partial (icontains) match; crop and state must be exact names.
        market: search || undefined,
        crop: f.crop || undefined,
        state: f.state || undefined,
        unit: f.unit || undefined,
        obs_date_from: f.date_from || undefined,
        obs_date_to: f.date_to || undefined,
        ordering: f.ordering || '-obs_date',
      }
      const request =
        f.view === 'latest' ? marketPrices.latest(params) : marketPrices.list(params)
      return Promise.resolve(request).then(unwrapList)
    },
    { initialFilters: { ordering: '-obs_date' }, pageSize: 20 },
  )

  const rows = list.rows
  const stats = useMemo(() => {
    const live = rows.filter((r) => !r.is_sample_data).length
    let newestObs = null
    let lastUpdated = null
    rows.forEach((r) => {
      if (r.obs_date && (!newestObs || r.obs_date > newestObs)) newestObs = r.obs_date
      if (isAfter(r.last_updated, lastUpdated)) lastUpdated = r.last_updated
    })
    return { live, sample: rows.length - live, newestObs, lastUpdated }
  }, [rows])

  async function refreshLivePrices() {
    setRefreshing(true)
    try {
      const { data } = await api.post('/market-prices/refresh/', {
        crop: list.filters.crop || '',
        state: list.filters.state || '',
      })
      const fetched = Number(data?.fetched ?? 0)
      if (fetched > 0) toast.success(`Fetched ${fetched} live price${fetched === 1 ? '' : 's'} from agmarknet.`)
      else toast.info('The live feed returned no new prices for this filter.')
      list.reload()
    } catch (err) {
      toast.error(errorMessage(err, 'Live price refresh failed.'))
    } finally {
      setRefreshing(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Mandi Prices"
        description="Crop prices recorded at mandi/market yards. Every row shows its data source — sample rows are never presented as live."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Mandi Prices' }]}
        actions={
          <Button variant="secondary" icon={RefreshCw} loading={refreshing} onClick={refreshLivePrices}>
            Refresh live prices
          </Button>
        }
      />

      <div className="mb-4 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700">
        Prices are mandi observations, not live trades. Rows tagged{' '}
        <Badge tone="warning">Sample data</Badge> come from AgriSathi&apos;s bundled seed and are{' '}
        <strong>not</strong> live feed prices; only rows tagged <Badge tone="success">Live feed</Badge>{' '}
        were fetched from agmarknet.
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Sample vs live" value={rows.length ? `${stats.sample} sample · ${stats.live} live` : '—'} icon={TrendingUp} tone="harvest" />
        <StatCard label="Newest observation" value={stats.newestObs ? dateOnly(stats.newestObs) : '—'} icon={CalendarClock} />
        <StatCard
          label="Last update"
          value={stats.lastUpdated ? relativeTime(stats.lastUpdated) : '—'}
          icon={RefreshCw}
          tone="earth"
          hint={stats.lastUpdated ? dateTime(stats.lastUpdated) : undefined}
        />
        <StatCard label="Prices shown in" value="₹ per unit" icon={IndianRupee} />
      </div>

      <Card
        title="Price search"
        action={<SearchBox value={list.search} onChange={list.setSearch} placeholder="Search mandi/market name…" className="w-64" />}
      >
        <Tabs
          tabs={VIEW_TABS}
          active={list.filters.view === 'latest' ? 'latest' : 'all'}
          onChange={(v) => list.setFilter('view', v === 'all' ? '' : v)}
        />
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Crop (exact name)" htmlFor="mp-crop" hint="Mandi prices are filtered by exact crop name.">
            <TextInput
              id="mp-crop"
              value={list.filters.crop || ''}
              onChange={(e) => list.setFilter('crop', e.target.value)}
              placeholder="e.g. Onion"
            />
          </Field>
          <Field label="State (exact name)" htmlFor="mp-state">
            <TextInput
              id="mp-state"
              value={list.filters.state || ''}
              onChange={(e) => list.setFilter('state', e.target.value)}
              placeholder="e.g. Maharashtra"
            />
          </Field>
          <Field label="Unit" htmlFor="mp-unit">
            <Select
              id="mp-unit"
              value={list.filters.unit || ''}
              onChange={(e) => list.setFilter('unit', e.target.value)}
              placeholder="All units"
              options={QUANTITY_UNITS}
            />
          </Field>
          <Field label="From date" htmlFor="mp-from">
            <TextInput id="mp-from" type="date" value={list.filters.date_from || ''} onChange={(e) => list.setFilter('date_from', e.target.value)} />
          </Field>
          <Field label="To date" htmlFor="mp-to">
            <TextInput id="mp-to" type="date" value={list.filters.date_to || ''} onChange={(e) => list.setFilter('date_to', e.target.value)} />
          </Field>
          <Field label="Order by" htmlFor="mp-order">
            <Select id="mp-order" value={list.filters.ordering || '-obs_date'} onChange={(e) => list.setFilter('ordering', e.target.value)} options={ORDERING_OPTIONS} />
          </Field>
        </div>

        {list.loading ? (
          <Loading label="Loading mandi prices…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={TrendingUp}
            title="No prices match your filters"
            message="Try widening the date range, clearing the crop/state filters, or refreshing the live agmarknet feed."
            action={
              <Button icon={RefreshCw} loading={refreshing} onClick={refreshLivePrices}>
                Refresh live prices
              </Button>
            }
          />
        ) : (
          <>
            <Table
              columns={[
                { key: 'crop_name', header: 'Crop', render: (r) => <span className="font-semibold text-forest-900">{r.crop_name}</span> },
                {
                  key: 'market',
                  header: 'Mandi',
                  render: (r) => (
                    <div>
                      <p className="text-forest-800">{r.market}</p>
                      <p className="text-xs text-forest-500">
                        {[r.district, r.state].filter(Boolean).join(', ')}
                      </p>
                    </div>
                  ),
                },
                { key: 'obs_date', header: 'Obs date', render: (r) => dateOnly(r.obs_date) },
                { key: 'min_price', header: 'Min', align: 'right', render: (r) => money(r.min_price, { compact: true }) },
                { key: 'max_price', header: 'Max', align: 'right', render: (r) => money(r.max_price, { compact: true }) },
                {
                  key: 'modal_price',
                  header: 'Modal',
                  align: 'right',
                  render: (r) => <span className="font-semibold text-forest-900">{money(r.modal_price, { compact: true })}</span>,
                },
                { key: 'unit', header: 'Unit', render: (r) => r.unit },
                {
                  key: 'source',
                  header: 'Data source',
                  render: (r) => (
                    <span className="inline-flex items-center gap-1.5">
                      {r.is_sample_data ? <Badge tone="warning">Sample data</Badge> : <Badge tone="success">Live feed</Badge>}
                      <span className="text-xs text-forest-500">{r.source}</span>
                    </span>
                  ),
                },
                {
                  key: 'last_updated',
                  header: 'Last updated',
                  render: (r) => (
                    <span title={r.last_updated ? dateTime(r.last_updated) : undefined} className="text-sm text-forest-600">
                      {r.last_updated ? relativeTime(r.last_updated) : '—'}
                    </span>
                  ),
                },
              ]}
              rows={rows}
            />
            <Pagination page={list.page} next={list.next} previous={list.previous} onPage={list.setPage} count={list.count} />
          </>
        )}
      </Card>
    </div>
  )
}
