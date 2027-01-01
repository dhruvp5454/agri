import { useMemo, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Bell,
  Bot,
  CheckCircle2,
  ClipboardList,
  CloudSun,
  Droplets,
  Eye,
  Inbox,
  KeyRound,
  ListChecks,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
  Store,
  Trash2,
  Wallet,
  Wheat,
} from 'lucide-react'
import { copilot } from '../../services/copilot'
import { useApi } from '../../hooks/useApi'
import { useToast } from '../../context/ToastContext'
import { errorMessage, dateOnly, dateTime, relativeTime } from '../../utils/format'
import { SpeakButton } from '../../i18n/VoiceControls'
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LinkButton,
  Loading,
  PageHeader,
  Select,
  Table,
  Tabs,
} from '../../components/ui'

/**
 * AI Farm Copilot — one permission-scoped daily brief assembled by the backend from this
 * farmer's own farms, crops, weather, tasks, irrigation, ledger, field follow-ups, insurance
 * actions, marketplace orders and unsynced offline changes.
 *
 * Every figure, section and item below is rendered straight from /api/v1/copilot/. Nothing is
 * invented on the client: when the server says the brief is rule-built (mode "rules") we show
 * that and its `reason`, and we never dress it up as an AI answer. Sources the copilot is not
 * allowed to read (community, private consultations, other farmers' rows) are listed as such.
 */

const SOURCE_ICONS = {
  weather: CloudSun,
  calendar_tasks: ListChecks,
  irrigation: Droplets,
  crops: Wheat,
  offline: RefreshCw,
  insurance: ShieldCheck,
  orders: Store,
  field_operations: ClipboardList,
  farms: ShieldCheck,
  farm_finance: Wallet,
  marketplace: Store,
  notifications: Bell,
  copilot: CheckCircle2,
}

const TABS = [
  { value: 'brief', label: "Today's brief" },
  { value: 'checklist', label: 'Do-now checklist' },
  { value: 'sources', label: 'What it reads' },
  { value: 'saved', label: 'Saved briefs' },
]

function ModeBadge({ mode, modelLabel, reason }) {
  if (mode === 'ai') {
    return (
      <Badge tone="success">
        <Sparkles size={12} aria-hidden="true" />
        AI narrative{modelLabel ? ` · ${modelLabel}` : ''}
      </Badge>
    )
  }
  return (
    <Badge tone="warning">
      <KeyRound size={12} aria-hidden="true" />
      Rule-built brief{reason ? ` · ${reason}` : ' · no AI narrative'}
    </Badge>
  )
}

function SectionIcon({ source }) {
  const Icon = SOURCE_ICONS[source] || Bot
  return <Icon size={18} aria-hidden="true" />
}

function BriefSection({ section }) {
  // Spoken text is assembled from the same real items on screen, in the interface
  // language when a translation exists for the label — no separate summary is invented.
  const spoken = [
    section.label,
    ...section.items.map((item) => [item.title, item.detail].filter(Boolean).join('. ')),
  ].join('. ')

  if (section.key === 'all-clear') {
    return (
      <div className="rounded-xl2 border border-forest-200 bg-cream-50 p-5">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 text-forest-600">
            <CheckCircle2 size={22} aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-forest-800">{section.label}</h3>
              <SpeakButton text={spoken} compact />
            </div>
            {section.items.map((item, i) => (
              <p key={i} className="mt-1 text-sm text-forest-600">
                {item.detail}
              </p>
            ))}
          </div>
        </div>
      </div>
    )
  }

  return (
    <section className="relative overflow-hidden rounded-xl2 border border-forest-100 bg-white shadow-card">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-forest-100 px-4 py-3">
        <div className="flex items-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-full bg-forest-50 text-forest-600">
            <SectionIcon source={section.source} />
          </span>
          <div>
            <h3 className="text-sm font-semibold text-forest-900">{section.label}</h3>
            <p className="text-xs text-forest-500">
              source: {section.source} · {section.count} item{section.count === 1 ? '' : 's'}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={section.tone}>{section.count}</Badge>
          <SpeakButton text={spoken} compact />
          <LinkButton to={section.link} variant="secondary" className="text-sm">
            Open <ArrowRight size={14} aria-hidden="true" />
          </LinkButton>
        </div>
      </header>
      <ul className="divide-y divide-forest-50">
        {section.items.map((item, i) => (
          <li key={item.id ?? `${section.key}-${i}`} className="focus-row flex flex-wrap items-start justify-between gap-2 px-4 py-2.5 text-sm">
            <div className="min-w-0">
              <p className="font-medium text-forest-800">{item.title}</p>
              {item.detail ? <p className="text-xs text-forest-500">{item.detail}</p> : null}
            </div>
            {item.meta ? <span className="text-xs text-forest-400">{item.meta}</span> : null}
          </li>
        ))}
      </ul>
    </section>
  )
}

