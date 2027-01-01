import { Link } from 'react-router-dom'
import { ClipboardCheck } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { dashboard } from '../../services'
import { workspaceFor } from '../../layouts/nav'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero } from './shared'

/**
 * Renders /api/v1/dashboard/?role=field_officer. The eight metric keys are exactly the ones
 * field_operations/dashboard.py is contracted to return; nothing here pads them with a number
 * the backend did not send, and the focus rows are real visit and task rows.
 */
export default function FieldDashboard() {
  const res = useApi(() => dashboard.load('field_officer'), [])
  const data = res.data
  const workspace = workspaceFor('field_officer')
  const focus = data?.focus
  const focusRows = Array.isArray(focus?.items) ? focus.items : Array.isArray(focus) ? focus : []

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="field_officer"
        eyebrow="Field Officer workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source={data?.source}
        generatedAt={data?.generated_at}
        mark={ClipboardCheck}
        actions={
          <QuickLinks
            variant="glass"
            items={[
              { to: '/field/visits', label: 'Farm visits' },
              { to: '/field/observations', label: 'Observations' },
              { to: '/field/follow-ups', label: 'Follow-ups' },
            ]}
          />
        }
      />

      <MetricGrid
        role="field_officer"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
        columns={4}
      />

      <FocusList
        role="field_officer"
        title={focus?.title || 'Next up in the field'}
        subtitle="The visits coming due and the follow-ups already past their date — live rows, not a forecast"
        rows={focusRows}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
        emptyMessage="No visit is due and no follow-up is overdue right now."
        action={
          <Link to="/field/visits" className="btn-ghost text-sm">
            Open Visits
          </Link>
        }
        renderItem={(row, i) => (
          <li key={`${row.to}-${i}`} className="focus-row flex items-start gap-3">
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold text-forest-800">{row.label}</span>
              {row.hint ? <span className="block text-xs text-forest-500">{row.hint}</span> : null}
            </span>
            <Link to={row.to || '/field/visits'} className="btn-secondary text-xs hover:border-earth-300 hover:text-earth-700">
              Open
            </Link>
          </li>
        )}
      />

      {/* Static navigation, not data — the three screens this workspace owns. */}
      <FocusList
        role="field_officer"
        title="Run your fieldwork"
        subtitle="Every link below is an existing AgriSathi screen"
        rows={[
          { to: '/field/visits', label: 'Book and work through farm visits', hint: 'schedule → start → outcome note; the farmer can cancel' },
          { to: '/field/observations', label: 'Record what you saw in the crop', hint: 'type, severity and notes per farm, tied to a visit' },
          { to: '/field/follow-ups', label: 'Turn a finding into a task', hint: 'due date and assignee, overdue computed from the date' },
          { to: '/help', label: 'Ask support about your own account', hint: 'workspace grants, logins and billing questions' },
        ]}
        renderItem={(row) => (
          <li key={row.to} className="focus-row">
            <Link to={row.to} className="block">
              <span className="block text-sm font-semibold text-forest-800 hover:text-earth-700">{row.label}</span>
              <span className="block text-xs text-forest-500">{row.hint}</span>
            </Link>
          </li>
        )}
      />

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        These figures are counted live over the visits where you are the recorded officer, the
        observations you filed, and the follow-up tasks you own — an administrator sees the whole
        platform instead. “Visits completed” counts a visit only once you have written its outcome
        note, and “overdue follow-ups” is a plain date comparison, so a task nobody closed simply
        grows older rather than being escalated. High-severity observations and farmers or villages
        covered are counts of what officers chose to record: an unvisited farm contributes nothing,
        so this is a record of your own coverage, not of the district’s crop health. AgriSathi
        verifies none of it — there is no attendance device, no GPS or photo proof, no pest database
        and no yield measurement, so nothing here can show that a visit physically happened or that
        an advised treatment worked. No money moves through any of these rows.
      </p>
    </div>
  )
}
