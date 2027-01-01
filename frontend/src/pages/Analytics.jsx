import { useMemo, useState } from 'react'
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  ArrowDownLeft,
  ArrowUpRight,
  CalendarDays,
  Layers,
  RefreshCw,
  RotateCcw,
  Scale,
  Wallet,
} from 'lucide-react'
import { analytics, farms } from '../services'
import { api, buildQuery } from '../services/api'
import { useApi } from '../hooks/useApi'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  LinkButton,
  Loading,
  PageHeader,
  Select,
  StatCard,
  Table,
  TextInput,
} from '../components/ui'
import { EXPENSE_CATEGORIES, INCOME_CATEGORIES } from '../utils/constants'
import { dateTime, money } from '../utils/format'

const CATEGORY_LABELS = [...INCOME_CATEGORIES, ...EXPENSE_CATEGORIES].reduce(
  (acc, opt) => ({ ...acc, [opt.value]: opt.label }),
  {},
)

const MONTH_OPTIONS = [
  { value: '6', label: 'Last 6 months' },
  { value: '12', label: 'Last 12 months' },
  { value: '24', label: 'Last 24 months' },
]

const SERIES_COLORS = {
  income: '#2a5030', // forest-700
  expense: '#cb6e17', // harvest-600
  net: '#8b8d33', // olive-500
}