function ChecklistGroup({ title, icon: Icon, rows, empty, link }) {
  return (
    <Card title={title} subtitle={rows.length ? `${rows.length} real record${rows.length === 1 ? '' : 's'}` : undefined}>
      {rows.length === 0 ? (
        <p className="text-sm text-forest-500">{empty}</p>
      ) : (
        <ul className="divide-y divide-forest-100">
          {rows.map((row) => (
            <li key={row.id} className="focus-row flex flex-wrap items-center justify-between gap-2 text-sm">
              <span className="min-w-0 text-forest-800">
                <Icon size={14} className="mr-1 inline align-[-2px]" aria-hidden="true" />
                {row.title}
                {row.farm_name ? <span className="ml-1 text-xs text-forest-500">@ {row.farm_name}</span> : null}
                {row.detail ? <span className="block text-xs text-forest-500">{row.detail}</span> : null}
              </span>
              <LinkButton to={link} variant="ghost" className="text-xs">
                {row.dateLabel || ''}
              </LinkButton>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

export default function Copilot() {
  const toast = useToast()
  const [tab, setTab] = useState('brief')
  const [farmId, setFarmId] = useState('')
  const [saving, setSaving] = useState(false)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const farmsRes = useApi(() => copilot.farms(), [])
  const farmRows = farmsRes.data?.results ?? []

  const briefRes = useApi(
    () => copilot.brief(farmId ? { farm: farmId } : {}),
    [farmId],
  )
  const checklistRes = useApi(
    () => copilot.checklist(farmId ? { farm: farmId } : {}),
    [farmId],
  )
  const sourcesRes = useApi(
    () => copilot.sources(farmId ? { farm: farmId } : {}),
    [farmId],
  )
  const savedRes = useApi(() => copilot.briefs({ page_size: 100 }), [])

  const brief = briefRes.data

  const checklistRows = useMemo(() => {
    const data = checklistRes.data
    if (!data) return { tasks: [], irrigation: [], alerts: [] }
    return {
      tasks: (data.tasks || []).map((t) => ({
        id: t.id, title: t.title, farm_name: t.farm_name,
        detail: t.is_overdue ? 'overdue' : 'due today', dateLabel: dateOnly(t.due_date),
      })),
      irrigation: (data.irrigation || []).map((s) => ({
        id: s.id, title: `${s.method_display} watering`, farm_name: s.farm_name,
        detail: `every ${s.frequency_days} days`, dateLabel: `due ${dateOnly(s.next_due_date)}`,
      })),
      alerts: (data.alerts || []).map((a) => ({
        id: a.id, title: a.alert_type_display, farm_name: a.farm_name,
        detail: a.message, dateLabel: a.severity,
      })),
    }
  }, [checklistRes.data])

  async function saveBrief() {
    setSaving(true)
    try {
      const data = await copilot.saveBrief(farmId ? { farm: farmId } : {})
      toast.success(`Saved ${data.mode === 'ai' ? 'an AI-narrated' : 'a rule-built'} brief snapshot.`)
      savedRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await copilot.removeBrief(deleting.id)
      toast.success('Saved brief deleted.')
      setDeleting(null)
      savedRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  const savedColumns = [
    {
      key: 'headline',
      header: 'Brief',
      render: (row) => (
        <div>
          <p className="font-medium text-forest-800">{row.headline || 'Saved brief'}</p>
          <p className="text-xs text-forest-500">
            {row.section_count} section{row.section_count === 1 ? '' : 's'} · {row.item_count} item
            {row.item_count === 1 ? '' : 's'}
            {row.farm_name ? ` · ${row.farm_name}` : ' · all farms'}
          </p>
        </div>
      ),
    },
    {
      key: 'mode',
      header: 'Mode',
      render: (row) => <ModeBadge mode={row.mode} modelLabel={row.model_label} reason={null} />,
    },
    {
      key: 'generated_at',
      header: 'Saved',
      render: (row) => (
        <span title={dateTime(row.generated_at)} className="text-xs text-forest-500">
          {relativeTime(row.generated_at)}
        </span>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Farm Copilot"
        description="A prioritised daily brief built only from your own records — farms, crops, weather, tasks, irrigation, ledger, follow-ups, insurance, orders and offline changes. Optional AI narrative runs through the assistant provider; with no key configured this is a rule-built brief, never an AI answer."
        breadcrumbs={[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Farm Copilot' }]}
        actions={
          <>
            <Button variant="secondary" icon={RefreshCw} onClick={briefRes.reload} disabled={briefRes.loading}>
              Refresh
            </Button>
            <Button icon={Save} onClick={saveBrief} loading={saving}>
              Save today&rsquo;s brief
            </Button>
          </>
        }
      />

      <Card title="Farm scope" subtitle="Narrow the brief to one of your farms, or leave it across all of them.">
        {farmsRes.loading ? (
          <Loading label="Loading your farms…" rows={1} />
        ) : farmsRes.error ? (
          <ErrorState error={farmsRes.error} onRetry={farmsRes.reload} />
        ) : farmRows.length === 0 ? (
          <p className="text-sm text-forest-500">
            You have no farms yet, so the copilot has nothing to summarise.{' '}
            <LinkButton to="/farms" variant="ghost" className="text-sm">Add your first farm</LinkButton>
          </p>
        ) : (
          <div className="max-w-sm">
            <Select
              id="copilot-farm"
              value={farmId}
              onChange={(e) => setFarmId(e.target.value)}
              placeholder="All my farms"
              options={farmRows.map((f) => ({ value: String(f.id), label: f.name }))}
            />
          </div>
        )}
      </Card>

      <Tabs tabs={TABS} active={tab} onChange={setTab} />

      {tab === 'brief' && (
        <div className="space-y-4">
          {briefRes.loading ? (
            <Loading label="Assembling your brief…" rows={4} />
          ) : briefRes.error ? (
            <ErrorState error={briefRes.error} onRetry={briefRes.reload} />
          ) : brief ? (
            <>
              <Card className="relative overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <span className="grid h-10 w-10 place-items-center rounded-full bg-forest-50 text-forest-600">
                      <Bot size={20} aria-hidden="true" />
                    </span>
                    <div>
                      <p className="text-xs uppercase tracking-wide text-forest-400">
                        {dateOnly(brief.date)} · {brief.scope}
                      </p>
                      <h2 className="text-base font-semibold text-forest-900">{brief.headline}</h2>
                    </div>
                  </div>
                  <ModeBadge mode={brief.mode} modelLabel={brief.model_label} reason={brief.reason} />
                </div>
                {brief.narrative ? (
                  <p className="mt-3 rounded-lg bg-forest-50 px-3 py-2 text-sm text-forest-800">
                    <Sparkles size={14} className="mr-1 inline align-[-2px]" aria-hidden="true" />
                    {brief.narrative}
                  </p>
                ) : (
                  <p className="mt-3 text-sm text-forest-500">
                    {brief.mode === 'ai'
                      ? 'The AI provider returned no narrative for this brief.'
                      : 'This brief was assembled by the deterministic priority rules from your own records — no AI model ran. Enable an assistant API key on the server to attach an optional narrative.'}
                  </p>
                )}
              </Card>

              {brief.sections.map((section) => (
                <BriefSection key={section.key} section={section} />
              ))}
            </>
          ) : null}
        </div>
      )}

      {tab === 'checklist' && (
        <div className="space-y-4">
          {checklistRes.loading ? (
            <Loading label="Building your checklist…" rows={3} />
          ) : checklistRes.error ? (
            <ErrorState error={checklistRes.error} onRetry={checklistRes.reload} />
          ) : checklistRes.data ? (
            <>
              <div className="flex flex-wrap items-center gap-3">
                <Badge tone="warning">{checklistRes.data.counts.tasks_due} tasks due</Badge>
                <Badge tone="info">{checklistRes.data.counts.irrigation_today} irrigation today</Badge>
                <Badge tone="danger">{checklistRes.data.counts.high_alerts} high-severity alerts</Badge>
                <span className="text-xs text-forest-500">Date {dateOnly(checklistRes.data.date)} · {checklistRes.data.farm_name || 'all farms'}</span>
              </div>
              {checklistRes.data.is_empty ? (
                <EmptyState
                  icon={CheckCircle2}
                  title="Nothing on the do-now list"
                  message="No task is overdue or due today, no irrigation is scheduled for today, and there are no unread high-severity weather alerts."
                />
              ) : (
                <div className="grid gap-4 lg:grid-cols-2">
                  <ChecklistGroup title="Due tasks" icon={ListChecks} rows={checklistRows.tasks} link="/tasks"
                    empty="No tasks are overdue or due today." />
                  <ChecklistGroup title="Irrigation today" icon={Droplets} rows={checklistRows.irrigation} link="/irrigation"
                    empty="No active watering schedule is due today." />
                  <ChecklistGroup title="High-severity weather alerts" icon={CloudSun} rows={checklistRows.alerts} link="/alerts"
                    empty="No unread high-severity weather alerts. (Model advisories, never official emergency warnings.)" />
                </div>
              )}
            </>
          ) : null}
        </div>
      )}

      {tab === 'sources' && (
        <Card
          title="What the copilot reads"
          subtitle="Row counts are your own records only. Sources you are not asked to see (community, private consultations, other farmers, assistant transcripts) are never read."
        >
          {sourcesRes.loading ? (
            <Loading label="Checking sources…" rows={4} />
          ) : sourcesRes.error ? (
            <ErrorState error={sourcesRes.error} onRetry={sourcesRes.reload} />
          ) : sourcesRes.data ? (
            <>
              <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-forest-500">
                <Eye size={14} aria-hidden="true" />
                <span>{sourcesRes.data.read_scope}</span>
                <span className="ml-2">Never reads:</span>
                {sourcesRes.data.never_reads.map((n) => (
                  <Badge key={n} tone="neutral">{n}</Badge>
                ))}
              </div>
              <Table
                columns={[
                  {
                    key: 'source',
                    header: 'Source',
                    render: (row) => (
                      <span className="flex items-center gap-2 font-medium text-forest-800">
                        <SectionIcon source={row.source} />
                        {row.label}
                        <span className="text-xs font-normal text-forest-400">({row.app})</span>
                      </span>
                    ),
                  },
                  {
                    key: 'count',
                    header: 'Your rows',
                    align: 'right',
                    render: (row) => (row.count === null || row.count === undefined ? '—' : row.count),
                  },
                  {
                    key: 'status',
                    header: 'Status',
                    render: (row) =>
                      row.status === 'available' ? (
                        <Badge tone="success">available</Badge>
                      ) : (
                        <Badge tone="warning">unavailable</Badge>
                      ),
                  },
                  {
                    key: 'reason',
                    header: 'Notes',
                    render: (row) => (
                      <span className="text-xs text-forest-500">
                        {row.status === 'unavailable' && row.reason ? row.reason : (
                          <LinkButton to={row.link} variant="ghost" className="text-xs">Open</LinkButton>
                        )}
                      </span>
                    ),
                  },
                ]}
                rows={sourcesRes.data.sources}
                rowKey={(row) => row.source}
              />
            </>
          ) : null}
        </Card>
      )}

      {tab === 'saved' && (
        <Card
          title="Saved briefs"
          subtitle="Snapshots you asked the copilot to keep. Each one is yours and can be deleted here."
          action={
            <Button variant="secondary" icon={RefreshCw} onClick={savedRes.reload} disabled={savedRes.loading}>
              Refresh
            </Button>
          }
        >
          {savedRes.loading ? (
            <Loading label="Loading saved briefs…" />
          ) : savedRes.error ? (
            <ErrorState error={savedRes.error} onRetry={savedRes.reload} />
          ) : savedRes.data?.results?.length ? (
            <Table
              columns={savedColumns}
              rows={savedRes.data.results}
              rowKey={(row) => row.id}
              actions={(row) => (
                <Button
                  variant="danger"
                  icon={Trash2}
                  onClick={() => setDeleting(row)}
                  disabled={!row.can_delete}
                  aria-label={`Delete saved brief ${row.id}`}
                >
                  Delete
                </Button>
              )}
            />
          ) : (
            <EmptyState
              icon={Inbox}
              title="No saved briefs yet"
              message="Use “Save today’s brief” to keep a snapshot of what the copilot saw on a given day."
              action={
                <Button icon={Save} onClick={saveBrief} loading={saving}>
                  Save today&rsquo;s brief
                </Button>
              }
            />
          )}
        </Card>
      )}

      <p className="flex items-start gap-2 rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        <AlertCircle size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
        The copilot summarises real rows only. A count of zero or a dash is genuine: it means
        nothing is recorded, never a hidden estimate. Insurance and offline figures appear once
        those modules exist; until then the source is reported unavailable rather than guessed.
      </p>

      <ConfirmDialog
        open={Boolean(deleting)}
        title="Delete this saved brief?"
        message="This snapshot is removed from your history. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
