import { ExternalLink, ShieldCheck } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { dashboard } from '../../services'
import { djangoAdminUrl } from '../../services/api'
import { workspaceFor } from '../../layouts/nav'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero } from './shared'

export default function AdminDashboard() {
  const res = useApi(() => dashboard.overview(), [])
  const data = res.data
  const workspace = workspaceFor('admin')
  const links = data?.focus?.admin_links ?? []
  const fallbackShare = data?.focus?.ai_fallback_share

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="admin"
        eyebrow="Administrator workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source="every account on this installation"
        generatedAt={data?.generated_at}
        mark={ShieldCheck}
        actions={
          <QuickLinks
            variant="glass"
            items={[{ to: '/django/admin/', label: 'Django admin', external: true }]}
          />
        }
      >
        {fallbackShare !== null && fallbackShare !== undefined && (
          <div className="hero-glass max-w-md">
            <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-white/70">
              Assistant traffic
            </p>
            <p className="mt-1 text-sm font-semibold text-white">{fallbackShare}% offline knowledge-base replies</p>
            <p className="text-xs text-white/70">
              A configuration signal, not a quality score — it rises when no AI key is set or the
              provider failed.
            </p>
          </div>
        )}
      </WorkspaceHero>

      <MetricGrid
        role="admin"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
      />

      <FocusList
        role="admin"
        title="Where administration happens"
        subtitle="AgriSathi reuses Django’s own admin site instead of a second CRUD UI"
        rows={links}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
        emptyMessage="No admin sections returned."
        renderItem={(link) => (
          <li key={link.url} className="focus-row">
            <a
              href={djangoAdminUrl(link.url)}
              target="_blank"
              rel="noreferrer"
              className="flex items-center justify-between gap-3"
            >
              <span className="text-sm font-semibold text-forest-800">{link.label}</span>
              <span className="flex items-center gap-1 text-xs font-medium text-command-600">
                Open <ExternalLink size={13} aria-hidden="true" />
              </span>
            </a>
          </li>
        )}
      />

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        Verify experts, revoke workspaces, remove listings and inspect order disputes in Django
        admin — your AgriSathi administrator grant also sets the staff flag, so those pages open for
        you. Nothing on this screen writes to the database.
      </p>
    </div>
  )
}
