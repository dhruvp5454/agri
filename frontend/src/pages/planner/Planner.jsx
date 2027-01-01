import { useMemo, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  ChevronDown,
  ClipboardCheck,
  Database,
  Eye,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Table2,
  Target,
  Timer,
  TrendingUp,
  Wallet,
  XCircle,
} from 'lucide-react'
import { planner } from '../../services/planner'
import { useApi } from '../../hooks/useApi'
import { useToast } from '../../context/ToastContext'
import { dateOnly, dateTime, errorMessage, money, relativeTime, toDateInputValue } from '../../utils/format'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  LinkButton,
  Loading,
  Modal,
  PageHeader,
  Select,
  StatusBadge,
  Table,
  Tabs,
  TextArea,
  TextInput,
} from '../../components/ui'

/**
 * AgriSathi AI Farm Action Planner.
 *
 * The whole product brief for a recommendation card is rendered straight from
 * /api/v1/planner/ — title, farm and crop, why, the records it was built from, priority,
 * suggested timing, a cost range or the explicit reason no cost can be estimated, a confidence
 * band with its stated reason, the timestamp of the underlying data, the method, a safety
 * warning, and the accept / dismiss / schedule controls. Accepting writes a real `FarmTask`;
 * scoring it later writes an outcome the next plan quotes back to you.
 *
 * Nothing here is invented on the client. A null cost is shown as a null cost, a low-confidence
 * suggestion says why it is low, and the rulebook version is displayed rather than an "AI" label.
 */

const TABS = [
  { value: 'plan', label: 'Action plan' },
  { value: 'history', label: 'Your decisions' },
  { value: 'sources', label: 'What it reads' },
  { value: 'outcomes', label: 'Outcome report' },
]

const PRIORITY_TONES = { high: 'danger', medium: 'warning', low: 'neutral' }
const CONFIDENCE_TONES = { high: 'success', medium: 'info', low: 'warning' }
const GAP_TONES = { missing: 'danger', stale: 'warning', expired: 'danger', unavailable: 'warning' }

