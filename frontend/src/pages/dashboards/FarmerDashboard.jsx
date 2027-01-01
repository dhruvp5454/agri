import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  Bell,
  CloudSun,
  Droplets,
  Leaf,
  Sprout,
  TrendingDown,
  Wallet,
  Compass,
  Waves,
  Warehouse,
  Umbrella,
  ShieldAlert,
  FileCheck2,
  CalendarDays,
  Sparkles,
} from 'lucide-react'
import EventCarousel from '../../components/EventCarousel'
import { analytics, crops, farms, irrigation, notifications, tasks, transactions, weather } from '../../services'
import { useApi } from '../../hooks/useApi'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  LinkButton,
  Loading,
  StatCard,
  StatusBadge,
} from '../../components/ui'
import { dateOnly, dateTime, money, num, relativeTime } from '../../utils/format'
import { WorkspaceHero, QuickLinks } from './shared'
import { themeFor } from '../../layouts/theme'

function Panel({ title, subtitle, action, res, children, className, role = 'farmer' }) {
  const theme = themeFor(role)
  return (
    <Card title={title} subtitle={subtitle} action={action} className={`relative overflow-hidden ${className || ''}`}>
      <span className={`absolute inset-x-0 top-0 h-1 ${theme.accentBg} opacity-80`} aria-hidden="true" />
      {res.loading ? (
        <Loading label="Loading…" rows={2} />
      ) : res.error ? (
        <ErrorState error={res.error} onRetry={res.reload} />
      ) : (
        children
      )}
    </Card>
  )
}

