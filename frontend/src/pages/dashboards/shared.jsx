import { Link } from 'react-router-dom'
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  BadgeIndianRupee,
  Bell,
  Bot,
  BookOpen,
  Boxes,
  Building2,
  CalendarCheck,
  CalendarDays,
  CalendarRange,
  ClipboardCheck,
  ClipboardList,
  CloudSun,
  CloudUpload,
  Coins,
  FileText,
  FlaskConical,
  Gauge,
  GraduationCap,
  Handshake,
  Hourglass,
  Leaf,
  ListChecks,
  MapPin,
  MessageCircle,
  Package,
  Percent,
  QrCode,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  ShoppingBag,
  Sprout,
  Store,
  Ticket,
  TrendingUp,
  Truck,
  Umbrella,
  UserCheck,
  Users,
  Wallet,
  Warehouse,
} from 'lucide-react'
import { Card, EmptyState, ErrorState, Loading } from '../../components/ui'
import { dateOnly, dateTime, money, num } from '../../utils/format'
import { djangoAdminUrl } from '../../services/api'
import { themeFor, TILE_TONES, toneForMetric } from '../../layouts/theme'

/**
 * Renders whatever /api/v1/dashboard/ returned, in the colours of the workspace asking.
 * There is no fallback number anywhere in this file: a zero stays a zero, a null stays an
 * em dash, and every figure here is a live aggregate over this installation's own rows.
 */

const METRIC_ICONS = {
  farms: Sprout,
  farm_area: Leaf,
  active_crops: Leaf,
  crops: Leaf,
  pending_tasks: ListChecks,
  overdue_tasks: AlertCircle,
  unread_alerts: CloudSun,
  soil_tests: FlaskConical,
  live_listings: Store,
  listings: Store,
  purchase_requests: ClipboardList,
  season_income: Coins,
  season_expense: Wallet,
  month_net: BadgeIndianRupee,
  total_spend: BadgeIndianRupee,
  order_value: BadgeIndianRupee,
  rental_revenue: BadgeIndianRupee,
  unread_notifications: Bell,

  available_listings: ShoppingBag,
  sellers: Users,
  my_orders: ClipboardList,
  pending_orders: Hourglass,
  accepted_orders: CalendarCheck,
  completed_orders: CalendarCheck,
  price_records: TrendingUp,

  items: Boxes,
  available_items: Boxes,
  maintenance_items: AlertCircle,
  requests: Hourglass,
  active_bookings: CalendarCheck,
  completed_bookings: CalendarCheck,
  committed_days: CalendarDays,

  queue_unclaimed: Handshake,
  assigned_to_me: ShieldCheck,
  answered: MessageCircle,
  scheduled: CalendarDays,
  articles_published: BookOpen,
  articles_draft: FileText,
  answers_written: GraduationCap,
  questions_answered: Handshake,

  users: Users,
  role_farmer: Sprout,
  role_buyer: ShoppingBag,
  role_equipment: Boxes,
  role_expert: GraduationCap,
  role_admin: ShieldCheck,
  pending_verifications: Hourglass,
  orders: ClipboardList,
  equipment_items: Boxes,
  bookings: CalendarCheck,
  consultations: Handshake,
  consultations_answered: MessageCircle,
  community_posts: MessageCircle,
  ai_answers: Bot,
  fallback_answers: Activity,
  ai_fallback_share: Percent,

  vehicles: Truck,
  available_vehicles: Truck,
  maintenance_vehicles: AlertCircle,
  requests_waiting: Hourglass,
  active_trips: Truck,
  delivered_trips: CalendarCheck,
  freight_value: BadgeIndianRupee,
  committed_tonnes: Boxes,

  facilities: Warehouse,
  available_facilities: Warehouse,
  maintenance_facilities: AlertCircle,
  tonnes_stored: Boxes,
  free_capacity: Boxes,
  released_bookings: CalendarCheck,
  storage_revenue: BadgeIndianRupee,

  societies: Building2,
  members: Users,
  join_requests: UserCheck,
  open_purchases: ClipboardList,
  tonnes_sought: Boxes,
  live_sales: Store,
  tonnes_for_sale: Boxes,
  reserved_tonnes: CalendarCheck,

  visits_scheduled: CalendarDays,
  visits_done: ClipboardCheck,
  observations_recorded: Leaf,
  high_severity: AlertCircle,
  open_follow_ups: ListChecks,
  overdue_follow_ups: AlertCircle,
  farmers_visited: Users,
  villages_covered: MapPin,

  open_tickets: Ticket,
  unassigned_tickets: Hourglass,
  in_progress_tickets: Activity,
  pending_user_tickets: Hourglass,
  resolved_tickets: CalendarCheck,
  urgent_tickets: AlertCircle,
  internal_notes: FileText,
  messages_today: MessageCircle,
  avg_resolution_hours: Percent,

  open_claims: Umbrella,
  insurance_claims_open: Umbrella,
  insurance_paid_out: BadgeIndianRupee,
  policy_cover: ShieldCheck,
  insurance_policies: ShieldCheck,
  season_plans: CalendarRange,
  open_risk_flags: AlertTriangle,
  risk_flags_open: AlertTriangle,
  traceable_lots: QrCode,
  trace_batches: Package,
  trace_published: QrCode,
  trace_scans: ScanLine,
  copilot_briefs: Bot,
  unsynced_changes: CloudUpload,
  unsynced_mutations: CloudUpload,
  sync_batches: RefreshCw,

  role_transporter: Truck,
  role_warehouse: Warehouse,
  role_cooperative: Building2,  role_field_officer: ClipboardCheck,
  role_support: Ticket,
  trips: Truck,
  trips_on_road: CalendarCheck,
  storage_facilities: Warehouse,
  deposits_stored: Boxes,
  society_members: Users,
  bulk_purchases: ClipboardList,
  bulk_sales: Store,
  field_visits: CalendarDays,
  crop_observations: Leaf,
  support_tickets: Ticket,
}

