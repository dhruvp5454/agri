import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Database, Download, FileSpreadsheet, ScrollText, TrendingUp } from 'lucide-react'
import { adminpanel } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAdminAccess } from '../../hooks/useAdmin'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ErrorState,
  Field,
  Loading,
  PageHeader,
  Select,
  StatCard,
  Table,
} from '../../components/ui'
import { dateTime, downloadBlob, money, num } from '../../utils/format'

const WINDOW_CHOICES = [
  { value: '6', label: 'Last 6 months' },
  { value: '12', label: 'Last 12 months' },
  { value: '24', label: 'Last 24 months' },
]

const COLOURS = {
  accounts: '#2e7d32',
  listings: '#7cb342',
  orders: '#ef6c00',
  bookings: '#5c6bc0',
  crops: '#00897b',
}

function ChartFrame({ children, height = 'h-80' }) {
  return <div className={`${height} w-full`}>{children}</div>
}

function TrendChart({ trends }) {
  const rows = (trends?.rows || []).map((row) => ({
    label: row.label,
    new_accounts: row.new_accounts,
    new_listings: row.new_listings,
    new_orders: row.new_orders,
    new_bookings: row.new_bookings,
  }))
  if (!rows.length) {
    return (
      <p className="text-sm text-forest-500">
        Nothing was created inside this window, so the chart is empty. That is the real number, not
        a missing one.
      </p>
    )
  }
  return (
    <ChartFrame>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 8, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#dfebda" vertical={false} />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#4a8049' }} stroke="#96bd90" />
          <YAxis tick={{ fontSize: 11, fill: '#4a8049' }} stroke="#96bd90" allowDecimals={false} />
          <Tooltip />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Bar dataKey="new_accounts" name="New accounts" fill={COLOURS.accounts} maxBarSize={20} radius={[3, 3, 0, 0]} />
          <Bar dataKey="new_listings" name="New listings" fill={COLOURS.listings} maxBarSize={20} radius={[3, 3, 0, 0]} />
          <Line type="monotone" dataKey="new_orders" name="Orders placed" stroke={COLOURS.orders} strokeWidth={2} dot={{ r: 2.5 }} />
          <Line type="monotone" dataKey="new_bookings" name="Equipment bookings" stroke={COLOURS.bookings} strokeWidth={2} dot={{ r: 2.5 }} />
        </ComposedChart>
      </ResponsiveContainer>
    </ChartFrame>
  )
}

