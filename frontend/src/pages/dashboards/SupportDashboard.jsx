import { Link } from 'react-router-dom'
import { LifeBuoy } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { dashboard } from '../../services'
import { workspaceFor } from '../../layouts/nav'
import { FocusList, MetricGrid, QuickLinks, WorkspaceHero } from './shared'

/**
 * Renders /api/v1/dashboard/?role=support. Nine metric keys, exactly the set
 * support/dashboard.py is contracted to emit. For an agent the queue is scoped to tickets
 * assigned to them plus the unassigned ones; an administrator is told so by the backend hint.
 */
export default function SupportDashboard() {
  const res = useApi(() => dashboard.load('support'), [])
  const data = res.data
  const workspace = workspaceFor('support')
  const focus = data?.focus
  const focusRows = Array.isArray(focus?.items)
    ? focus.items
    : Array.isArray(focus?.tickets)
      ? focus.tickets
      : Array.isArray(focus)
        ? focus
        : []

  return (
    <div className="space-y-6">
      <WorkspaceHero
        role="support"
        eyebrow="Support Staff workspace"
        title={workspace.label}
        tagline={workspace.tagline}
        source={data?.source}
        generatedAt={data?.generated_at}
        mark={LifeBuoy}
        actions={
          <QuickLinks
            variant="glass"
            items={[
              { to: '/support/tickets', label: 'Ticket queue' },
              { to: '/help', label: 'My own tickets' },
            ]}
          />
        }
      />

      <MetricGrid
        role="support"
        metrics={data?.metrics}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
        columns={3}
      />

      <FocusList
        role="support"
        title={focus?.title || 'Most urgent in the queue'}
        subtitle="The five tickets carrying the highest priority and no answer yet — real rows, newest activity first"
        rows={focusRows}
        loading={res.loading}
        error={res.error}
        onRetry={res.reload}
        emptyMessage="Nothing is open and unattended in your queue."
        action={
          <Link to="/support/tickets" className="btn-ghost text-sm">
            Open the queue
          </Link>
        }
        renderItem={(row, i) => (
          <li key={`${row.label}-${i}`} className="focus-row flex items-start gap-3">
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold text-forest-800">{row.label}</span>
              {row.hint ? <span className="block text-xs text-forest-500">{row.hint}</span> : null}
            </span>
            <Link to={row.to || '/support/tickets'} className="btn-secondary text-xs hover:border-relay-300 hover:text-relay-700">
              Answer
            </Link>
          </li>
        )}
      />

      {/* Static navigation, not data — where a support agent actually works. */}
      <FocusList
        role="support"
        title="Work the queue"
        subtitle="Every link below is an existing AgriSathi screen"
        rows={[
          { to: '/support/tickets', label: 'Answer, assign, resolve and close tickets', hint: 'internal notes stay hidden from the requester' },
          { to: '/help', label: 'Your own tickets', hint: 'anything you raise as a user of the platform' },
          { to: '/orders', label: 'Orders a user is asking about', hint: 'read the order the ticket refers to before answering' },
          { to: '/transport/trips', label: 'Transport trips', hint: 'the trip a booking complaint points at' },
          { to: '/storage/bookings', label: 'Storage deposits', hint: 'deposit records behind a cold-storage ticket' },
          { to: '/notifications', label: 'Alerts feed', hint: 'what the platform told you since you last looked' },
        ]}
        renderItem={(row) => (
          <li key={row.to} className="focus-row">
            <Link to={row.to} className="block">
              <span className="block text-sm font-semibold text-forest-800 hover:text-relay-700">{row.label}</span>
              <span className="block text-xs text-forest-500">{row.hint}</span>
            </Link>
          </li>
        )}
      />

      <p className="rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        What these numbers are: counts over the tickets this installation actually holds — open,
        unassigned, in progress, waiting on the user, resolved, urgent — plus the messages filed
        today and the internal notes among them. For an agent the queue is scoped to tickets assigned
        to them and the unassigned ones; an administrator sees every ticket on the platform.
        “Average resolution time” is the arithmetic mean of resolved-at minus created-at over the
        resolved tickets in the window, and its hint says how many tickets that mean covers: with
        none resolved it reads 0.0, not a plausible default. There is no first-response target and no
        SLA anywhere in the support module, so nothing here says a ticket is late — only that a
        priority label was set. AgriSathi asks no user whether they were satisfied and runs no survey,
        so no satisfaction score exists or is implied; a resolved ticket means an agent pressed a
        button, not that the farmer’s problem is fixed. No money is moved, refunded or traced by any
        of this.
      </p>
    </div>
  )
}