export function metricIcon(key) {
  return METRIC_ICONS[key] || Gauge
}

const tone = (key) => (toneForMetric(key, 1) === 'money' ? 'money' : 'count')

export function metricValue(key, value) {
  if (value === null || value === undefined) return '—'
  if (tone(key) === 'money') return money(value)
  if (typeof value === 'number') return num(value)
  return String(value)
}

const GRID_CLASS = {
  2: 'sm:grid-cols-2',
  3: 'sm:grid-cols-2 lg:grid-cols-3',
  4: 'sm:grid-cols-2 lg:grid-cols-4',
}

export function MetricTile({ entry, role = 'farmer', index = 0 }) {
  const theme = themeFor(role)
  const state = toneForMetric(entry.key, entry.value)
  const tones = TILE_TONES[state] || TILE_TONES.ok
  const Icon = metricIcon(entry.key)
  // .tile::after paints the bottom accent rule with `currentColor`, so the tile root
  // carries the accent text colour; every child sets its own colour explicitly.
  const accent = state === 'ok' ? theme.accentText : tones.accent
  return (
    <div
      className={`tile rise ${accent}`}
      style={{ '--d': `${Math.min(index, 11) * 45}ms` }}
    >
      <div className="flex items-start gap-3">
        <span className={`tile-icon ${tones.wrap}`}>
          <Icon size={18} aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="tile-label">{entry.label}</p>
          <p className="tile-value">{metricValue(entry.key, entry.value)}</p>
        </div>
      </div>
      {entry.hint ? <p className="tile-hint">{entry.hint}</p> : null}
    </div>
  )
}

export function MetricGrid({ metrics, loading, error, onRetry, columns = 4, role = 'farmer' }) {
  if (loading) {
    return (
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: columns * 2 }).map((_, i) => (
          <div key={i} className="tile">
            <div className="skeleton h-10 w-10 rounded-xl" />
            <div className="skeleton mt-3 h-3 w-24" />
            <div className="skeleton mt-2 h-6 w-16" />
          </div>
        ))}
      </div>
    )
  }
  if (error) return <ErrorState error={error} onRetry={onRetry} />
  if (!metrics?.length) return <EmptyState title="No metrics returned" />
  return (
    <div className={`grid gap-3 ${GRID_CLASS[columns] || GRID_CLASS[4]}`}>
      {metrics.map((entry, index) => (
        <MetricTile key={entry.key} entry={entry} role={role} index={index} />
      ))}
    </div>
  )
}

/** Gradient identity band. Everything inside it is text the page already had. */
export function WorkspaceHero({ role, eyebrow, title, tagline, source, generatedAt, mark: MarkIcon, actions, children }) {
  const theme = themeFor(role)
  return (
    <header className={`dash-hero ${theme.hero} px-5 py-6 sm:px-7 sm:py-8`}>
      {MarkIcon && <MarkIcon className="dash-hero-mark" size={210} strokeWidth={1} aria-hidden="true" />}
      <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-5">
        <div className="min-w-0">
          <span className="hero-kicker">
            <span className="hero-live-dot" aria-hidden="true" />
            {eyebrow}
          </span>
          <h1 className="hero-title">{title}</h1>
          {tagline && <p className="hero-tagline">{tagline}</p>}
          <p className="hero-meta">
            Counted live from {source || 'this installation’s database'}
            {generatedAt ? ` · ${dateTime(generatedAt)}` : ''}. A zero means nothing is recorded yet.
          </p>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {children && <div className="mt-5">{children}</div>}
    </header>
  )
}

export function FocusList({
  title,
  subtitle,
  rows,
  loading,
  error,
  onRetry,
  renderItem,
  emptyMessage,
  action,
  role = 'farmer',
  accentBar = true,
}) {
  const theme = themeFor(role)
  return (
    <Card title={title} subtitle={subtitle} action={action} className="relative overflow-hidden">
      {accentBar && <span className={`absolute inset-x-0 top-0 h-1 ${theme.accentBg} opacity-80`} aria-hidden="true" />}
      {loading ? (
        <Loading label="Loading…" rows={2} />
      ) : error ? (
        <ErrorState error={error} onRetry={onRetry} />
      ) : !rows?.length ? (
        <EmptyState title={emptyMessage || 'Nothing here yet.'} />
      ) : (
        <ul className="divide-y divide-forest-50">{rows.map(renderItem)}</ul>
      )}
    </Card>
  )
}

export function QuickLinks({ items, variant = 'solid' }) {
  if (!items?.length) return null
  const solid = 'btn-secondary text-sm'
  const classes = variant === 'glass' ? 'hero-chip' : solid
  return (
    <div className="flex flex-wrap gap-2">
      {items.map(({ to, label, external }) =>
        external ? (
          <a
            key={to}
            href={djangoAdminUrl(to)}
            target="_blank"
            rel="noreferrer"
            className={classes}
          >
            {label}
          </a>
        ) : (
          <Link key={to} to={to} className={classes}>
            {label}
          </Link>
        ),
      )}
    </div>
  )
}

export function dateCell(value) {
  return value ? dateOnly(value) : '—'
}