function RoleChart({ byRole }) {
  const rows = (byRole || []).map((row) => ({
    label: row.label.replace(/_/g, ' '),
    approved: row.approved,
    pending: row.pending,
  }))
  if (!rows.length) return <p className="text-sm text-forest-500">No workspace has been granted yet.</p>
  return (
    <ChartFrame height="h-96">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 60 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#dfebda" horizontal={false} />
          <XAxis type="number" tick={{ fontSize: 11, fill: '#4a8049' }} stroke="#96bd90" allowDecimals={false} />
          <YAxis type="category" dataKey="label" width={110} tick={{ fontSize: 11, fill: '#4a8049' }} stroke="#96bd90" />
          <Tooltip />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Bar dataKey="approved" name="Approved" stackId="g" fill={COLOURS.accounts} maxBarSize={18} />
          <Bar dataKey="pending" name="Awaiting decision" stackId="g" fill={COLOURS.orders} maxBarSize={18} radius={[3, 3, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  )
}

function UsageChart({ usage }) {
  const rows = (usage || []).slice(0, 12).map((row) => ({ label: row.label, count: row.count }))
  if (!rows.length) return <p className="text-sm text-forest-500">No feature has recorded a row yet.</p>
  return (
    <ChartFrame height="h-[520px]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 24, bottom: 4, left: 150 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#dfebda" horizontal={false} />
          <XAxis type="number" tick={{ fontSize: 11, fill: '#4a8049' }} stroke="#96bd90" allowDecimals={false} />
          <YAxis type="category" dataKey="label" width={190} tick={{ fontSize: 10, fill: '#4a8049' }} stroke="#96bd90" />
          <Tooltip />
          <Bar dataKey="count" name="Rows recorded" fill={COLOURS.crops} maxBarSize={16} radius={[0, 3, 3, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  )
}

function ExportCard({ options, months, setMonths }) {
  const toast = useToast()
  const [report, setReport] = useState('')
  const [busy, setBusy] = useState(null)

  const choices = options?.exports || []

  async function download(fileFormat) {
    setBusy(fileFormat)
    try {
      const blob = await adminpanel.exportReport({ report, fileFormat, months })
      const label = choices.find((c) => c.value === report)?.label || report
      downloadBlob(blob, `agrisathi-admin-${report}.${fileFormat}`)
      toast.success(`${label} exported as ${fileFormat.toUpperCase()}.`)
    } catch (err) {
      // A blob response hides the JSON error body, so say what went wrong in words.
      toast.error(err.friendly?.message || 'The export could not be produced.')
    } finally {
      setBusy(null)
    }
  }

  return (
    <Card
      title="Export a report"
      subtitle="CSV or PDF, generated live on this server. Each file carries the report name, the time, your username and the period."
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Period" htmlFor="export-months">
          <Select id="export-months" value={String(months)} onChange={(e) => setMonths(Number(e.target.value))} options={WINDOW_CHOICES} />
        </Field>
        <Field label="Report" htmlFor="export-report" hint="Only these five tables are authorised for export.">
          <Select
            id="export-report"
            value={report}
            onChange={(e) => setReport(e.target.value)}
            placeholder="Choose a report…"
            options={choices}
          />
        </Field>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button icon={FileSpreadsheet} disabled={!report} loading={busy === 'csv'} onClick={() => download('csv')}>
          Download CSV
        </Button>
        <Button variant="secondary" icon={Download} disabled={!report} loading={busy === 'pdf'} onClick={() => download('pdf')}>
          Download PDF
        </Button>
      </div>
      <p className="mt-3 text-xs text-forest-400">
        Every export is written to the security &amp; audit log with the report name and row count.
      </p>
    </Card>
  )
}

export default function AnalyticsReports() {
  const { me, options } = useAdminAccess()
  const [months, setMonths] = useState(12)
  const overview = useApi(() => adminpanel.analytics(months), [months])

  if (me.loading || me.error) return <Loading label="Checking your administrator remits…" rows={4} />

  const data = overview.data || {}
  const accounts = data.accounts || {}
  const land = data.land || {}
  const trade = data.trade || {}
  const verification = data.verification || {}
  const support = data.support || {}

  return (
    <div className="page-canvas -m-5 space-y-5 p-5 sm:-m-6 sm:space-y-6 sm:p-6">
      <PageHeader
        title="Platform analytics & reports"
        description="Registrations, cultivated land, marketplace volume, feature usage and monthly trends - every number counted from this installation's own database at the moment you asked."
        breadcrumbs={[{ label: 'Admin' }, { label: 'Analytics' }]}
        actions={
          <Field label="" htmlFor="window">
            <Select id="window" value={String(months)} onChange={(e) => setMonths(Number(e.target.value))} options={WINDOW_CHOICES} />
          </Field>
        }
      />

      {overview.error ? <ErrorState error={overview.error} onRetry={overview.reload} /> : null}
      {overview.loading && !overview.data ? <Loading label="Counting the platform…" rows={8} /> : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Accounts"
          value={accounts.total_users ?? '—'}
          hint={`${accounts.active_users ?? 0} can sign in · ${accounts.suspended_users ?? 0} suspended`}
          icon={TrendingUp}
        />
        <StatCard
          label="Farms recorded"
          value={land.farms ?? '—'}
          hint={`${land.crops_active ?? 0} crops currently planted`}
          icon={Database}
        />
        <StatCard
          label="Listings live"
          value={trade.listings_live ?? '—'}
          hint={`${trade.orders_total ?? 0} orders · ${money(trade.orders_completed_value || 0)} completed`}
          icon={ScrollText}
        />
        <StatCard
          label="Verifications waiting"
          value={verification.awaiting_decision ?? '—'}
          hint={`${support.tickets_open ?? 0} support tickets open`}
          icon={FileSpreadsheet}
        />
      </div>

      <Card
        title="Monthly activity"
        subtitle={`Counted by the month each record was created, ${data.trends?.months ?? months} months back. A month with nothing new shows as zero.`}
        className="mb-6"
      >
        <TrendChart trends={data.trends} />
      </Card>

      <div className="grid gap-5 xl:grid-cols-2">
        <Card
          title="Registrations by workspace"
          subtitle="Grants, split by whether an administrator has approved them."
        >
          <RoleChart byRole={accounts.by_role} />
        </Card>
        <Card
          title="Most-used services"
          subtitle="Row counts in the table that owns each feature - not sampled and not estimated."
        >
          <UsageChart usage={data.usage} />
        </Card>
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <Card title="Land under cultivation" subtitle="Acres and hectares are listed separately because they do not add up together.">
          <Table
            columns={[
              { key: 'unit_label', header: 'Farm area unit', render: (row) => row.unit_label.replace(/_/g, ' ') },
              { key: 'farms', header: 'Farms', align: 'right' },
              { key: 'total_area', header: 'Total area', align: 'right', render: (row) => num(row.total_area) },
            ]}
            rows={land.farms_by_unit || []}
            emptyMessage="No farm has recorded an area."
          />
          <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-forest-400">
            Actively planted crop area
          </p>
          <div className="mt-2">
            <Table
              columns={[
                { key: 'unit', header: 'Unit' },
                { key: 'crops', header: 'Crop records', align: 'right' },
                { key: 'total_area', header: 'Total area', align: 'right', render: (row) => num(row.total_area) },
              ]}
              rows={land.crop_area_by_unit || []}
              emptyMessage="No crop is currently planted."
            />
          </div>
          {(land.top_crops || []).length ? (
            <div className="mt-4 flex flex-wrap gap-1.5">
              {land.top_crops.map((row) => (
                <Badge key={row.crop} tone="neutral">
                  {row.crop} · {row.crops}
                </Badge>
              ))}
            </div>
          ) : null}
        </Card>

        <Card title="Who is here, and where" subtitle="Region and language come from each account's own profile.">
          <Table
            columns={[
              { key: 'state', header: 'State' },
              { key: 'accounts', header: 'Accounts', align: 'right' },
            ]}
            rows={accounts.by_region || []}
            emptyMessage="No account has recorded a state."
          />
          <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-forest-400">Language</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {(accounts.by_language || []).map((row) => (
              <Badge key={row.preferred_language} tone="info">
                {(options.data?.languages || []).find((l) => l.value === row.preferred_language)?.label ||
                  row.preferred_language}{' '}
                · {row.accounts}
              </Badge>
            ))}
          </div>
          <p className="mt-4 text-xs text-forest-500">
            {accounts.profiles_incomplete ?? 0} profiles are missing at least one core field, and{' '}
            {accounts.accounts_with_profile ?? 0} state a region.
          </p>
        </Card>
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <Card title="Marketplace volume" subtitle="Trade recorded on AgriSathi. No money settles here, so these are quoted values.">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Orders by state</p>
              <div className="mt-2 space-y-1.5">
                {(trade.orders_by_status || []).length ? (
                  trade.orders_by_status.map((row) => (
                    <p key={row.status} className="flex items-center justify-between gap-3 text-sm">
                      <span className="text-forest-600">{row.label}</span>
                      <span className="font-semibold">{row.count}</span>
                    </p>
                  ))
                ) : (
                  <p className="text-sm text-forest-400">No order has been placed.</p>
                )}
              </div>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Bookings by state</p>
              <div className="mt-2 space-y-1.5">
                {(trade.bookings_by_status || []).length ? (
                  trade.bookings_by_status.map((row) => (
                    <p key={row.status} className="flex items-center justify-between gap-3 text-sm">
                      <span className="text-forest-600">{row.label}</span>
                      <span className="font-semibold">{row.count}</span>
                    </p>
                  ))
                ) : (
                  <p className="text-sm text-forest-400">No equipment has been booked.</p>
                )}
              </div>
            </div>
          </div>
          <div className="mt-4 grid gap-2 text-sm sm:grid-cols-3">
            <p>
              <span className="text-forest-500">Completed orders</span>
              <br />
              <span className="font-semibold">{money(trade.orders_completed_value || 0)}</span>
            </p>
            <p>
              <span className="text-forest-500">Completed rentals</span>
              <br />
              <span className="font-semibold">{money(trade.bookings_completed_value || 0)}</span>
            </p>
            <p>
              <span className="text-forest-500">Transport / storage</span>
              <br />
              <span className="font-semibold">
                {trade.transport_requests ?? 0} requests · {trade.storage_bookings ?? 0} deposits
              </span>
            </p>
          </div>
        </Card>

        <Card title="Queues an administrator watches" subtitle="Verifications and support, live.">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Verifications</p>
              <p className="mt-1 text-sm">Awaiting a first decision: <strong>{verification.awaiting_decision ?? 0}</strong></p>
              <p className="text-sm">Credential lapsed: <strong>{verification.recheck_expired ?? 0}</strong></p>
              <p className="text-sm">Approved but never reviewed: <strong>{verification.never_reviewed ?? 0}</strong></p>
              <p className="text-sm">Expiring within 30 days: <strong>{verification.expiring_within_30_days ?? 0}</strong></p>
              <p className="text-sm">Decisions recorded: <strong>{verification.decisions_recorded ?? 0}</strong></p>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Support</p>
              <p className="mt-1 text-sm">Open tickets: <strong>{support.tickets_open ?? 0}</strong> ({support.tickets_unassigned ?? 0} unassigned)</p>
              <p className="text-sm">Consultations open: <strong>{support.consultations_open ?? 0}</strong></p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {(support.tickets_by_priority || []).map((row) => (
                  <Badge key={row.priority} tone={row.priority === 'urgent' ? 'danger' : row.priority === 'high' ? 'warning' : 'neutral'}>
                    {row.label} · {row.count}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        </Card>
      </div>

      <ExportCard options={options.data} months={months} setMonths={setMonths} />

      <div className="flex items-start gap-2 rounded-xl border border-forest-100 bg-cream-100/60 p-4 text-sm text-forest-600">
        <Database size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
        <p>
          Source: {data.source || 'this installation’s database'}
          {data.generated_at ? ` · counted ${dateTime(data.generated_at)}` : ''}. Nothing on this
          page is stored, sampled or forecast; an empty installation shows zeros rather than
          invented figures, and a number with no table behind it is not shown at all.
        </p>
      </div>
    </div>
  )
}
