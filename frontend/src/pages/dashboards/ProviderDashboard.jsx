import { Link } from 'react-router-dom'
import { Boxes } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { dashboard } from '../../services'
import { workspaceFor } from '../../layouts/nav'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero, dateCell, metricValue } from './shared'

export default function ProviderDashboard() {
  const res = useApi(() => dashboard.load('equipment'), [])
  const data = res.data
  const workspace = workspaceFor('equipment')

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="equipment"
        eyebrow="Provider workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source={data?.source}
        generatedAt={data?.generated_at}
        mark={Boxes}
        actions={<QuickLinks variant="glass" items={[{ to: '/bookings', label: 'Booking requests' }]} />}
      />

      <MetricGrid
        role="equipment"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <FocusList
          role="equipment"
          title="Requests waiting on you"
          subtitle="Approve or reject them — the farmer is notified either way"
          rows={data?.focus?.requests_waiting}
          loading={res.loading}
          error={res.error}
          onRetry={res.reload}
          emptyMessage="No booking requests are waiting for a decision."
          action={<Link to="/bookings" className="btn-ghost text-sm">Open Bookings</Link>}
          renderItem={(row) => (
            <li key={row.id} className="focus-row flex items-center gap-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-forest-800">{row.equipment}</span>
                <span className="block text-xs text-forest-500">
                  {row.renter} · {dateCell(row.start_date)} → {dateCell(row.end_date)} ·{' '}
                  {metricValue('rental_revenue', row.quoted_total)}
                </span>
              </span>
              <Link to="/bookings" className="btn-secondary text-xs hover:border-rig-300 hover:text-rig-700">
                Decide
              </Link>
            </li>
          )}
        />

        <FocusList
          role="equipment"
          title="Run your rental business"
          subtitle="Existing AgriSathi screens for providers"
          rows={[
            { to: '/equipment', label: 'List and price machinery', hint: 'daily rate, deposit, availability window' },
            { to: '/bookings', label: 'Approve or reject reservations', hint: 'overlap is checked server-side' },
            { to: '/equipment', label: 'Mark maintenance', hint: 'status stops new bookings' },
          ]}
          renderItem={(row) => (
            <li key={row.to + row.label} className="focus-row">
              <Link to={row.to} className="block">
                <span className="block text-sm font-semibold text-forest-800 hover:text-rig-700">{row.label}</span>
                <span className="block text-xs text-forest-500">{row.hint}</span>
              </Link>
            </li>
          )}
        />
      </div>

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        Rental income here is the sum of completed bookings on your own machines. Location
        tracking and invoice generation are not implemented. Maintenance history is under
        <Link to="/provider/maintenance" className="link"> Maintenance Log</Link> and customer
        reviews are under <Link to="/provider/reviews" className="link">Rental Reviews</Link>.
      </p>
    </div>
  )
}
