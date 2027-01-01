import { Link } from 'react-router-dom'
import { Building2 } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { dashboard } from '../../services'
import { workspaceFor } from '../../layouts/nav'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero, dateCell, metricValue } from './shared'

/**
 * Renders /api/v1/dashboard/?role=cooperative. The focus keys below (join_requests,
 * open_purchases) are the only two cooperatives/dashboard.py emits — nothing here is
 * padded with rows the backend did not send.
 */
export default function CooperativeDashboard() {
  const res = useApi(() => dashboard.load('cooperative'), [])
  const data = res.data
  const workspace = workspaceFor('cooperative')

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="cooperative"
        eyebrow="Cooperative workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source={data?.source}
        generatedAt={data?.generated_at}
        mark={Building2}
        actions={
          <QuickLinks
            variant="glass"
            items={[
              { to: '/cooperative/members', label: 'Join requests' },
              { to: '/cooperative/bulk', label: 'Bulk trade' },
            ]}
          />
        }
      />

      <MetricGrid
        role="cooperative"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <FocusList
          role="cooperative"
          title="Join requests to review"
          subtitle="Farmers waiting on your yes or no — the newest five"
          rows={data?.focus?.join_requests}
          loading={res.loading}
          error={res.error}
          onRetry={res.reload}
          emptyMessage="No membership request is waiting for a decision."
          action={<Link to="/cooperative/members" className="btn-ghost text-sm">Open Members</Link>}
          renderItem={(row) => (
            <li key={row.id} className="focus-row flex items-center gap-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-forest-800">{row.farmer}</span>
                <span className="block text-xs text-forest-500">
                  wants to join {row.cooperative} · asked {dateCell(row.created_at)}
                  {row.note ? ` · “${row.note}”` : ''}
                </span>
              </span>
              <Link to="/cooperative/members" className="btn-secondary text-xs">Decide</Link>
            </li>
          )}
        />

        <FocusList
          role="cooperative"
          title="Open bulk input asks"
          subtitle="Asks still taking supplier quotes across your societies"
          rows={data?.focus?.open_purchases}
          loading={res.loading}
          error={res.error}
          onRetry={res.reload}
          emptyMessage="No bulk input ask is open for quotes right now."
          action={<Link to="/cooperative/bulk" className="btn-ghost text-sm">Open Bulk</Link>}
          renderItem={(row) => (
            <li key={row.id} className="focus-row flex items-center gap-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-forest-800">{row.title}</span>
                <span className="block text-xs text-forest-500">
                  {metricValue('tonnes_sought', row.quantity)} {row.unit} · {row.input_type} · {row.cooperative} ·
                  needed {dateCell(row.needed_by)}
                </span>
              </span>
              <Link to="/cooperative/bulk" className="btn-secondary text-xs">Manage</Link>
            </li>
          )}
        />
      </div>

      {/* Static navigation, not data — the three cooperative screens this workspace owns. */}
      <FocusList
        role="cooperative"
        title="Run your society"
        subtitle="Every link below is an existing AgriSathi screen"
        rows={[
          { to: '/cooperative/societies', label: 'Societies', hint: 'create and edit the societies you manage, find others and ask to join' },
          { to: '/cooperative/members', label: 'Members', hint: 'approve or reject join requests, and manage your own memberships' },
          { to: '/cooperative/bulk', label: 'Bulk purchases & sales', hint: 'raise input asks and put bulk produce on offer' },
        ]}
        renderItem={(row) => (
          <li key={row.to} className="focus-row">
            <Link to={row.to} className="block">
              <span className="block text-sm font-semibold text-forest-800 hover:text-olive-700">{row.label}</span>
              <span className="block text-xs text-forest-500">{row.hint}</span>
            </Link>
          </li>
        )}
      />

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        What these numbers really are: “Approved members” counts only memberships a manager has
        approved — a pending request is not yet a member, and the account that runs a society is
        not counted among its members. “Tonnes for sale” and “Tonnes already reserved” sum the
        tonnes your societies recorded on their bulk offers. “Tonnes sought in open asks” sums the
        quantity of each open input ask, but an ask carries its own unit (bag, kg, litre, set), so
        that figure is a quantity total, not a verified tonnage. AgriSathi records what a society
        claims — it verifies nothing against a registrar and moves no money — and there is no
        payment ledger, share ledger or meeting-attendance feature, so none are offered here.
      </p>
    </div>
  )
}
