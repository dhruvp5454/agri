import { Link } from 'react-router-dom'
import { ShoppingBag } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { dashboard } from '../../services'
import { workspaceFor } from '../../layouts/nav'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero } from './shared'

export default function BuyerDashboard() {
  const res = useApi(() => dashboard.load('buyer'), [])
  const data = res.data
  const workspace = workspaceFor('buyer')

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="buyer"
        eyebrow="Buyer workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source={data?.source}
        generatedAt={data?.generated_at}
        mark={ShoppingBag}
        actions={<QuickLinks variant="glass" items={[{ to: '/marketplace', label: 'Browse produce' }]} />}
      />

      <MetricGrid
        role="buyer"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <FocusList
          role="buyer"
          title="Freshest listings"
          subtitle="Newest produce farmers have put up for sale"
          rows={data?.focus?.freshest_listings}
          loading={res.loading}
          error={res.error}
          onRetry={res.reload}
          emptyMessage="No farmer has listed produce yet."
          action={<Link to="/marketplace" className="btn-ghost text-sm">All listings</Link>}
          renderItem={(row) => (
            <li key={row.id} className="focus-row flex items-center gap-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-forest-800">{row.crop}</span>
                <span className="block text-xs text-forest-500">
                  {row.quantity} {row.unit} · ₹{row.price_per_unit} · {row.state}
                </span>
              </span>
              <Link to="/orders" className="btn-secondary text-xs">Order</Link>
            </li>
          )}
        />

        <FocusList
          role="buyer"
          title="Your purchasing path"
          subtitle="Every step below is an existing AgriSathi screen"
          rows={[
            { to: '/marketplace', label: 'Browse and search produce', hint: 'filter by crop, state and price' },
            { to: '/orders', label: 'Track your purchase requests', hint: 'pending, accepted, completed' },
            { to: '/mandi', label: 'Compare mandi prices', hint: 'reference rates before you offer' },
          ]}
          renderItem={(row) => (
            <li key={row.to} className="focus-row">
              <Link to={row.to} className="block">
                <span className="block text-sm font-semibold text-forest-800 hover:text-market-700">{row.label}</span>
                <span className="block text-xs text-forest-500">{row.hint}</span>
              </Link>
            </li>
          )}
        />
      </div>

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        Placing a purchase request needs the buyer workspace on your account; Django rejects it
        with HTTP 403 if the grant is missing. Saved favourites and invoice downloads are not
        built yet, so this dashboard offers no buttons for them.
      </p>
    </div>
  )
}