export default function FarmerDashboard() {
  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmRows = farmsRes.data?.results ?? []

  // Current weather for the first farm (preferring one with saved coordinates).
  const weatherFarm = useMemo(() => {
    if (farmRows.length === 0) return null
    return farmRows.find((f) => f.latitude != null && f.longitude != null) || farmRows[0]
  }, [farmRows])

  const summaryRes = useApi(() => crops.summary(), [])
  const harvestsRes = useApi(() => crops.upcomingHarvests(), [])
  const tasksRes = useApi(() => tasks.dashboard(), [])
  const weatherRes = useApi(
    () => weather.current(String(weatherFarm.id)),
    [weatherFarm?.id],
    { skip: !weatherFarm || weatherFarm.latitude == null },
  )
  const financeRes = useApi(() => analytics.summary({}), [])
  const transactionsRes = useApi(() => transactions.list({ page_size: 5, ordering: '-date' }), [])
  const unreadRes = useApi(() => notifications.unreadCount(), [])
  const notificationsRes = useApi(() => notifications.list({ page_size: 5 }), [])
  const irrigationRes = useApi(() => irrigation.schedules.list({ active: '1', page_size: 100 }), [])

  const farmStats = useMemo(() => {
    const unitTotals = {}
    for (const farm of farmRows) {
      unitTotals[farm.area_unit] = (unitTotals[farm.area_unit] || 0) + Number(farm.area || 0)
    }
    return Object.entries(unitTotals).map(([unit, total]) => `${num(total, 2)} ${unit}`)
  }, [farmRows])

  const noFarms = !farmsRes.loading && !farmsRes.error && farmRows.length === 0
  const overdueCount = tasksRes.data?.overdue?.length
  const upcomingCount = tasksRes.data?.upcoming?.length
  const netProfit = financeRes.data?.net_profit

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="farmer"
        eyebrow="Farmer workspace"
        title="Farm Dashboard"
        tagline="Your farm at a glance — every panel below is your own recorded data, and each one loads independently so one unavailable source never blanks the page."
        source="your farms, crops, tasks, ledger and cached weather"
        mark={Sprout}
        actions={
          <QuickLinks
            variant="glass"
            items={[
              { to: '/planner', label: 'Action plan' },
              { to: '/copilot', label: 'Daily brief' },
              { to: '/tasks', label: 'Plan work' },
              { to: '/finance', label: 'Open ledger' },
            ]}
          />
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Farms"
          value={farmsRes.loading ? '…' : farmsRes.error ? '—' : farmRows.length}
          hint={farmStats.length ? farmStats.join(' · ') : undefined}
          icon={Sprout}
          to="/farms"
        />
        <StatCard
          label="Active crops"
          value={summaryRes.loading ? '…' : summaryRes.error ? '—' : summaryRes.data?.active ?? '—'}
          icon={Leaf}
          to="/crops"
        />
        <StatCard
          label="Overdue tasks"
          value={tasksRes.loading ? '…' : tasksRes.error ? '—' : overdueCount ?? '—'}
          hint={upcomingCount != null ? `${upcomingCount} due in next 7 days` : undefined}
          icon={AlertCircle}
          tone={overdueCount > 0 ? 'danger' : 'forest'}
          to="/tasks"
        />
        <StatCard
          label="Net profit (all ledger)"
          value={financeRes.loading ? '…' : financeRes.error ? '—' : money(netProfit)}
          icon={Wallet}
          tone="earth"
          to="/finance"
        />
      </div>

      {/* Featured Event & Announcements Slideshow */}
      <div>
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-bold text-forest-900 dark:text-white flex items-center gap-1.5">
            <span className="flex h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            Live Agricultural Announcements & Exhibitions
          </h2>
          <Link to="/events" className="text-xs font-semibold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400">
            View All Events & Melas →
          </Link>
        </div>
        <EventCarousel />
      </div>

      {/* 6 Essential Farmer Solutions (A to Z Services) */}
      <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
              Complete Farm Lifecycle Solutions
            </span>
            <h2 className="text-lg font-extrabold text-forest-900 dark:text-white">
              Smart Water, Storage, Subsidies & Risk Relief
            </h2>
          </div>
          <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200 border border-emerald-200 dark:border-forest-700">
            White & Green Clean Design
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Link
            to="/irrigation-packages"
            className="group flex flex-col justify-between rounded-xl border border-forest-200 bg-forest-50/40 p-4 transition-all hover:border-emerald-500 hover:bg-emerald-50/50 hover:shadow-sm dark:border-forest-700 dark:bg-forest-950"
          >
            <div>
              <div className="flex items-center justify-between">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-100 text-emerald-700 dark:bg-emerald-900 dark:text-emerald-200">
                  <Droplets size={18} />
                </span>
                <span className="text-[10px] font-bold text-emerald-700 dark:text-emerald-400 bg-white dark:bg-forest-900 px-2 py-0.5 rounded-md border border-forest-200 dark:border-forest-700">
                  55% PMKSY Subsidy
                </span>
              </div>
              <h3 className="mt-3 text-sm font-bold text-forest-900 dark:text-white group-hover:text-emerald-800 dark:group-hover:text-emerald-300">
                Smart Irrigation Packages
              </h3>
              <p className="mt-1 text-xs text-forest-600 dark:text-forest-400">
                All methods (Drip, Sprinkler, Rain Gun) with full turnkey packages: pipes, labour, water & electricity.
              </p>
            </div>
            <span className="mt-3 text-xs font-bold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
              Explore Packages →
            </span>
          </Link>

          <Link
            to="/well-construction"
            className="group flex flex-col justify-between rounded-xl border border-forest-200 bg-forest-50/40 p-4 transition-all hover:border-emerald-500 hover:bg-emerald-50/50 hover:shadow-sm dark:border-forest-700 dark:bg-forest-950"
          >
            <div>
              <div className="flex items-center justify-between">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-100 text-teal-700 dark:bg-teal-900 dark:text-teal-200">
                  <Waves size={18} />
                </span>
                <span className="text-[10px] font-bold text-teal-700 dark:text-teal-400 bg-white dark:bg-forest-900 px-2 py-0.5 rounded-md border border-forest-200 dark:border-forest-700">
                  Liter Calculator
                </span>
              </div>
              <h3 className="mt-3 text-sm font-bold text-forest-900 dark:text-white group-hover:text-emerald-800 dark:group-hover:text-emerald-300">
                Well Construction (Kuvo)
              </h3>
              <p className="mt-1 text-xs text-forest-600 dark:text-forest-400">
                Input depth & width to get total water Liters, RCC rings/bricks, labour charges, and completion days.
              </p>
            </div>
            <span className="mt-3 text-xs font-bold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
              Calculate Well Blueprint →
            </span>
          </Link>

          <Link
            to="/subsidies"
            className="group flex flex-col justify-between rounded-xl border border-forest-200 bg-forest-50/40 p-4 transition-all hover:border-emerald-500 hover:bg-emerald-50/50 hover:shadow-sm dark:border-forest-700 dark:bg-forest-950"
          >
            <div>
              <div className="flex items-center justify-between">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                  <FileCheck2 size={18} />
                </span>
                <span className="text-[10px] font-bold text-emerald-700 dark:text-emerald-400 bg-white dark:bg-forest-900 px-2 py-0.5 rounded-md border border-forest-200 dark:border-forest-700">
                  1-Click Form
                </span>
              </div>
              <h3 className="mt-3 text-sm font-bold text-forest-900 dark:text-white group-hover:text-emerald-800 dark:group-hover:text-emerald-300">
                A-to-Z Subsidies Portal
              </h3>
              <p className="mt-1 text-xs text-forest-600 dark:text-forest-400">
                Central & State grants for Solar Pumps (PM-KUSUM 90%), Tractors, Seeds and Polyhouses with online DBT tracker.
              </p>
            </div>
            <span className="mt-3 text-xs font-bold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
              Apply for Subsidies →
            </span>
          </Link>

          <Link
            to="/crop-insurance-plans"
            className="group flex flex-col justify-between rounded-xl border border-forest-200 bg-forest-50/40 p-4 transition-all hover:border-emerald-500 hover:bg-emerald-50/50 hover:shadow-sm dark:border-forest-700 dark:bg-forest-950"
          >
            <div>
              <div className="flex items-center justify-between">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-200">
                  <Umbrella size={18} />
                </span>
                <span className="text-[10px] font-bold text-blue-700 dark:text-blue-400 bg-white dark:bg-forest-900 px-2 py-0.5 rounded-md border border-forest-200 dark:border-forest-700">
                  Every Crop Covered
                </span>
              </div>
              <h3 className="mt-3 text-sm font-bold text-forest-900 dark:text-white group-hover:text-emerald-800 dark:group-hover:text-emerald-300">
                Multi-Crop Insurance Plans
              </h3>
              <p className="mt-1 text-xs text-forest-600 dark:text-forest-400">
                Compare PMFBY and private weather index covers for Kharif, Rabi and Horticulture. Pay only 1.5% to 2% premium.
              </p>
            </div>
            <span className="mt-3 text-xs font-bold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
              Calculate Crop Cover →
            </span>
          </Link>

          <Link
            to="/cold-storage-solutions"
            className="group flex flex-col justify-between rounded-xl border border-forest-200 bg-forest-50/40 p-4 transition-all hover:border-emerald-500 hover:bg-emerald-50/50 hover:shadow-sm dark:border-forest-700 dark:bg-forest-950"
          >
            <div>
              <div className="flex items-center justify-between">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-100 text-teal-800 dark:bg-teal-950 dark:text-teal-200">
                  <Warehouse size={18} />
                </span>
                <span className="text-[10px] font-bold text-teal-700 dark:text-teal-400 bg-white dark:bg-forest-900 px-2 py-0.5 rounded-md border border-forest-200 dark:border-forest-700">
                  Prevent Rotting
                </span>
              </div>
              <h3 className="mt-3 text-sm font-bold text-forest-900 dark:text-white group-hover:text-emerald-800 dark:group-hover:text-emerald-300">
                Cold Storage & On-Farm Builder
              </h3>
              <p className="mt-1 text-xs text-forest-600 dark:text-forest-400">
                Prevent unsold crop decay: build custom on-farm cold rooms (materials + labour) or book nearby verified cold rooms.
              </p>
            </div>
            <span className="mt-3 text-xs font-bold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
              Store & Build →
            </span>
          </Link>

          <Link
            to="/crop-relief"
            className="group flex flex-col justify-between rounded-xl border border-red-200 bg-red-50/30 p-4 transition-all hover:border-red-500 hover:bg-red-50/60 hover:shadow-sm dark:border-red-900/60 dark:bg-forest-950"
          >
            <div>
              <div className="flex items-center justify-between">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-200">
                  <ShieldAlert size={18} />
                </span>
                <span className="text-[10px] font-bold text-red-700 dark:text-red-300 bg-white dark:bg-forest-900 px-2 py-0.5 rounded-md border border-red-200 dark:border-red-800">
                  72-Hour Fast-Track
                </span>
              </div>
              <h3 className="mt-3 text-sm font-bold text-forest-900 dark:text-white group-hover:text-red-800 dark:group-hover:text-red-300">
                Destroyed Crop Relief
              </h3>
              <p className="mt-1 text-xs text-forest-600 dark:text-forest-400">
                Upload crop damage photos (flood, hailstorm, drought, pests) to get government SDRF relief and private NGO assistance.
              </p>
            </div>
            <span className="mt-3 text-xs font-bold text-red-700 dark:text-red-400 flex items-center gap-1">
              Report Damage Photos →
            </span>
          </Link>
        </div>
      </div>

      {farmsRes.loading ? (
        <Card>
          <Loading label="Checking your farms…" rows={1} />
        </Card>
      ) : farmsRes.error ? (
        <ErrorState error={farmsRes.error} onRetry={farmsRes.reload} />
      ) : noFarms ? (
        <Card>
          <EmptyState
            icon={Sprout}
            title="Welcome to AgriSathi"
            message="Everything on this screen — weather, crop timelines, tasks, irrigation and profit — is built from your own records. It starts with a farm."
            action={<LinkButton to="/farms" icon={Sprout}>Add your first farm</LinkButton>}
          />
          <div className="mt-6 grid gap-4 lg:grid-cols-2">
            <Panel
              title="Notifications"
              res={notificationsRes}
              action={
                <Link to="/notifications" className="link text-sm">
                  All notifications
                </Link>
              }
            >
              {(notificationsRes.data?.results ?? []).length === 0 ? (
                <p className="text-sm text-forest-500">No notifications yet.</p>
              ) : (
                <ul className="divide-y divide-forest-100">
                  {(notificationsRes.data?.results ?? []).map((n) => (
                    <li key={n.id} className="focus-row text-sm">
                      <p className="font-medium text-forest-800">
                        {!n.is_read && <span className="mr-1 font-bold text-harvest-600">•</span>}
                        {n.title}
                      </p>
                      <p className="text-xs text-forest-500">{relativeTime(n.created_at)}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel
            title={`Weather — ${weatherFarm?.name || ''}`}
            subtitle={
              weatherRes.data
                ? `Updated ${relativeTime(weatherRes.data.fetched_at)} · ${dateTime(weatherRes.data.fetched_at)}${
                    weatherRes.data.from_cache ? ' (cached reading)' : ''
                  }`
                : 'Current conditions for your first farm'
            }
            action={
              <Button variant="secondary" onClick={weatherRes.reload} disabled={!weatherFarm}>
                Refresh
              </Button>
            }
            res={weatherRes}
            className={weatherFarm && weatherFarm.latitude == null ? 'lg:col-span-2' : ''}
          >
            {weatherFarm && weatherFarm.latitude == null ? (
              <p className="text-sm text-forest-600">
                {weatherFarm.name} has no latitude/longitude saved, so weather cannot be fetched for
                it.{' '}
                <Link to="/farms" className="link">
                  Add coordinates on the farm record
                </Link>{' '}
                to unlock weather and forecast-based alerts.
              </p>
            ) : weatherRes.data?.current ? (
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="mini-stat">
                  <p className="mini-label">Conditions</p>
                  <p className="mini-value">{weatherRes.data.current.weather_text || '—'}</p>
                </div>
                <div className="mini-stat">
                  <p className="mini-label">Temperature</p>
                  <p className="mini-value">
                    {weatherRes.data.current.temp_c == null ? '—' : `${num(weatherRes.data.current.temp_c, 1)} °C`}
                  </p>
                </div>
                <div className="mini-stat">
                  <p className="mini-label">Wind / Humidity</p>
                  <p className="mini-value">
                    {weatherRes.data.current.wind_kmh == null ? '—' : `${num(weatherRes.data.current.wind_kmh, 0)} km/h`}
                    {' · '}
                    {weatherRes.data.current.humidity_pct == null ? '—' : `${num(weatherRes.data.current.humidity_pct, 0)}%`}
                  </p>
                </div>
                <p className="sm:col-span-3 text-xs text-forest-500">
                  Forecast-based data — see{' '}
                  <Link to="/weather" className="link">
                    full forecast
                  </Link>{' '}
                  and{' '}
                  <Link to="/alerts" className="link">
                    weather alerts
                  </Link>{' '}
                  (model advisories, not official emergency warnings).
                </p>
              </div>
            ) : (
              <p className="text-sm text-forest-500">The provider returned no current readings — nothing is invented. Try refreshing.</p>
            )}
          </Panel>

          <Panel
            title="Crops"
            subtitle={
              summaryRes.data
                ? `${summaryRes.data.total} records · ${summaryRes.data.active} active · ${summaryRes.data.planned} planned · ${summaryRes.data.harvested} harvested`
                : 'Totals come from your crop records'
            }
            action={
              <Link to="/crops" className="link text-sm">
                Manage crops
              </Link>
            }
            res={{
              loading: summaryRes.loading || harvestsRes.loading,
              error: summaryRes.error || harvestsRes.error,
              reload: () => {
                summaryRes.reload()
                harvestsRes.reload()
              },
            }}
          >
            {summaryRes.error ? null : (
              <>
                <p className="mb-3 text-sm font-semibold text-forest-700">Harvests in the next 45 days</p>
                {(harvestsRes.data?.results ?? []).length === 0 ? (
                  <p className="text-sm text-forest-500">
                    No expected harvest dates in the next 45 days. Record them on crop entries to see this list.
                  </p>
                ) : (
                  <ul className="divide-y divide-forest-100">
                    {(harvestsRes.data?.results ?? []).slice(0, 5).map((crop) => (
                      <li key={crop.id} className="focus-row flex flex-wrap items-center justify-between gap-2 text-sm">
                        <span className="text-forest-800">
                          {crop.crop_name}
                          {crop.variety ? ` · ${crop.variety}` : ''}
                          <span className="ml-1 text-xs text-forest-500">@ {crop.farm_name}</span>
                        </span>
                        <Badge tone="warning">{dateOnly(crop.expected_harvest_date)}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </Panel>

          <Panel
            title="Tasks"
            subtitle={
              tasksRes.data
                ? `${overdueCount ?? 0} overdue · ${upcomingCount ?? 0} due in next 7 days · ${tasksRes.data.due_today_count} due today`
                : 'Upcoming and overdue work'
            }
            action={
              <Link to="/tasks" className="link text-sm">
                All tasks
              </Link>
            }
            res={tasksRes}
          >
            {tasksRes.data && (tasksRes.data.overdue?.length ?? 0) + (tasksRes.data.upcoming?.length ?? 0) === 0 ? (
              <p className="text-sm text-forest-500">Nothing overdue and nothing due in the next 7 days. Add a task to plan ahead.</p>
            ) : (
              <ul className="divide-y divide-forest-100">
                {[...(tasksRes.data?.overdue ?? []), ...(tasksRes.data?.upcoming ?? [])].slice(0, 6).map((t) => (
                  <li key={t.id} className="focus-row flex flex-wrap items-center justify-between gap-2 text-sm">
                    <span className="text-forest-800">
                      {t.title}
                      {t.farm_name ? <span className="ml-1 text-xs text-forest-500">@ {t.farm_name}</span> : null}
                    </span>
                    <span className="flex items-center gap-2">
                      <span className="text-xs text-forest-500">{dateOnly(t.due_date)}</span>
                      <Badge tone={t.priority === 'high' ? 'danger' : t.priority === 'medium' ? 'warning' : 'neutral'}>
                        {t.priority}
                      </Badge>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          <Panel
            title="Irrigation"
            subtitle="Active watering schedules and what is due"
            action={
              <Link to="/irrigation" className="link text-sm">
                Open irrigation
              </Link>
            }
            res={irrigationRes}
          >
            {(irrigationRes.data?.results ?? []).length === 0 ? (
              <p className="text-sm text-forest-500">
                No active schedules yet.{' '}
                <Link to="/irrigation" className="link">
                  Create one
                </Link>{' '}
                to track watering cycles and get interval recommendations.
              </p>
            ) : (
              <ul className="divide-y divide-forest-100">
                {(irrigationRes.data?.results ?? [])
                  .filter((s) => new Date(s.next_due_date) <= new Date(new Date().setHours(23, 59, 59, 999)))
                  .slice(0, 5)
                  .map((s) => (
                    <li key={s.id} className="focus-row flex flex-wrap items-center justify-between gap-2 text-sm">
                      <span className="text-forest-800">
                        {s.farm_name}
                        {s.crop_name ? ` · ${s.crop_name}` : ''}
                        <span className="ml-1 text-xs text-forest-500">every {s.frequency_days} days</span>
                      </span>
                      <span className="flex items-center gap-2">
                        <span className="text-xs text-forest-500">due {dateOnly(s.next_due_date)}</span>
                        <Badge tone={new Date(s.next_due_date) < new Date(new Date().setHours(0, 0, 0, 0)) ? 'danger' : 'warning'}>
                          {new Date(s.next_due_date) < new Date(new Date().setHours(0, 0, 0, 0)) ? 'overdue' : 'today'}
                        </Badge>
                      </span>
                    </li>
                  ))}
                {(irrigationRes.data?.results ?? []).every(
                  (s) => new Date(s.next_due_date) > new Date(new Date().setHours(23, 59, 59, 999)),
                ) && (
                  <li className="py-2 text-sm text-forest-500">
                    <Droplets size={14} className="mr-1 inline" aria-hidden="true" />
                    Nothing due today — next watering dates are all in the future.
                  </li>
                )}
              </ul>
            )}
          </Panel>

          <Panel
            title="Farm finance"
            subtitle="Ledger totals across all your transactions"
            action={
              <Link to="/finance" className="link text-sm">
                Open ledger
              </Link>
            }
            res={{
              loading: financeRes.loading || transactionsRes.loading,
              error: financeRes.error || transactionsRes.error,
              reload: () => {
                financeRes.reload()
                transactionsRes.reload()
              },
            }}
            className="lg:col-span-2"
          >
            {financeRes.error ? null : (
              <div className="grid gap-4 lg:grid-cols-2">
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="mini-stat">
                    <p className="mini-label">Income</p>
                    <p className="mini-value">{money(financeRes.data?.income_total)}</p>
                  </div>
                  <div className="mini-stat">
                    <p className="mini-label">Expenses</p>
                    <p className="mini-value">{money(financeRes.data?.expense_total)}</p>
                  </div>
                  <div className="mini-stat">
                    <p className="mini-label">Net</p>
                    <p className={`mt-1 flex items-center gap-1 font-bold ${Number(financeRes.data?.net_profit) < 0 ? 'text-red-700' : 'text-forest-900'}`}>
                      {Number(financeRes.data?.net_profit) < 0 && <TrendingDown size={14} aria-hidden="true" />}
                      {money(financeRes.data?.net_profit)}
                    </p>
                  </div>
                  <p className="sm:col-span-3 text-xs text-forest-500">
                    {financeRes.data?.transaction_count ?? 0} transactions in the ledger. Net = recorded income −
                    expenses; a negative net is an honest loss, not an error.
                  </p>
                </div>
                <div>
                  <p className="mb-2 text-sm font-semibold text-forest-700">Recent transactions</p>
                  {(transactionsRes.data?.results ?? []).length === 0 ? (
                    <p className="text-sm text-forest-500">
                      No transactions recorded yet.{' '}
                      <Link to="/finance" className="link">
                        Add your first income or expense
                      </Link>
                      .
                    </p>
                  ) : (
                    <ul className="divide-y divide-forest-100">
                      {(transactionsRes.data?.results ?? []).map((t) => (
                        <li key={t.id} className="focus-row flex flex-wrap items-center justify-between gap-2 text-sm">
                          <span className="text-forest-800">
                            {t.description || t.category}
                            {t.farm_name ? <span className="ml-1 text-xs text-forest-500">@ {t.farm_name}</span> : null}
                            <span className="ml-1 text-xs text-forest-500">{dateOnly(t.date)}</span>
                          </span>
                          <span className="flex items-center gap-2">
                            <Badge tone={t.type === 'income' ? 'success' : 'warning'}>{t.type}</Badge>
                            <span className="font-semibold text-forest-900">{money(t.amount)}</span>
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            )}
          </Panel>

          <Panel
            title="Notifications"
            subtitle={unreadRes.data ? `${unreadRes.data.count} unread` : undefined}
            action={
              <Link to="/notifications" className="flex items-center gap-1 text-sm link">
                <Bell size={14} aria-hidden="true" /> All
              </Link>
            }
            res={{
              loading: notificationsRes.loading || unreadRes.loading,
              error: notificationsRes.error || unreadRes.error,
              reload: () => {
                notificationsRes.reload()
                unreadRes.reload()
              },
            }}
            className="lg:col-span-2"
          >
            {(notificationsRes.data?.results ?? []).length === 0 ? (
              <p className="text-sm text-forest-500">No notifications yet — task reminders, weather alerts and order updates appear here.</p>
            ) : (
              <ul className="divide-y divide-forest-100">
                {(notificationsRes.data?.results ?? []).map((n) => (
                  <li key={n.id} className="flex flex-wrap items-start justify-between gap-2 py-2 text-sm">
                    <span>
                      {!n.is_read && <span className="mr-1 font-bold text-harvest-600" aria-label="unread">•</span>}
                      <span className={`font-medium ${n.is_read ? 'text-forest-600' : 'text-forest-900'}`}>{n.title}</span>
                      <p className="text-xs text-forest-500">{n.message}</p>
                    </span>
                    <span className="flex items-center gap-2">
                      <StatusBadge status={n.category} label={n.category_display} />
                      <span className="text-xs text-forest-400">{relativeTime(n.created_at)}</span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      )}

      <p className="flex items-start gap-2 rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        <CloudSun size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
        Weather figures come from the forecast provider cache; alerts are model advisories, never
        official emergency warnings.
      </p>
    </div>
  )
}