/** Local-time yyyy-mm-dd so presets never drift a day across time zones. */
function ymd(date) {
  const d = new Date(date)
  if (Number.isNaN(d.getTime())) return ''
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const PERIOD_PRESETS = [
  {
    key: 'last30',
    label: 'Last 30 days',
    range: () => {
      const to = new Date()
      const from = new Date()
      from.setDate(from.getDate() - 29)
      return { dateFrom: ymd(from), dateTo: ymd(to) }
    },
  },
  {
    key: 'thisYear',
    label: 'This calendar year',
    range: () => {
      const now = new Date()
      return { dateFrom: ymd(new Date(now.getFullYear(), 0, 1)), dateTo: ymd(now) }
    },
  },
  {
    key: 'lastYear',
    label: 'Last calendar year',
    range: () => {
      const year = new Date().getFullYear() - 1
      return { dateFrom: ymd(new Date(year, 0, 1)), dateTo: ymd(new Date(year, 11, 31)) }
    },
  },
]

/** Backend month buckets are "yyyy-mm"; render them as "Mar 26" without guessing. */
function monthLabel(key) {
  const [year, month] = String(key ?? '').split('-')
  const d = new Date(Number(year), Number(month) - 1, 1)
  if (Number.isNaN(d.getTime())) return String(key ?? '—')
  return d.toLocaleDateString('en-IN', { month: 'short', year: '2-digit' })
}

function NetCell({ value }) {
  const numeric = Number(value ?? 0)
  return (
    <span className={`font-semibold tabular-nums ${numeric < 0 ? 'text-red-700' : 'text-forest-700'}`}>
      {money(value)}
    </span>
  )
}

export default function Analytics() {
  const [farm, setFarm] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [months, setMonths] = useState('12')

  const scope = useMemo(
    () => ({
      farm: farm || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
    }),
    [farm, dateFrom, dateTo],
  )

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const summaryRes = useApi(() => analytics.summary(scope), [scope])
  // The shared analytics.monthly()/yearly() helpers only forward `months`, but both
  // views scope by farm/date_from/date_to, so these two calls go through `api` directly
  // to keep every panel on the dashboard filtered by the exact same period.
  const monthlyRes = useApi(
    () => api.get(`/analytics/monthly/?${buildQuery({ ...scope, months })}`).then((r) => r.data),
    [scope, months],
  )
  const byFarmRes = useApi(() => analytics.byFarm(scope), [scope])
  const byCropRes = useApi(() => analytics.byCrop(scope), [scope])
  const yearlyRes = useApi(() => api.get(`/analytics/yearly/?${buildQuery(scope)}`).then((r) => r.data), [scope])

  const farmOptions = farmsRes.data?.results ?? []
  const summary = summaryRes.data
  const transactionCount = Number(summary?.transaction_count ?? 0)
  const categories = summary?.by_category ?? []
  const farmRows = byFarmRes.data?.by_farm ?? []
  const cropRows = byCropRes.data?.by_crop ?? []
  const yearRows = yearlyRes.data?.series ?? []

  const chartData = useMemo(
    () =>
      (monthlyRes.data?.series ?? []).map((row) => ({
        month: row.month,
        income: Number(row.income ?? 0),
        expense: Number(row.expense ?? 0),
        net: Number(row.net ?? 0),
      })),
    [monthlyRes.data],
  )

  const filtersActive = Boolean(farm || dateFrom || dateTo)
  const anyLoading = summaryRes.loading || monthlyRes.loading || byFarmRes.loading || byCropRes.loading || yearlyRes.loading

  function reloadAll() {
    summaryRes.reload()
    monthlyRes.reload()
    byFarmRes.reload()
    byCropRes.reload()
    yearlyRes.reload()
  }

  function clearFilters() {
    setFarm('')
    setDateFrom('')
    setDateTo('')
  }

  function applyPreset(preset) {
    const { dateFrom: from, dateTo: to } = preset.range()
    setDateFrom(from)
    setDateTo(to)
  }

  const periodLabel = farm
    ? `${farmOptions.find((f) => String(f.id) === farm)?.name || `Farm ${farm}`}${dateFrom || dateTo ? ', selected dates' : ', all dates'}`
    : dateFrom || dateTo
      ? `${dateFrom || 'no start'} → ${dateTo || 'no end'}`
      : 'All farms, all dates'

  return (
    <div>
      <PageHeader
        title="Profit & Loss"
        description="Every figure here is computed by AgriSathi from your own ledger rows for the selected farm and period. Nothing on this page is estimated."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Profit & Loss' }]}
        actions={
          <>
            <Button variant="secondary" icon={RefreshCw} onClick={reloadAll} loading={anyLoading}>
              Refresh
            </Button>
            <LinkButton to="/finance" icon={Wallet}>
              Open ledger
            </LinkButton>
          </>
        }
      />

      <Card title="Filters" className="mb-6">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Farm" htmlFor="analytics-farm">
            <Select
              id="analytics-farm"
              value={farm}
              onChange={(e) => setFarm(e.target.value)}
              placeholder="All farms"
              options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
            />
          </Field>
          <Field label="From date" htmlFor="analytics-from" hint="Inclusive.">
            <TextInput id="analytics-from" type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </Field>
          <Field label="To date" htmlFor="analytics-to" hint="Inclusive.">
            <TextInput id="analytics-to" type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </Field>
          <Field label="Trend window" htmlFor="analytics-months" hint="Calendar months shown in the chart.">
            <Select id="analytics-months" value={months} onChange={(e) => setMonths(e.target.value)} options={MONTH_OPTIONS} />
          </Field>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-forest-500">
            <CalendarDays size={14} aria-hidden="true" /> Period presets
          </span>
          {PERIOD_PRESETS.map((preset) => (
            <Button key={preset.key} variant="secondary" onClick={() => applyPreset(preset)} className="px-3 py-1.5 text-xs">
              {preset.label}
            </Button>
          ))}
          <Button variant="ghost" icon={RotateCcw} onClick={clearFilters} disabled={!filtersActive}>
            Clear filters
          </Button>
          <span className="ml-auto text-xs text-forest-500">
            Showing: <span className="font-semibold text-forest-700">{periodLabel}</span>
          </span>
        </div>

        {farmsRes.error && (
          <div className="mt-4">
            <ErrorState compact error={farmsRes.error} onRetry={farmsRes.reload} />
          </div>
        )}
      </Card>

      {summaryRes.loading ? (
        <Loading label="Loading your profit & loss…" rows={4} />
      ) : summaryRes.error ? (
        <ErrorState error={summaryRes.error} onRetry={summaryRes.reload} />
      ) : transactionCount === 0 ? (
        <EmptyState
          icon={Wallet}
          title={filtersActive ? 'No ledger entries in this selection' : 'No transactions yet'}
          message={
            filtersActive
              ? 'Your ledger has entries, but none fall inside the farm and dates you selected. Widen the period or clear the filters.'
              : 'Analytics reads only the entries in Farm Finance. Record an income or expense and this dashboard fills itself.'
          }
          action={
            filtersActive ? (
              <Button variant="secondary" icon={RotateCcw} onClick={clearFilters}>
                Clear filters
              </Button>
            ) : (
              <LinkButton to="/finance" icon={ArrowUpRight}>
                Record your first entry
              </LinkButton>
            )
          }
        />
      ) : (
        <>
          {summaryRes.error ? null : (
            <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                label="Income"
                value={money(summary?.income_total)}
                icon={ArrowUpRight}
                tone="forest"
                hint={periodLabel}
              />
              <StatCard
                label="Expense"
                value={money(summary?.expense_total)}
                icon={ArrowDownLeft}
                tone="danger"
                hint={periodLabel}
              />
              <StatCard
                label="Net (income − expense)"
                value={money(summary?.net_profit)}
                icon={Scale}
                tone={Number(summary?.net_profit ?? 0) < 0 ? 'danger' : 'harvest'}
                hint={Number(summary?.net_profit ?? 0) < 0 ? 'Loss for this period' : 'Profit for this period'}
              />
              <StatCard
                label="Ledger entries"
                value={transactionCount}
                icon={Wallet}
                tone="earth"
                hint={summary?.generated_at ? `Calculated ${dateTime(summary.generated_at)}` : undefined}
              />
            </div>
          )}

          <Card
            title="Monthly trend"
            subtitle={`Server-side buckets for the last ${monthlyRes.data?.months ?? months} calendar months, filtered by the same farm and dates.`}
            className="mb-6"
          >
            {monthlyRes.loading ? (
              <Loading label="Loading monthly series…" rows={4} />
            ) : monthlyRes.error ? (
              <ErrorState error={monthlyRes.error} onRetry={monthlyRes.reload} />
            ) : chartData.length === 0 ? (
              <EmptyState
                icon={CalendarDays}
                title="No monthly buckets returned"
                message="The analytics service did not return a series for this selection."
              />
            ) : (
              <div
                role="img"
                aria-label="Monthly income and expense bars with a net profit line"
                className="h-80 w-full"
              >
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={chartData} margin={{ top: 8, right: 16, bottom: 8, left: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#dfebda" vertical={false} />
                    <XAxis
                      dataKey="month"
                      tickFormatter={monthLabel}
                      tick={{ fontSize: 11, fill: '#4a8049' }}
                      stroke="#96bd90"
                      interval="preserveStartEnd"
                    />
                    <YAxis
                      tickFormatter={(value) => money(value, { compact: true })}
                      tick={{ fontSize: 11, fill: '#4a8049' }}
                      stroke="#96bd90"
                      width={88}
                      label={{ value: 'Amount (INR)', angle: -90, position: 'insideLeft', fill: '#4a8049', fontSize: 12 }}
                    />
                    <Tooltip
                      formatter={(value, name) => [money(value), String(name)]}
                      labelFormatter={(label) => monthLabel(label)}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="income" name="Income" fill={SERIES_COLORS.income} radius={[3, 3, 0, 0]} maxBarSize={26} />
                    <Bar dataKey="expense" name="Expense" fill={SERIES_COLORS.expense} radius={[3, 3, 0, 0]} maxBarSize={26} />
                    <Line
                      type="monotone"
                      dataKey="net"
                      name="Net"
                      stroke={SERIES_COLORS.net}
                      strokeWidth={2}
                      dot={{ r: 2.5 }}
                      activeDot={{ r: 4 }}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>

          <Card title="By crop" subtitle="Per crop record, including entries with no crop linked (grouped as Unassigned)." className="mb-6">
            {byCropRes.loading ? (
              <Loading label="Loading crop breakdown…" rows={3} />
            ) : byCropRes.error ? (
              <ErrorState error={byCropRes.error} onRetry={byCropRes.reload} />
            ) : (
              <Table
                columns={[
                  { key: 'label', header: 'Crop', render: (row) => <span className="font-medium text-forest-900">{row.label}</span> },
                  { key: 'income', header: 'Income', align: 'right', render: (row) => money(row.income) },
                  { key: 'expense', header: 'Expense', align: 'right', render: (row) => money(row.expense) },
                  { key: 'net', header: 'Net', align: 'right', render: (row) => <NetCell value={row.net} /> },
                  { key: 'transaction_count', header: 'Entries', align: 'right', render: (row) => row.transaction_count },
                ]}
                rows={cropRows}
                emptyMessage="No crop-tagged ledger rows in this selection."
              />
            )}
          </Card>

          <Card title="By farm" subtitle="Transactions with no farm linked are grouped as Unassigned." className="mb-6">
            {byFarmRes.loading ? (
              <Loading label="Loading farm breakdown…" rows={3} />
            ) : byFarmRes.error ? (
              <ErrorState error={byFarmRes.error} onRetry={byFarmRes.reload} />
            ) : (
              <Table
                columns={[
                  { key: 'label', header: 'Farm', render: (row) => <span className="font-medium text-forest-900">{row.label}</span> },
                  { key: 'income', header: 'Income', align: 'right', render: (row) => money(row.income) },
                  { key: 'expense', header: 'Expense', align: 'right', render: (row) => money(row.expense) },
                  { key: 'net', header: 'Net', align: 'right', render: (row) => <NetCell value={row.net} /> },
                  { key: 'transaction_count', header: 'Entries', align: 'right', render: (row) => row.transaction_count },
                ]}
                rows={farmRows}
                emptyMessage="No ledger rows in this selection."
              />
            )}
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Category breakdown" subtitle="Totals per ledger category in this selection.">
              {summaryRes.loading ? (
                <Loading label="Loading categories…" rows={3} />
              ) : (
                <Table
                  columns={[
                    {
                      key: 'label',
                      header: 'Category',
                      render: (row) => (
                        <span className="font-medium text-forest-900">{CATEGORY_LABELS[row.category] || row.category}</span>
                      ),
                    },
                    {
                      key: 'type',
                      header: 'Type',
                      render: (row) => <Badge tone={row.type === 'income' ? 'success' : 'danger'}>{row.type}</Badge>,
                    },
                    { key: 'total', header: 'Total', align: 'right', render: (row) => money(row.total) },
                  ]}
                  rows={categories}
                  rowKey={(row, i) => `${row.type}-${row.category}-${i}`}
                  emptyMessage="No categorized entries in this selection."
                />
              )}
            </Card>

            <Card title="Yearly totals" subtitle="All ledger rows grouped by calendar year of the entry date.">
              {yearlyRes.loading ? (
                <Loading label="Loading yearly totals…" rows={3} />
              ) : yearlyRes.error ? (
                <ErrorState error={yearlyRes.error} onRetry={yearlyRes.reload} />
              ) : (
                <Table
                  columns={[
                    { key: 'year', header: 'Year', render: (row) => <span className="font-semibold text-forest-900">{row.year}</span> },
                    { key: 'income', header: 'Income', align: 'right', render: (row) => money(row.income) },
                    { key: 'expense', header: 'Expense', align: 'right', render: (row) => money(row.expense) },
                    { key: 'net', header: 'Net', align: 'right', render: (row) => <NetCell value={row.net} /> },
                  ]}
                  rows={yearRows}
                  rowKey={(row, i) => `${row.year}-${i}`}
                  emptyMessage="No ledger rows in this selection."
                />
              )}
            </Card>
          </div>

          <div className="mt-6 flex items-start gap-2 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-xs text-forest-700">
            <Layers size={15} className="mt-0.5 shrink-0 text-forest-500" aria-hidden="true" />
            <p>
              Analytics reads one source of truth: your <span className="font-semibold">Farm Finance ledger</span>. Order
              proceeds are not counted automatically — record them as a <span className="font-semibold">crop sale</span> entry
              and they appear in every total above. Empty months are reported as zero by the server, and amounts are rounded to
              two decimals on the server, not in the browser.
            </p>
          </div>
        </>
      )}
    </div>
  )
}