/** Local calendar day, because a task date must never slip across the UTC boundary. */
function todayInput() {
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

function renderValue(value) {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'yes' : 'no'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function CostBlock({ action }) {
  if (action.has_cost_band) {
    const same = Number(action.cost_min) === Number(action.cost_max)
    return (
      <div>
        <p className="flex items-center gap-1.5 font-medium text-forest-800">
          <Wallet size={14} aria-hidden="true" />
          {same ? money(action.cost_min) : `${money(action.cost_min)} – ${money(action.cost_max)}`}
        </p>
        <p className="text-xs text-forest-500">{action.cost_basis}</p>
      </div>
    )
  }
  return (
    <div>
      <p className="flex items-center gap-1.5 font-medium text-forest-700">
        <Wallet size={14} aria-hidden="true" />
        No cost figure
      </p>
      <p className="text-xs text-forest-500">{action.cost_unavailable_reason}</p>
    </div>
  )
}

function Meta({ icon: Icon, label, children }) {
  return (
    <div className="min-w-0">
      <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-forest-400">
        <Icon size={12} aria-hidden="true" />
        {label}
      </p>
      <div className="mt-0.5 text-sm text-forest-700">{children}</div>
    </div>
  )
}

function ActionCard({ action, busy, onAccept, onSchedule, onDismiss, onReopen, onOutcome }) {
  const isOpen = action.status === 'pending' || action.status === 'scheduled'
  const taskDone = Boolean(action.task && action.task.completed_at)
  const canScore = action.status === 'accepted' && (!action.task || taskDone)

  return (
    <article className="overflow-hidden rounded-xl2 border border-forest-100 bg-white shadow-card">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-forest-100 bg-cream-50 px-4 py-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={PRIORITY_TONES[action.priority] || 'neutral'}>
              {action.priority_display} priority
            </Badge>
            <StatusBadge status={action.status} label={action.status_display} />
          </div>
          <h3 className="mt-2 text-base font-semibold text-forest-900">{action.title}</h3>
          <p className="mt-0.5 text-xs text-forest-500">
            {action.farm_name}
            {action.crop_name ? ` · ${action.crop_name}` : ''}
            {' '}· rule <code className="rounded bg-cream-100 px-1">{action.rule_key}</code> · rulebook{' '}
            {action.rule_version}
          </p>
        </div>
        <div className="text-right text-xs text-forest-500">
          <p>Generated</p>
          <p title={dateTime(action.generated_at)}>{relativeTime(action.generated_at)}</p>
        </div>
      </header>

      <div className="space-y-3 px-4 py-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wide text-forest-400">
            Why this is on your plan
          </p>
          <p className="mt-0.5 text-sm text-forest-800">{action.reason}</p>
        </div>
        {action.detail ? (
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-forest-400">
              What to do
            </p>
            <p className="mt-0.5 text-sm text-forest-700">{action.detail}</p>
          </div>
        ) : null}

        {action.outcome_context ? (
          <p className="flex items-start gap-2 rounded-lg border border-forest-200 bg-forest-50 px-3 py-2 text-sm text-forest-800">
            <ClipboardCheck size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
            {action.outcome_context}
          </p>
        ) : null}

        <div className="grid gap-3 border-t border-forest-50 pt-3 sm:grid-cols-2">
          <Meta icon={CalendarClock} label="Suggested timing">
            <p className="font-medium text-forest-800">{dateOnly(action.suggested_date)}</p>
            <p className="text-xs text-forest-500">{action.timing_note}</p>
            {action.scheduled_for ? (
              <p className="text-xs text-forest-600">You scheduled it for {dateOnly(action.scheduled_for)}.</p>
            ) : null}
          </Meta>

          <Meta icon={Wallet} label="Estimated cost">
            <CostBlock action={action} />
          </Meta>

          <Meta icon={Target} label="Confidence">
            <p className="flex items-center gap-1.5">
              <Badge tone={CONFIDENCE_TONES[action.confidence] || 'neutral'}>
                {action.confidence_display}
              </Badge>
            </p>
            <p className="mt-0.5 text-xs text-forest-500">{action.confidence_reason}</p>
          </Meta>

          <Meta icon={Timer} label="Data as of">
            <p className="font-medium text-forest-800" title={dateTime(action.data_as_of)}>
              {dateTime(action.data_as_of)}
              {action.is_stale ? <Badge tone="warning" className="ml-2">outdated</Badge> : null}
            </p>
            {action.staleness_note ? (
              <p className="text-xs text-forest-500">{action.staleness_note}</p>
            ) : null}
          </Meta>

          <Meta icon={Sparkles} label="How this was derived">
            <p className="text-forest-800">{action.method_display}</p>
            <p className="text-xs text-forest-500">{action.method_label}</p>
          </Meta>

          <Meta icon={Database} label="Records read">
            {action.source_tables?.length ? (
              <ul className="flex flex-wrap gap-1">
                {action.source_tables.map((table) => (
                  <li key={table}>
                    <span className="rounded bg-cream-100 px-1.5 py-0.5 font-mono text-[11px] text-forest-700">
                      {table}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <span className="text-xs text-forest-500">No table row backs this suggestion.</span>
            )}
          </Meta>
        </div>

        {action.supporting_data && Object.keys(action.supporting_data).length ? (
          <details className="rounded-lg border border-forest-100 bg-cream-50">
            <summary className="flex cursor-pointer items-center gap-2 px-3 py-2 text-xs font-semibold text-forest-700">
              <ChevronDown size={14} aria-hidden="true" />
              The exact figures behind this card
            </summary>
            <dl className="grid gap-x-4 gap-y-1 border-t border-forest-100 px-3 py-2 text-xs sm:grid-cols-2">
              {Object.entries(action.supporting_data).map(([key, value]) => (
                <div key={key} className="flex justify-between gap-3 border-b border-forest-50 py-1 last:border-0">
                  <dt className="text-forest-500">{key.replace(/_/g, ' ')}</dt>
                  <dd className="text-right font-medium text-forest-800">{renderValue(value)}</dd>
                </div>
              ))}
            </dl>
          </details>
        ) : null}

        {action.warning ? (
          <p className="flex items-start gap-2 rounded-lg border border-harvest-400/40 bg-cream-100 px-3 py-2 text-xs text-forest-800">
            <ShieldAlert size={14} className="mt-0.5 shrink-0 text-harvest-600" aria-hidden="true" />
            {action.warning}
          </p>
        ) : null}

        {action.task ? (
          <div className="rounded-lg border border-forest-200 bg-white px-3 py-2">
            <p className="flex flex-wrap items-center gap-2 text-sm text-forest-800">
              <CheckCircle2 size={15} className="text-forest-600" aria-hidden="true" />
              Became task #{action.task.id}: {action.task.title}
              <StatusBadge status={action.task.status} label={action.task.status_display} />
              <span className="text-xs text-forest-500">due {dateOnly(action.task.due_date)}</span>
              {action.task.is_overdue ? <Badge tone="danger">overdue</Badge> : null}
            </p>
            {action.task.completed_at ? (
              <p className="mt-0.5 text-xs text-forest-500">
                Completed {dateTime(action.task.completed_at)}.
              </p>
            ) : null}
            <LinkButton to={action.task.link || '/tasks'} variant="ghost" className="mt-1 text-xs">
              Open in Calendar &amp; Tasks <ArrowRight size={12} aria-hidden="true" />
            </LinkButton>
          </div>
        ) : null}

        {action.decision_note && !canScore ? (
          <p className="text-xs text-forest-500">
            Your note: <span className="text-forest-700">{action.decision_note}</span>
            {action.decided_at ? ` (${relativeTime(action.decided_at)})` : ''}
          </p>
        ) : null}

        {action.outcome ? (
          <p className="flex flex-wrap items-center gap-2 rounded-lg bg-forest-50 px-3 py-2 text-xs text-forest-800">
            Outcome recorded {dateOnly(action.outcome_recorded_at)}:
            <Badge tone={action.outcome === 'improved' ? 'success' : action.outcome === 'worse' ? 'danger' : 'neutral'}>
              {action.outcome_display}
            </Badge>
            {action.outcome_note ? <span className="text-forest-600">“{action.outcome_note}”</span> : null}
          </p>
        ) : null}
      </div>

      <footer className="flex flex-wrap items-center gap-2 border-t border-forest-100 bg-cream-50 px-4 py-3">
        {isOpen ? (
          <>
            <Button
              icon={CheckCircle2}
              onClick={() => onAccept(action)}
              loading={busy === action.id}
              disabled={Boolean(busy)}
            >
              Accept — create the task
            </Button>
            <Button variant="secondary" icon={CalendarClock} onClick={() => onSchedule(action)} disabled={Boolean(busy)}>
              Schedule for later
            </Button>
            <Button variant="ghost" icon={XCircle} onClick={() => onDismiss(action)} disabled={Boolean(busy)}>
              Dismiss
            </Button>
          </>
        ) : null}
        {action.status === 'accepted' ? (
          canScore ? (
            <Button icon={ClipboardCheck} onClick={() => onOutcome(action)} disabled={Boolean(busy)}>
              {action.outcome ? 'Update the outcome' : 'Record what happened'}
            </Button>
          ) : (
            <p className="flex items-center gap-2 text-xs text-forest-500">
              <AlertCircle size={14} aria-hidden="true" />
              The task is still open — mark it done in{' '}
              <LinkButton to="/tasks" variant="ghost" className="text-xs">Calendar &amp; Tasks</LinkButton>
              {' '}and the planner will let you score the outcome.
            </p>
          )
        ) : null}
        {action.status === 'dismissed' || action.status === 'expired' ? (
          <Button variant="secondary" icon={RotateCcw} onClick={() => onReopen(action)} loading={busy === action.id} disabled={Boolean(busy)}>
            Reopen this suggestion
          </Button>
        ) : null}
        {action.link ? (
          <LinkButton to={action.link} variant="ghost" className="ml-auto text-sm">
            Open the records <ArrowRight size={14} aria-hidden="true" />
          </LinkButton>
        ) : null}
      </footer>
    </article>
  )
}

function GapPanel({ gaps }) {
  return (
    <Card
      title="Missing, outdated or unavailable data"
      subtitle="What the planner could not read for the farms in scope. A gap here means the plan says less, not that anything was guessed."
    >
      {!gaps ? (
        <Loading label="Checking your records…" rows={2} />
      ) : gaps.length === 0 ? (
        <p className="flex items-center gap-2 text-sm text-forest-600">
          <CheckCircle2 size={16} className="text-forest-600" aria-hidden="true" />
          Nothing missing — a soil test, a fresh cached forecast, an active crop and ledger entries
          are all present for this scope.
        </p>
      ) : (
        <ul className="divide-y divide-forest-100">
          {gaps.map((gap, i) => (
            <li key={`${gap.source}-${gap.state}-${i}`} className="flex flex-wrap items-start gap-2 py-2 text-sm">
              <Badge tone={GAP_TONES[gap.state] || 'warning'}>{gap.state}</Badge>
              {gap.farm ? (
                <span className="shrink-0 text-xs font-medium uppercase tracking-wide text-forest-400">
                  {gap.farm}
                </span>
              ) : null}
              <span className="min-w-0 flex-1 text-forest-700">{gap.detail}</span>
              {gap.as_of ? <span className="text-xs text-forest-400">record: {dateOnly(gap.as_of)}</span> : null}
              {gap.link ? (
                <LinkButton to={gap.link} variant="ghost" className="text-xs">
                  Fix it <ArrowRight size={12} aria-hidden="true" />
                </LinkButton>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

export default function Planner() {
  const toast = useToast()
  const [tab, setTab] = useState('plan')
  const [farmId, setFarmId] = useState('')
  const [cropId, setCropId] = useState('')
  const [historyStatus, setHistoryStatus] = useState('')
  const [busy, setBusy] = useState(null)
  const [generating, setGenerating] = useState(false)
  const [lastRun, setLastRun] = useState(null)
  const [dialog, setDialog] = useState(null)
  const [form, setForm] = useState({ date: '', note: '', reason: '', outcome: '' })

  const optionsRes = useApi(() => planner.options(), [])
  const opts = optionsRes.data
  const farms = opts?.farms ?? []
  const farmCrops = useMemo(
    () => (opts?.crops ?? []).filter((crop) => !farmId || String(crop.farm) === String(farmId)),
    [opts, farmId],
  )

  const scope = {}
  if (farmId) scope.farm = farmId
  if (cropId) scope.crop = cropId

  const planRes = useApi(() => planner.plan(scope), [farmId, cropId])
  const historyRes = useApi(
    () => planner.actions({ ...scope, ...(historyStatus ? { status: historyStatus } : {}), page_size: 100 }),
    [farmId, cropId, historyStatus],
  )
  const sourcesRes = useApi(() => planner.sources(farmId ? { farm: farmId } : {}), [farmId])
  const outcomesRes = useApi(() => planner.outcomes(farmId ? { farm: farmId } : {}), [farmId])

  const plan = planRes.data

  function setScopeFarm(value) {
    setFarmId(value)
    setCropId('')
  }

  function openDialog(kind, action) {
    const suggested = toDateInputValue(action.scheduled_for || action.suggested_date)
    const floor = todayInput()
    setForm({
      date: !suggested || suggested < floor ? floor : suggested,
      note: '',
      reason: '',
      outcome: '',
    })
    setDialog({ kind, action })
  }

  async function generate() {
    setGenerating(true)
    try {
      const data = await planner.generate(scope)
      setLastRun(data)
      const c = data.counts
      toast.success(
        `Plan rebuilt from your records — ${c.newly_created} new, ${c.refreshed} refreshed, ` +
          `${c.carried_forward} carried forward, ${c.expired} no longer applicable.`,
      )
      await Promise.all([planRes.reload(), historyRes.reload(), outcomesRes.reload()])
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setGenerating(false)
    }
  }

  async function submitDialog() {
    if (!dialog) return
    const { kind, action } = dialog
    setBusy(action.id)
    try {
      let data
      if (kind === 'accept') data = await planner.accept(action.id, { due_date: form.date, note: form.note })
      else if (kind === 'schedule') data = await planner.schedule(action.id, form.date, form.note)
      else if (kind === 'dismiss') data = await planner.dismiss(action.id, form.reason)
      else if (kind === 'outcome') data = await planner.recordOutcome(action.id, form.outcome, form.note)
      else if (kind === 'reopen') data = await planner.reopen(action.id)
      toast.success(data.message || 'Saved.')
      setDialog(null)
      await Promise.all([planRes.reload(), historyRes.reload(), outcomesRes.reload()])
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusy(null)
    }
  }

  async function reopenDirectly(action) {
    setBusy(action.id)
    try {
      const data = await planner.reopen(action.id)
      toast.success(data.message || 'Reopened as a suggestion.')
      await Promise.all([planRes.reload(), historyRes.reload()])
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusy(null)
    }
  }

  const needsFarm = !optionsRes.loading && !optionsRes.error && farms.length === 0

  const outcomeColumns = [
    {
      key: 'rule_key',
      header: 'Rule',
      render: (row) => (
        <div>
          <p className="font-medium text-forest-800">{row.sample_title}</p>
          <p className="text-xs text-forest-500">
            <code className="rounded bg-cream-100 px-1">{row.rule_key}</code> · {row.farms.join(', ')}
          </p>
        </div>
      ),
    },
    { key: 'suggested', header: 'Suggested', align: 'right', render: (row) => row.suggested },
    { key: 'accepted', header: 'Accepted', align: 'right', render: (row) => row.accepted },
    { key: 'dismissed', header: 'Dismissed', align: 'right', render: (row) => row.dismissed },
    { key: 'tasks_completed', header: 'Tasks done', align: 'right', render: (row) => row.tasks_completed },
    {
      key: 'outcomes',
      header: 'Outcomes you recorded',
      render: (row) =>
        Object.keys(row.outcomes).length ? (
          <span className="flex flex-wrap gap-1">
            {Object.entries(row.outcomes).map(([value, count]) => (
              <Badge key={value} tone={value === 'improved' ? 'success' : value === 'worse' ? 'danger' : 'neutral'}>
                {value.replace(/_/g, ' ')} × {count}
              </Badge>
            ))}
          </span>
        ) : (
          <span className="text-xs text-forest-400">none recorded</span>
        ),
    },
  ]

  const sourceColumns = [
    {
      key: 'source',
      header: 'Table read',
      render: (row) => (
        <div>
          <p className="font-medium text-forest-800">{row.label}</p>
          <p className="font-mono text-xs text-forest-500">{row.table}</p>
        </div>
      ),
    },
    {
      key: 'count',
      header: 'Your rows',
      align: 'right',
      render: (row) => (row.count === null || row.count === undefined ? '—' : row.count),
    },
    {
      key: 'as_of',
      header: 'Newest record',
      render: (row) => (row.as_of ? <span className="text-xs text-forest-600">{dateOnly(row.as_of)}</span> : <span className="text-xs text-forest-400">—</span>),
    },
    { key: 'used_for', header: 'Used for', render: (row) => <span className="text-xs text-forest-600">{row.used_for}</span> },
    {
      key: 'link',
      header: '',
      align: 'right',
      render: (row) => (
        <LinkButton to={row.link} variant="ghost" className="text-xs">
          Open <ArrowRight size={12} aria-hidden="true" />
        </LinkButton>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Farm Action Planner"
        description="Pick a farm and a crop, and the planner reads your own soil tests, crop stage, tasks, cached weather and ledger, tells you what is missing, and turns the rest into prioritised actions you can accept, schedule or dismiss. An accepted action becomes a real calendar task; scoring it later writes an outcome the next plan quotes back."
        breadcrumbs={[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Action Planner' }]}
        actions={
          <>
            <Button variant="secondary" icon={RotateCcw} onClick={planRes.reload} disabled={planRes.loading}>
              Reload plan
            </Button>
            <Button icon={Target} onClick={generate} loading={generating} disabled={needsFarm}>
              {plan?.actions?.length ? 'Re-read my records' : 'Build my plan'}
            </Button>
          </>
        }
      />

      {optionsRes.loading ? (
        <Loading label="Loading your farms and crops…" rows={2} />
      ) : optionsRes.error ? (
        <ErrorState error={optionsRes.error} onRetry={optionsRes.reload} />
      ) : needsFarm ? (
        <EmptyState
          icon={Database}
          title="The planner has nothing to read yet"
          message="A plan is built from your own farm, crop, soil and ledger rows. Add a farm first — the planner will not describe ground it has no record of."
          action={<LinkButton to="/farms">Add your first farm</LinkButton>}
        />
      ) : (
        <Card title="Plan scope" subtitle="Narrow to one farm, and to one of its crops, or plan across every farm you own.">
          <div className="grid gap-4 sm:grid-cols-2 lg:max-w-2xl">
            <Field label="Farm" htmlFor="planner-farm">
              <Select
                id="planner-farm"
                value={farmId}
                onChange={(e) => setScopeFarm(e.target.value)}
                placeholder="All my farms"
                options={farms.map((farm) => ({ value: String(farm.id), label: farm.name }))}
              />
            </Field>
            <Field
              label="Crop"
              htmlFor="planner-crop"
              hint={farmId ? undefined : 'Choose a farm first to pick one of its crops.'}
            >
              <Select
                id="planner-crop"
                value={cropId}
                onChange={(e) => setCropId(e.target.value)}
                placeholder="Every crop in scope"
                disabled={!farmId}
                options={farmCrops.map((crop) => ({
                  value: String(crop.id),
                  label: `${crop.crop_name}${crop.variety ? ` (${crop.variety})` : ''} — ${crop.status_display}`,
                }))}
              />
            </Field>
          </div>
          {lastRun ? (
            <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-forest-600">
              <Badge tone="info">rulebook {lastRun.rule_version}</Badge>
              <span>
                Last rebuild {relativeTime(lastRun.generated_at)} for {lastRun.scope} ·{' '}
                {lastRun.counts.open} open action{lastRun.counts.open === 1 ? '' : 's'}
              </span>
              {lastRun.counts.suppressed_dismissed > 0 ? (
                <span>
                  · {lastRun.counts.suppressed_dismissed} suggestion{lastRun.counts.suppressed_dismissed === 1 ? '' : 's'}{' '}
                  held back because you dismissed{' '}
                  {lastRun.counts.suppressed_dismissed === 1 ? 'it' : 'them'}
                </span>
              ) : null}
            </div>
          ) : null}
        </Card>
      )}

      <Tabs tabs={TABS} active={tab} onChange={setTab} />

      {tab === 'plan' && (
        <div className="space-y-4">
          {planRes.loading ? (
            <Loading label="Assembling your plan…" rows={4} />
          ) : planRes.error ? (
            <ErrorState error={planRes.error} onRetry={planRes.reload} />
          ) : plan ? (
            <>
              <div className="flex flex-wrap items-center gap-2 text-xs text-forest-600">
                <Badge tone="neutral">{plan.counts.open} open</Badge>
                <Badge tone="danger">{plan.counts.high} high priority</Badge>
                <Badge tone="warning">{plan.counts.awaiting_your_decision} awaiting your decision</Badge>
                <Badge tone="info">{plan.counts.scheduled} scheduled</Badge>
                <Badge tone="success">{plan.counts.accepted} accepted</Badge>
                <span className="ml-1">
                  {dateOnly(plan.date)} · {plan.scope} · rulebook {plan.rule_version}
                </span>
              </div>

              <GapPanel gaps={plan.data_gaps} />

              {plan.actions.length === 0 ? (
                <EmptyState
                  icon={CheckCircle2}
                  title={lastRun ? 'Nothing needs your attention right now' : 'No plan built yet'}
                  message={
                    lastRun
                      ? 'Every open suggestion was decided or no longer applies, and the rules found nothing new in your records. Re-read the records after you add a soil test, a crop or a ledger entry.'
                      : 'The planner only shows suggestions once it has read your records and saved them as a plan. Building one writes rows you can decide on — nothing external is called.'
                  }
                  action={
                    <Button icon={Target} onClick={generate} loading={generating}>
                      {lastRun ? 'Re-read my records' : 'Build my plan'}
                    </Button>
                  }
                />
              ) : (
                <div className="space-y-4">
                  {plan.actions.map((action) => (
                    <ActionCard
                      key={action.id}
                      action={action}
                      busy={busy}
                      onAccept={(a) => openDialog('accept', a)}
                      onSchedule={(a) => openDialog('schedule', a)}
                      onDismiss={(a) => openDialog('dismiss', a)}
                      onReopen={reopenDirectly}
                      onOutcome={(a) => openDialog('outcome', a)}
                    />
                  ))}
                </div>
              )}
            </>
          ) : null}
        </div>
      )}

      {tab === 'history' && (
        <Card
          title="Every action you have been shown"
          subtitle="Including the ones you dismissed, the ones that went by unused and the tasks they became."
          action={
            <div className="w-48">
              <Select
                id="history-status"
                value={historyStatus}
                onChange={(e) => setHistoryStatus(e.target.value)}
                placeholder="All statuses"
                options={(opts?.statuses ?? []).map((entry) => ({
                  value: entry.value,
                  label: entry.label,
                }))}
              />
            </div>
          }
        >
          {historyRes.loading ? (
            <Loading label="Loading your decisions…" />
          ) : historyRes.error ? (
            <ErrorState error={historyRes.error} onRetry={historyRes.reload} />
          ) : historyRes.data?.results?.length ? (
            <div className="space-y-4">
              {historyRes.data.results.map((action) => (
                <ActionCard
                  key={action.id}
                  action={action}
                  busy={busy}
                  onAccept={(a) => openDialog('accept', a)}
                  onSchedule={(a) => openDialog('schedule', a)}
                  onDismiss={(a) => openDialog('dismiss', a)}
                  onReopen={reopenDirectly}
                  onOutcome={(a) => openDialog('outcome', a)}
                />
              ))}
            </div>
          ) : (
            <EmptyState
              icon={Table2}
              title="Nothing decided yet"
              message="Build a plan and act on a card — each decision, schedule and outcome is kept here against your own records."
            />
          )}
        </Card>
      )}

      {tab === 'sources' && (
        <div className="space-y-4">
          <Card
            title="What the planner reads"
            subtitle="Row counts are your own records only, for the farm in scope or all of them."
          >
            {sourcesRes.loading ? (
              <Loading label="Counting your rows…" />
            ) : sourcesRes.error ? (
              <ErrorState error={sourcesRes.error} onRetry={sourcesRes.reload} />
            ) : sourcesRes.data ? (
              <>
                <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-forest-500">
                  <Eye size={14} aria-hidden="true" />
                  <span>{sourcesRes.data.read_scope}</span>
                </div>
                <Table
                  columns={sourceColumns}
                  rows={sourcesRes.data.sources}
                  rowKey={(row) => row.source}
                />
              </>
            ) : null}
          </Card>
          {sourcesRes.data ? (
            <div className="grid gap-4 lg:grid-cols-2">
              <Card title="Never read">
                <ul className="flex flex-wrap gap-2">
                  {sourcesRes.data.never_reads.map((item) => (
                    <li key={item}>
                      <Badge tone="neutral">{item}</Badge>
                    </li>
                  ))}
                </ul>
              </Card>
              <Card title="What this planner does not do">
                <ul className="space-y-1.5 text-sm text-forest-700">
                  {sourcesRes.data.does_not_do.map((item) => (
                    <li key={item} className="flex items-start gap-2">
                      <AlertCircle size={14} className="mt-0.5 shrink-0 text-forest-400" aria-hidden="true" />
                      {item}
                    </li>
                  ))}
                </ul>
              </Card>
            </div>
          ) : null}
        </div>
      )}

      {tab === 'outcomes' && (
        <div className="space-y-4">
          {outcomesRes.loading ? (
            <Loading label="Building your report…" rows={3} />
          ) : outcomesRes.error ? (
            <ErrorState error={outcomesRes.error} onRetry={outcomesRes.reload} />
          ) : outcomesRes.data ? (
            <>
              <div className="flex flex-wrap items-center gap-2 text-xs text-forest-600">
                <Badge tone="neutral">{outcomesRes.data.totals.suggested} suggested</Badge>
                <Badge tone="success">{outcomesRes.data.totals.accepted} accepted</Badge>
                <Badge tone="danger">{outcomesRes.data.totals.dismissed} dismissed</Badge>
                <Badge tone="info">
                  {outcomesRes.data.totals.tasks_completed} task{outcomesRes.data.totals.tasks_completed === 1 ? '' : 's'} completed
                </Badge>
                <Badge tone="warning">
                  {outcomesRes.data.totals.outcomes_recorded} outcome{outcomesRes.data.totals.outcomes_recorded === 1 ? '' : 's'} recorded
                </Badge>
                <span className="ml-1">scope: {outcomesRes.data.scope}</span>
              </div>
              {typeof outcomesRes.data.totals.decision_rate === 'number' ? (
                <p className="text-sm text-forest-600">
                  You have decided on{' '}
                  {Math.round(outcomesRes.data.totals.decision_rate * 100)}% of everything the planner
                  has shown you.
                </p>
              ) : null}
              <Card title="By rule">
                {outcomesRes.data.by_rule.length ? (
                  <Table
                    columns={outcomeColumns}
                    rows={outcomesRes.data.by_rule}
                    rowKey={(row) => row.rule_key}
                  />
                ) : (
                  <EmptyState
                    icon={TrendingUp}
                    title="No actions suggested yet"
                    message="Once you build a plan, this report counts your own decisions and outcomes rule by rule."
                  />
                )}
              </Card>
              <Card title="Outcomes you recorded">
                {outcomesRes.data.recent_outcomes.length ? (
                  <ul className="divide-y divide-forest-100">
                    {outcomesRes.data.recent_outcomes.map((row) => (
                      <li key={row.action_id} className="flex flex-wrap items-start justify-between gap-2 py-2 text-sm">
                        <span className="min-w-0">
                          <span className="font-medium text-forest-800">{row.title}</span>
                          <span className="block text-xs text-forest-500">
                            {row.farm}
                            {row.crop ? ` · ${row.crop}` : ''}
                            {row.note ? ` — “${row.note}”` : ''}
                          </span>
                        </span>
                        <span className="flex items-center gap-2">
                          <Badge tone={row.outcome === 'improved' ? 'success' : row.outcome === 'worse' ? 'danger' : 'neutral'}>
                            {row.outcome_label}
                          </Badge>
                          <span className="text-xs text-forest-400">{dateOnly(row.recorded_on)}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-forest-500">
                    No outcomes recorded yet. Accept an action, finish its task, then tell the
                    planner what actually happened.
                  </p>
                )}
              </Card>
              <p className="text-xs text-forest-500">{outcomesRes.data.note}</p>
            </>
          ) : null}
        </div>
      )}

      <p className="flex items-start gap-2 rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        <AlertTriangle size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
        These are documented agricultural rules applied to your own records, not a model that
        diagnoses your field. A cost range is the min and max of what you yourself paid; when that
        ledger is empty the card says so instead of inventing a number. Recording an outcome
        changes how the next plan words that rule — the planner does not retrain itself and never
        claims it got smarter.
      </p>

      <Modal
        open={Boolean(dialog)}
        title={
          dialog?.kind === 'accept'
            ? 'Accept this action'
            : dialog?.kind === 'schedule'
              ? 'Schedule for later'
              : dialog?.kind === 'dismiss'
                ? 'Dismiss this suggestion'
                : 'Record what actually happened'
        }
        onClose={() => setDialog(null)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setDialog(null)}>
              Cancel
            </Button>
            <Button
              variant={dialog?.kind === 'dismiss' ? 'danger' : 'primary'}
              onClick={submitDialog}
              loading={busy === dialog?.action?.id}
              disabled={
                (dialog?.kind === 'dismiss' && !form.reason.trim()) ||
                (dialog?.kind === 'outcome' && !form.outcome)
              }
            >
              {dialog?.kind === 'accept'
                ? 'Create the task'
                : dialog?.kind === 'schedule'
                  ? 'Park it on that date'
                  : dialog?.kind === 'dismiss'
                    ? 'Dismiss it'
                    : 'Save the outcome'}
            </Button>
          </>
        }
      >
        {dialog ? (
          <div className="space-y-4">
            <p className="text-sm font-medium text-forest-800">{dialog.action.title}</p>
            <p className="text-xs text-forest-500">
              {dialog.action.farm_name}
              {dialog.action.crop_name ? ` · ${dialog.action.crop_name}` : ''} · suggested{' '}
              {dateOnly(dialog.action.suggested_date)}
            </p>

            {dialog.kind === 'accept' ? (
              <>
                <Field
                  label="Task due date"
                  htmlFor="accept-date"
                  required
                  hint={
                    dialog.action.rule_key?.startsWith('task.overdue.')
                      ? 'This suggestion came from a task already on your calendar, so accepting it moves that task to this date instead of creating a duplicate.'
                      : 'A real calendar task is created on this date. It appears in Calendar & Tasks, on your dashboard and in the copilot checklist.'
                  }
                >
                  <TextInput
                    id="accept-date"
                    type="date"
                    min={todayInput()}
                    value={form.date}
                    onChange={(e) => setForm({ ...form, date: e.target.value })}
                  />
                </Field>
                <Field label="Your note (optional)" htmlFor="accept-note">
                  <TextArea
                    id="accept-note"
                    rows={2}
                    value={form.note}
                    onChange={(e) => setForm({ ...form, note: e.target.value })}
                    placeholder="What you actually plan to do, and how much."
                  />
                </Field>
              </>
            ) : null}

            {dialog.kind === 'schedule' ? (
              <>
                <Field
                  label="Keep it until"
                  htmlFor="schedule-date"
                  required
                  hint="Parks the suggestion on a date without creating a task. Accepting it later makes the task."
                >
                  <TextInput
                    id="schedule-date"
                    type="date"
                    min={todayInput()}
                    value={form.date}
                    onChange={(e) => setForm({ ...form, date: e.target.value })}
                  />
                </Field>
                <Field label="Why you are parking it (optional)" htmlFor="schedule-note">
                  <TextArea
                    id="schedule-note"
                    rows={2}
                    value={form.note}
                    onChange={(e) => setForm({ ...form, note: e.target.value })}
                  />
                </Field>
              </>
            ) : null}

            {dialog.kind === 'dismiss' ? (
              <Field
                label="Why are you dismissing this?"
                htmlFor="dismiss-reason"
                required
                error={!form.reason.trim() ? 'A reason is needed — it is shown back to you and held for 180 days.' : undefined}
                hint="The planner holds this suggestion back for a documented window instead of nagging you, and quotes your reason if it ever comes back."
              >
                <TextArea
                  id="dismiss-reason"
                  rows={3}
                  value={form.reason}
                  onChange={(e) => setForm({ ...form, reason: e.target.value })}
                  placeholder="Already done / not relevant to this field / no labour for it this season."
                />
              </Field>
            ) : null}

            {dialog.kind === 'outcome' ? (
              <>
                <Field label="What happened after you did it?" htmlFor="outcome-choice" required>
                  <Select
                    id="outcome-choice"
                    value={form.outcome}
                    onChange={(e) => setForm({ ...form, outcome: e.target.value })}
                    placeholder="Choose what you observed"
                    options={(opts?.outcomes ?? []).map((entry) => ({
                      value: entry.value,
                      label: entry.label,
                    }))}
                  />
                </Field>
                <Field
                  label="What did you see? (optional)"
                  htmlFor="outcome-note"
                  hint="Your words are quoted on the next plan's card for this same rule."
                >
                  <TextArea
                    id="outcome-note"
                    rows={3}
                    value={form.note}
                    onChange={(e) => setForm({ ...form, note: e.target.value })}
                  />
                </Field>
                <p className="text-xs text-forest-500">
                  Recording this changes the wording and the stated confidence of the next suggestion
                  from the same rule. It does not retrain any model, and the planner will not claim
                  it improved on its own.
                </p>
              </>
            ) : null}
          </div>
        ) : null}
      </Modal>
    </div>
  )
}
