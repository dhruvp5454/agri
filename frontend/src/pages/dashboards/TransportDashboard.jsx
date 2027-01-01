import { Link } from 'react-router-dom'
import { Truck } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { dashboard } from '../../services'
import { workspaceFor } from '../../layouts/nav'
import { num } from '../../utils/format'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero, dateCell, metricValue } from './shared'

export default function TransportDashboard() {
  const res = useApi(() => dashboard.load('transporter'), [])
  const data = res.data
  const workspace = workspaceFor('transporter')

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="transporter"
        eyebrow="Transporter workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source={data?.source}
        generatedAt={data?.generated_at}
        mark={Truck}
        actions={
          <QuickLinks
            variant="glass"
            items={[
              { to: '/transport/fleet', label: 'My vehicles' },
              { to: '/transport/trips', label: 'Trip requests' },
            ]}
          />
        }
      />

      <MetricGrid
        role="transporter"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <FocusList
          role="transporter"
          title="Requests waiting on you"
          subtitle="Accept or reject them — the requester is notified either way"
          rows={data?.focus?.requests_waiting}
          loading={res.loading}
          error={res.error}
          onRetry={res.reload}
          emptyMessage="No trip request is waiting for your decision."
          action={
            <Link to="/transport/trips" className="btn-ghost text-sm">
              Open Trips
            </Link>
          }
          renderItem={(row) => (
            <li key={row.id} className="focus-row flex items-center gap-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-forest-800">{row.cargo}</span>
                <span className="block text-xs text-forest-500">
                  {row.requester} · {row.vehicle} · {num(row.quantity_tonnes)} t ·{' '}
                  {row.pickup_location} → {row.drop_location}
                </span>
                <span className="block text-xs text-forest-500">
                  Pickup {dateCell(row.pickup_date)} · {metricValue('freight_value', row.quoted_cost)}
                </span>
              </span>
              <Link
                to="/transport/trips"
                className="btn-secondary text-xs hover:border-haul-300 hover:text-haul-700"
              >
                Decide
              </Link>
            </li>
          )}
        />

        <FocusList
          role="transporter"
          title="Run your transport business"
          subtitle="Every link below is an existing AgriSathi screen"
          rows={[
            {
              to: '/transport/fleet',
              label: 'List and price your vehicles',
              hint: 'capacity, ₹ per km, fixed charge per trip, maintenance status',
            },
            {
              to: '/transport/trips',
              label: 'Answer trip requests and move them along',
              hint: 'accept → send off → deliver; the server owns the status rules',
            },
            {
              to: '/transport/market',
              label: 'Browse every vehicle on the books',
              hint: 'including a peer transporter’s truck when yours is full',
            },
          ]}
          renderItem={(row) => (
            <li key={row.to} className="focus-row">
              <Link to={row.to} className="block">
                <span className="block text-sm font-semibold text-forest-800 hover:text-haul-700">
                  {row.label}
                </span>
                <span className="block text-xs text-forest-500">{row.hint}</span>
              </Link>
            </li>
          )}
        />
      </div>

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        These figures are counted live over the vehicles registered to you and the trips booked
        on them. “Quoted value of delivered trips” sums the quoted cost stored on each trip when it
        was created — the fixed charge plus ₹ per km × distance when the requester gave a distance,
        the fixed charge alone otherwise. It is a quote between two parties: AgriSathi invoices
        nothing and settles nothing, so no button here takes a payment. There is no GPS feed, no
        driver app and no driver records anywhere in the logistics module, so nothing on this screen
        tracks where a truck is — a trip only changes state when the vehicle owner presses a button
        on the Trips page. Accepting a trip does not block the vehicle’s calendar either: the server
        checks load against capacity, the vehicle’s status and the order of the dates, but not
        overlapping bookings. Hiding a link here changes nothing about access; Django answers 403 on
        the endpoints themselves.
      </p>
    </div>
  )
}
