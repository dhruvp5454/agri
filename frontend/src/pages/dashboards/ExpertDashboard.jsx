import { Link } from 'react-router-dom'
import { GraduationCap } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { consultations, dashboard } from '../../services'
import { workspaceFor } from '../../layouts/nav'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero, dateCell } from './shared'

export default function ExpertDashboard() {
  const res = useApi(() => dashboard.load('expert'), [])
  const queueRes = useApi(() => consultations.queue(), [])
  const data = res.data
  const workspace = workspaceFor('expert')
  const queue = queueRes.data?.results ?? queueRes.data ?? []
  const next = data?.focus?.next_appointments?.[0]

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="expert"
        eyebrow="Expert workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source={data?.source}
        generatedAt={data?.generated_at}
        mark={GraduationCap}
        actions={<QuickLinks variant="glass" items={[{ to: '/consultations', label: 'Open the queue' }]} />}
      >
        {next && (
          <div className="hero-glass max-w-md">
            <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-white/70">
              Your next appointment
            </p>
            <p className="mt-1 text-sm font-semibold text-white">{next.topic}</p>
            <p className="text-xs text-white/70">
              {next.farmer} · {dateCell(next.preferred_date)} · {next.status?.replace(/_/g, ' ')}
            </p>
          </div>
        )}
      </WorkspaceHero>

      <MetricGrid
        role="expert"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <FocusList
          role="expert"
          title="Unclaimed farmer requests"
          subtitle="Claim one to answer it; only the assigned expert can write feedback"
          rows={queue}
          loading={queueRes.loading}
          error={queueRes.error}
          onRetry={queueRes.reload}
          emptyMessage="Every open request has already been claimed."
          action={<Link to="/consultations" className="btn-ghost text-sm">Queue</Link>}
          renderItem={(row) => (
            <li key={row.id} className="focus-row flex items-start gap-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-forest-800">{row.topic}</span>
                <span className="block text-xs text-forest-500">
                  {row.farmer} · wants {dateCell(row.preferred_date)} · {row.status_display}
                </span>
              </span>
              <Link to="/consultations" className="btn-secondary text-xs hover:border-scholar-300 hover:text-scholar-700">
                Review
              </Link>
            </li>
          )}
        />

        <FocusList
          role="expert"
          title="Your next appointments"
          subtitle="Requests you claimed that are still open"
          rows={data?.focus?.next_appointments}
          loading={res.loading}
          error={res.error}
          onRetry={res.reload}
          emptyMessage="Nothing scheduled for you yet."
          renderItem={(row) => (
            <li key={row.id} className="focus-row">
              <span className="block text-sm font-semibold text-forest-800">{row.topic}</span>
              <span className="block text-xs text-forest-500">
                {row.farmer} · {dateCell(row.preferred_date)} · {row.status?.replace(/_/g, ' ')}
              </span>
            </li>
          )}
        />
      </div>

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        Articles: verified experts can publish to the Learning Center through{' '}
        <Link to="/learning" className="link">Learning Center</Link>. Weekly availability, request
        capacity and the public expert profile are managed in{' '}
        <Link to="/expert/profile" className="link">My Expert Profile</Link>. Consultation fees and
        video uploads are not implemented in this build, so no controls for them are shown.
      </p>
    </div>
  )
}
