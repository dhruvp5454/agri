import { Link } from 'react-router-dom'
import { Package, Store, Warehouse } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { dashboard } from '../../services'
import { workspaceFor } from '../../layouts/nav'
import { themeFor } from '../../layouts/theme'
import { num } from '../../utils/format'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero, dateCell } from './shared'

const OPERATION_LINKS = [
  { to: '/storage/facilities', label: 'Add or edit a storage site', hint: 'capacity in tonnes, rate per tonne-day, open or under maintenance' },
  { to: '/storage/bookings', label: 'Decide on incoming deposits', hint: 'approve, check in and release the loads at your sites' },
  { to: '/storage/market', label: 'See all storage sites', hint: 'what every operator offers and how much space is free' },
]

/**
 * Warehouse Operator workspace. Every figure is what `/api/v1/dashboard/?role=warehouse`
 * counted over this account's own facilities and deposits — no number is built here.
 */
export default function StorageDashboard() {
  const res = useApi(() => dashboard.load('warehouse'), [])
  const data = res.data
  const workspace = workspaceFor('warehouse')
  const theme = themeFor('warehouse')

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="warehouse"
        eyebrow="Warehouse workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source={data?.source}
        generatedAt={data?.generated_at}
        mark={Warehouse}
        actions={
          <QuickLinks
            variant="glass"
            items={[
              { to: '/storage/facilities', label: 'My storage sites' },
              { to: '/storage/bookings', label: 'Deposit requests' },
            ]}
          />
        }
      />

      <MetricGrid
        role="warehouse"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <FocusList
          role="warehouse"
          title="Deposits waiting for your decision"
          subtitle="Requested loads only — nothing is booked into your capacity until you approve it"
          rows={data?.focus?.pending_deposits}
          loading={res.loading}
          error={res.error}
          onRetry={res.reload}
          emptyMessage="No deposit request is waiting for a decision right now."
          action={
            <Link to="/storage/bookings" className="btn-ghost text-sm">
              Open deposits
            </Link>
          }
          renderItem={(row) => (
            <li key={row.id} className="focus-row flex items-center gap-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-forest-800">
                  {row.commodity} · {num(row.quantity_tonnes)} t
                </span>
                <span className="block text-xs text-forest-500">
                  {row.depositor} at {row.facility} · deposit {dateCell(row.deposit_date)}
                </span>
              </span>
              <Link
                to="/storage/bookings"
                className={`rounded-lg border px-2.5 py-1 text-xs font-semibold ${theme.chip}`}
              >
                Decide
              </Link>
            </li>
          )}
        />

        <FocusList
          role="warehouse"
          title="Run your storage business"
          subtitle="The three screens this workspace is built on"
          rows={OPERATION_LINKS}
          renderItem={(row) => (
            <li key={row.to + row.label} className="focus-row">
              <Link to={row.to} className="block">
                <span className="flex items-center gap-1.5 text-sm font-semibold text-forest-800 hover:text-chill-700">
                  {row.to === '/storage/market' ? (
                    <Store size={14} aria-hidden="true" />
                  ) : row.to === '/storage/bookings' ? (
                    <Package size={14} aria-hidden="true" />
                  ) : (
                    <Warehouse size={14} aria-hidden="true" />
                  )}
                  {row.label}
                </span>
                <span className="block text-xs text-forest-500">{row.hint}</span>
              </Link>
            </li>
          )}
        />
      </div>

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        What these numbers are: “Tonnes stored right now” sums the deposits at your own sites whose
        status is approved or stored, so a request still awaiting your decision reserves nothing.
        “Free capacity” is your rated capacity minus those tonnes. Both count the tonnes people
        typed — AgriSathi has no weighbridge or scale integration, so a mis-keyed quantity is not
        caught here. “Charges on released loads” is the sum of the figures the server wrote into each
        booking when it was released (site rate × tonnes × days from the deposit date); nothing is
        invoiced, collected or marked paid, and payment is settled directly with the depositor. The
        API stores no temperature, humidity or other sensor readings, so cold storage and hermetic
        sites are described by text and by the declared power-backup hours only — there is no live
        monitoring to report.
      </p>
    </div>
  )
}
