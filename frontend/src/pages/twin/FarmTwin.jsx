import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  ClipboardList,
  CloudRain,
  Droplets,
  FlaskConical,
  Images,
  Layers,
  Leaf,
  Map as MapIcon,
  MousePointerClick,
  QrCode,
  RefreshCw,
  Ruler,
  ScanLine,
  Sprout,
  Target,
  TriangleAlert,
  Wallet,
} from 'lucide-react'
import { twin } from '../../services/twin'
import { useLanguage } from '../../i18n/LanguageContext'
import { useApi } from '../../hooks/useApi'
import { dateOnly, money, relativeTime } from '../../utils/format'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  LinkButton,
  Loading,
  PageHeader,
  Select,
  StatCard,
  Table,
} from '../../components/ui'

/**
 * AgriSathi Smart Farm Digital Twin.
 *
 * One interactive picture of a farm built entirely from this account's saved rows: the tiles are
 * your crop records sized by the area you recorded, coloured by the growth window your own sowing
 * and harvest dates imply, and annotated with your tasks, your ledger and your saved crop-health
 * rows. Clicking a tile opens that plot's records and the action planner's live suggestions for it.
 *
 * What the twin cannot do is stated on the page, not hidden: AgriSathi stores no land survey, no
 * field-sensor feed and no satellite imagery, so the layout is a derived schematic (`plots[].tile`
 * from the backend) rather than a boundary map, and `limitations` from the API is rendered
 * verbatim. A tile with no recorded area is drawn as a labelled placeholder, never as a guess.
 */

const CANVAS = { width: 100, height: 62 }

const MODES = [
  { value: 'stage', label: 'Growth stage', icon: Sprout },
  { value: 'tasks', label: 'Task pressure', icon: ClipboardList },
  { value: 'cost', label: 'Recorded cost', icon: Wallet },
  { value: 'health', label: 'Crop health', icon: Images },
  { value: 'gaps', label: 'Record gaps', icon: Ruler },
]

const FLAG_TONES = {
  establishment: { tile: 'bg-olive-200 text-olive-900', dot: 'bg-olive-400', label: 'Establishment' },
  vegetative: { tile: 'bg-forest-300 text-forest-950', dot: 'bg-forest-400', label: 'Vegetative' },
  reproductive: { tile: 'bg-forest-500 text-cream-50', dot: 'bg-forest-600', label: 'Flowering' },
  pre_harvest: { tile: 'bg-harvest-400 text-forest-950', dot: 'bg-harvest-500', label: 'Pre-harvest' },
  planned: { tile: 'bg-cream-200 text-earth-800 border-2 border-dashed border-earth-300', dot: 'bg-cream-300', label: 'Planned' },
  harvested: { tile: 'bg-earth-300 text-earth-900', dot: 'bg-earth-400', label: 'Harvested' },
  cancelled: { tile: 'bg-stone-200 text-stone-600', dot: 'bg-stone-400', label: 'Cancelled' },
  past_window: { tile: 'bg-rose-200 text-rose-900', dot: 'bg-rose-400', label: 'Past its harvest date' },
  unknown: { tile: 'bg-cream-100 text-earth-700', dot: 'bg-cream-300', label: 'Dates not recorded' },
}

const PLAIN_TONE = { tile: 'bg-forest-100 text-forest-900', dot: 'bg-forest-300' }

function tileStyle(plot, mode, maxCost) {
  if (mode === 'stage') return FLAG_TONES[plot.flag] || FLAG_TONES.unknown
  if (mode === 'tasks') {
    if (plot.tasks.overdue > 0) return { tile: 'bg-rose-300 text-rose-950', dot: 'bg-rose-500', label: `${plot.tasks.overdue} overdue` }
    if (plot.tasks.open > 0) return { tile: 'bg-harvest-400 text-forest-950', dot: 'bg-harvest-500', label: `${plot.tasks.open} open` }
    return { tile: 'bg-forest-100 text-forest-900', dot: 'bg-forest-300', label: 'No open task' }
  }
  if (mode === 'cost') {
    if (!plot.cost_total) return { tile: 'bg-cream-100 text-earth-600', dot: 'bg-cream-300', label: 'No cost recorded' }
    const share = maxCost ? plot.cost_total / maxCost : 1
    const tone = share > 0.66 ? 'bg-earth-500 text-cream-50'
      : share > 0.33 ? 'bg-earth-300 text-earth-900'
        : 'bg-earth-100 text-earth-800'
    return { tile: tone, dot: 'bg-earth-400', label: money(plot.cost_total) }
  }
  if (mode === 'health') {
    const h = plot.health || {}
    if (h.high_severity > 0) return { tile: 'bg-rose-300 text-rose-950', dot: 'bg-rose-500', label: `${h.high_severity} high-severity note` }
    if (h.observations > 0) return { tile: 'bg-amber-200 text-amber-950', dot: 'bg-amber-400', label: `${h.observations} field observation` }
    if (h.predictions > 0) return { tile: 'bg-olive-200 text-olive-900', dot: 'bg-olive-400', label: `${h.predictions} image analysis` }
    return { tile: 'bg-forest-50 text-forest-700', dot: 'bg-forest-200', label: 'No health record' }
  }
  const gaps = gapCount(plot)
  if (!gaps) return { tile: 'bg-forest-200 text-forest-900', dot: 'bg-forest-400', label: 'Records complete' }
  return { tile: 'bg-amber-200 text-amber-950', dot: 'bg-amber-400', label: `${gaps} field${gaps > 1 ? 's' : ''} still blank` }
}

/** Which fields this plot's own record is missing - straight from the API's nulls. */
function missingFields(plot) {
  const missing = []
  if (!plot.planted_date) missing.push({ label: 'Sowing date', to: '/crops' })
  if (!plot.expected_harvest_date) missing.push({ label: 'Expected harvest date', to: '/crops' })
  if (plot.area === null || plot.area === undefined) missing.push({ label: 'Plot area', to: '/crops' })
  if (!plot.variety) missing.push({ label: 'Variety', to: '/crops' })
  return missing
}

const gapCount = (plot) => missingFields(plot).length

function pct(value, total) {
  return `${(value / total) * 100}%`
}

export default function FarmTwin() {
  const [params, setParams] = useSearchParams()
  const [farmId, setFarmId] = useState(params.get('farm') || '')
  const [plotId, setPlotId] = useState(params.get('plot') || '')
  const [mode, setMode] = useState('stage')
  const [hovered, setHovered] = useState(null)
  const { t } = useLanguage()

  const farms = useApi(() => twin.farms(), [])
  const list = farms.data?.farms || []

  useEffect(() => {
    if (!farmId && list.length) setFarmId(String(list[0].id))
  }, [farmId, list])

  const farm = useApi(() => twin.farm({ farm: farmId }), [farmId], { skip: !farmId })
  const detail = useApi(() => twin.plot({ farm: farmId, crop: plotId }), [farmId, plotId],
    { skip: !farmId || !plotId })

  const plots = farm.data?.plots || []
  const maxCost = useMemo(() => Math.max(0, ...plots.map((p) => p.cost_total || 0)), [plots])
  const active = plots.find((p) => String(p.id) === String(plotId)) || null
  const hoveredPlot = plots.find((p) => String(p.id) === String(hovered)) || active

  const chooseFarm = (id) => {
    setFarmId(id)
    setPlotId('')
    const next = new URLSearchParams(params)
    next.set('farm', id)
    next.delete('plot')
    setParams(next, { replace: true })
  }

  const choosePlot = (id) => {
    setPlotId(id)
    const next = new URLSearchParams(params)
    next.set('plot', id)
    setParams(next, { replace: true })
  }

  if (farms.loading) return <Loading label="Loading your farms…" />
  if (farms.error) return <ErrorState error={farms.error} onRetry={farms.reload} />
  if (!list.length) {
    return (
      <>
        <PageHeader title="Smart Farm Digital Twin" description="A live picture of a farm, drawn from your own records." />
        <EmptyState
          icon={MapIcon}
          title="No farm to draw yet"
          message="The twin renders the farms, crops, soil tests, tasks and costs you save. Add a farm and a crop and the map appears here."
          action={<LinkButton to="/farms">Add my first farm</LinkButton>}
        />
      </>
    )
  }

  return (
    <>
      <PageHeader
        title="Smart Farm Digital Twin"
        description="Every tile below is one of your crop records, sized by the area you recorded. Nothing here is surveyed, sensed or predicted - the map is your data, drawn."
        breadcrumbs={[{ label: 'Farmer', to: '/dashboard' }, { label: 'Farm Twin' }]}
        actions={(
          <>
            <Select
              value={farmId}
              onChange={(event) => chooseFarm(event.target.value)}
              className="w-48"
              options={list.map((f) => ({ value: String(f.id), label: `${f.name} - ${f.plots} plot${f.plots === 1 ? '' : 's'}` }))}
            />
            <Button variant="secondary" icon={RefreshCw} onClick={farm.reload} loading={farm.loading}>
              Redraw
            </Button>
          </>
        )}
      />

      {farm.loading && !farm.data ? <Loading label="Deriving the twin…" /> : null}
      {farm.error ? <ErrorState error={farm.error} onRetry={farm.reload} /> : null}

      {farm.data ? (
        <>
          <FarmStrip farm={farm.data} />

          <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <Card
              title={`${farm.data.farm.name} - ${farm.data.totals.plot_count} plot${farm.data.totals.plot_count === 1 ? '' : 's'}`}
              subtitle={farm.data.layout.basis}
              action={<Badge tone="neutral">{t(MODES.find((m) => m.value === mode).label)}</Badge>}
            >
              {farm.data.notice ? <p className="mb-3 text-sm text-forest-600">{farm.data.notice}</p> : null}

              <div className="mb-3 flex flex-wrap gap-2">
                {MODES.map((item) => (
                  <button
                    key={item.value}
                    type="button"
                    onClick={() => setMode(item.value)}
                    aria-pressed={mode === item.value}
                    className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm font-medium transition ${
                      mode === item.value
                        ? 'border-forest-600 bg-forest-600 text-cream-50'
                        : 'border-forest-200 bg-cream-50 text-forest-700 hover:border-forest-400'
                    }`}
                  >
                    <item.icon size={15} aria-hidden="true" />
                    {t(item.label)}
                  </button>
                ))}
              </div>

              {plots.length ? (
                <>
                  <FarmMap
                    plots={plots}
                    mode={mode}
                    maxCost={maxCost}
                    selectedId={plotId}
                    onSelect={choosePlot}
                    onHover={setHovered}
                  />
                  <TileCaption plot={hoveredPlot} mode={mode} farmName={farm.data.farm.name} />
                  <Legend plots={plots} mode={mode} />
                  <p className="mt-2 text-xs text-forest-500">{farm.data.overlay_notes[mode === 'gaps' ? 'risk' : mode]}</p>
                </>
              ) : (
                <EmptyState
                  icon={Sprout}
                  title="No crop record to place yet"
                  message={`Save a crop against ${farm.data.farm.name} and its tile appears here, sized by the area you record.`}
                  action={<LinkButton to="/crops">Add a crop</LinkButton>}
                />
              )}
            </Card>

            <PlotPanel
              detail={detail}
              plot={active}
              farmId={farmId}
              farmName={farm.data.farm.name}
              onClose={() => choosePlot('')}
            />
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            <WeatherCard weather={farm.data.weather} />
            <SoilCard soil={farm.data.soil} irrigation={farm.data.irrigation} />
            <CompletenessCard completeness={farm.data.record_completeness} totals={farm.data.totals} />
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <TasksCard tasks={farm.data.tasks} />
            <HistoryCard history={farm.data.history} />
          </div>

          {farm.data.data_gaps.length ? (
            <div className="mt-4">
              <Card title="What the twin could not read" subtitle="Real absences in these records, not model failures.">
                <ul className="space-y-2">
                  {farm.data.data_gaps.map((gap, index) => (
                    <li key={`${gap.source}-${index}`} className="flex items-start gap-2 rounded-lg bg-amber-50 p-3 text-sm">
                      <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber-600" aria-hidden="true" />
                      <div className="min-w-0">
                        <p className="font-medium text-amber-900">{gap.detail}</p>
                        {gap.link ? (
                          <Link className="mt-1 inline-flex items-center gap-1 text-xs font-semibold text-forest-700 hover:underline" to={gap.link}>
                            Fix this <ArrowRight size={12} aria-hidden="true" />
                          </Link>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              </Card>
            </div>
          ) : null}

          <div className="mt-4">
            <Card
              title="What this map deliberately does not show"
              subtitle="AgriSathi draws only what your records support. These capabilities are not connected, so the twin shows a derived schematic instead."
            >
              <div className="grid gap-3 sm:grid-cols-2">
                {farm.data.limitations.map((item) => (
                  <div key={item.capability} className="rounded-xl border border-forest-100 bg-cream-50 p-3">
                    <p className="flex items-center gap-2 font-semibold text-forest-800">
                      <ScanLine size={15} className="text-forest-500" aria-hidden="true" />
                      {item.capability}
                      <Badge tone={item.state === 'partial' ? 'warning' : 'neutral'}>
                        {item.state === 'partial' ? 'Partly available' : 'Not connected'}
                      </Badge>
                    </p>
                    <p className="mt-1 text-sm text-forest-700">{item.what_we_show_instead}</p>
                    <p className="mt-1 text-xs text-forest-500">{item.how_to_get_it}</p>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-xs text-forest-500">{farm.data.basis}</p>
            </Card>
          </div>
        </>
      ) : null}
    </>
  )
}

function FarmStrip({ farm }) {
  const totals = farm.totals
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard
        label="Farm area on record"
        value={`${farm.farm.area} ${farm.farm.area_unit}`}
        hint={farm.farm.area_note || `About ${farm.farm.area_hectares} ha`}
        icon={Ruler}
      />
      <StatCard
        label="Plots drawn"
        value={totals.plot_count}
        hint={`${totals.active_crops} active, ${totals.planned_crops} planned, ${totals.harvested_crops} harvested`}
        icon={Layers}
      />
      <StatCard
        label="Recorded on the map"
        value={`${totals.recorded_plot_area} ${totals.recorded_plot_area_unit}`}
        hint={totals.mixed_units ? 'Areas use more than one unit, so sizes are not comparable' : totals.overallocation_note}
        icon={MapIcon}
        tone={totals.overallocation ? 'danger' : 'forest'}
      />
      <StatCard
        label="Open weather alerts"
        value={farm.weather.alerts.length}
        hint={farm.weather.is_fresh
          ? `Forecast cached ${farm.weather.age_hours}h ago`
          : 'No fresh forecast cached for this farm'}
        icon={CloudRain}
        tone={farm.weather.alerts.length ? 'harvest' : 'forest'}
      />
    </div>
  )
}

function FarmMap({ plots, mode, maxCost, selectedId, onSelect, onHover }) {
  return (
    <div
      className="relative w-full overflow-hidden rounded-2xl border border-earth-200 bg-earth-100 p-1.5 shadow-inner"
      style={{ aspectRatio: `${CANVAS.width} / ${CANVAS.height}` }}
      role="group"
      aria-label="Farm plot map"
    >
      {plots.map((plot) => {
        const tone = tileStyle(plot, mode, maxCost)
        const selected = String(plot.id) === String(selectedId)
        const roomy = plot.tile.w > 17 && plot.tile.h > 13
        return (
          <button
            key={plot.id}
            type="button"
            onClick={() => onSelect(plot.id)}
            onMouseEnter={() => onHover(plot.id)}
            onMouseLeave={() => onHover(null)}
            onFocus={() => onHover(plot.id)}
            onBlur={() => onHover(null)}
            aria-pressed={selected}
            aria-label={`${plot.title || plot.label}, ${plot.area ? `${plot.area} ${plot.area_unit}` : 'area not recorded'}, ${tone.label}`}
            className={`absolute flex flex-col justify-between overflow-hidden rounded-xl p-2 text-left transition duration-150 hover:z-20 hover:-translate-y-0.5 hover:shadow-lg focus:z-30 focus:outline-none focus:ring-2 focus:ring-forest-700 focus:ring-offset-1 ${tone.tile} ${selected ? 'z-20 ring-2 ring-forest-800 ring-offset-2' : ''} ${plot.area_is_placeholder ? 'bg-[length:8px_8px]' : ''}`}
            style={{
              left: pct(plot.tile.x, CANVAS.width),
              top: pct(plot.tile.y, CANVAS.height),
              width: pct(plot.tile.w, CANVAS.width),
              height: pct(plot.tile.h, CANVAS.height),
              ...(plot.area_is_placeholder
                ? { backgroundImage: 'repeating-linear-gradient(45deg, rgba(0,0,0,0.06) 0 6px, transparent 6px 12px)' }
                : null),
            }}
          >
            <span className="min-w-0">
              <span className={`block truncate font-semibold ${roomy ? 'text-sm' : 'text-[10px]'}`}>{plot.label}</span>
              {roomy ? (
                <span className="block truncate text-[11px] opacity-80">
                  {plot.variety ? `${plot.variety} · ` : ''}{plot.area ? `${plot.area} ${plot.area_unit}` : 'no area'}
                </span>
              ) : null}
            </span>
            {roomy ? (
              <span className="flex flex-wrap items-center gap-1 text-[10px] font-medium">
                <span className="rounded bg-black/10 px-1 py-0.5">{tone.label}</span>
                {plot.tasks.overdue > 0 ? (
                  <span className="rounded bg-rose-600/90 px-1 py-0.5 text-white">{plot.tasks.overdue} overdue</span>
                ) : null}
              </span>
            ) : null}
          </button>
        )
      })}
    </div>
  )
}

function TileCaption({ plot, mode, farmName }) {
  const { t } = useLanguage()
  if (!plot) {
    return (
      <p className="mt-2 flex items-center justify-center gap-1.5 rounded-lg bg-cream-100 px-3 py-2 text-xs text-forest-600">
        <MousePointerClick size={13} aria-hidden="true" />
        Tap any tile to open {farmName}&apos;s records for that plot. The view above is {MODES.find((m) => m.value === mode).label.toLowerCase()}.
      </p>
    )
  }
  const stage = plot.stage
  return (
    <div className="mt-2 rounded-lg bg-cream-100 px-3 py-2 text-xs text-forest-700">
      <p className="font-semibold text-forest-800">{plot.title || plot.label}</p>
      <p>{plot.stage_note}</p>
      {stage && stage.progress_fraction !== undefined && stage.progress_fraction !== null ? (
        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-forest-100">
          <div className="h-full rounded-full bg-forest-500" style={{ width: `${stage.progress_fraction * 100}%` }} />
        </div>
      ) : null}
      <p className="mt-1">
        {plot.days_since_planting !== null && plot.days_since_planting !== undefined
          ? `${plot.days_since_planting} days since sowing · `
          : 'Sowing date not recorded · '}
        {plot.days_to_harvest !== null && plot.days_to_harvest !== undefined
          ? `${plot.days_to_harvest} days to the harvest date you set`
          : 'No expected harvest date'}
        {` · ${plot.area_share ? Math.round(plot.area_share * 100) : 0}% of the drawn area`}
      </p>
    </div>
  )
}

function Legend({ plots, mode }) {
  const { t } = useLanguage()
  if (mode === 'stage') {
    const used = [...new Set(plots.map((p) => p.flag))]
    return (
      <div className="mt-3 flex flex-wrap gap-2">
        {used.map((flag) => (
          <span key={flag} className="flex items-center gap-1.5 text-xs text-forest-700">
            <span className={`h-3 w-3 rounded ${FLAG_TONES[flag]?.dot || PLAIN_TONE.dot}`} aria-hidden="true" />
            {t(FLAG_TONES[flag]?.label || flag)}
          </span>
        ))}
      </div>
    )
  }
  const copy = {
    tasks: 'Rose means a task of yours is past its due date, amber means an open task is waiting, green means nothing is outstanding on that plot.',
    cost: 'Darker soil tones are the higher recorded spend on that crop row. Farm-wide costs are not split across plots, so a tile can read "no cost recorded" while the farm has expenses.',
    health: 'Health tiles count saved image-analysis attempts and field-officer observations that name this crop. A count is not a diagnosis.',
    gaps: 'Amber tiles are the plots whose own records still have blank fields; green tiles have all four fields the twin reads.',
  }
  return <p className="mt-3 text-xs text-forest-600">{t(copy[mode])}</p>
}

function PlotPanel({ detail, plot, farmId, farmName, onClose }) {
  const { t } = useLanguage()
  if (!plot) {
    return (
      <Card title="A plot, opened" subtitle="Pick a tile to see the records behind it.">
        <EmptyState
          icon={Target}
          title="Nothing selected yet"
          message={`Each tile carries its growth window, tasks, spend, saved crop-health rows and the action planner's current suggestions for ${farmName}.`}
        />
      </Card>
    )
  }
  if (detail.loading && !detail.data) {
    return <Card title={plot.title || plot.label}><Loading label="Reading this plot's records…" /></Card>
  }
  if (detail.error) return <Card title={plot.title || plot.label}><ErrorState error={detail.error} onRetry={detail.reload} /></Card>

  const data = detail.data
  if (!data) return null
  const record = data.plot
  const actions = data.actions || []
  const health = record.health || {}

  return (
    <Card
      title={record.title || record.label}
      subtitle={`${record.status_label} · ${record.season_label} · ${record.area ? `${record.area} ${record.area_unit}` : 'area not recorded'}${record.area_hectares ? ` (${record.area_hectares.toFixed(3)} ha)` : ''}`}
      action={<Button variant="ghost" onClick={onClose}>Close</Button>}
      className="lg:sticky lg:top-4 lg:self-start"
    >
      <p className="rounded-lg bg-forest-50 p-2 text-xs text-forest-700">{record.tile_note} · {record.flag_label}</p>

      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <Detail label="Sown" value={dateOnly(record.planted_date)} />
        <Detail label="Expected harvest" value={dateOnly(record.expected_harvest_date)} />
        <Detail label="Harvested" value={dateOnly(record.harvested_date)} />
        <Detail label="Variety" value={record.variety} />
      </dl>
      <p className="mt-2 text-xs text-forest-500">{record.stage_note}</p>

      {record.completeness.length ? (
        <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-2">
          <p className="text-xs font-semibold text-amber-900">Still blank on this record</p>
          <ul className="mt-1 space-y-1">
            {record.completeness.map((item) => (
              <li key={item.field} className="flex items-center justify-between gap-2 text-xs text-amber-900">
                {item.label}
                <Link className="font-semibold underline-offset-2 hover:underline" to={item.link}>Fill in</Link>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="mt-3 rounded-lg bg-forest-50 p-2 text-xs text-forest-700">
          Every field the twin reads for this plot is filled in.
        </p>
      )}

      <Section title="Tasks on this plot" icon={ClipboardList}>
        {record.tasks_detail.length ? (
          <ul className="space-y-1.5">
            {record.tasks_detail.map((task) => (
              <li key={task.id} className="flex items-start justify-between gap-2 text-sm">
                <span className="min-w-0">
                  <span className="block truncate text-forest-800">{task.title}</span>
                  <span className="text-xs text-forest-500">
                    {dateOnly(task.due_date)} · {task.status_label}
                    {task.from_planner ? ' · from the action planner' : ''}
                  </span>
                </span>
                {task.overdue ? <Badge tone="danger">Overdue</Badge> : <Badge tone="neutral">{task.priority}</Badge>}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-forest-600">No task is saved against this plot.</p>
        )}
        <LinkButton to={`/tasks?farm=${farmId}`} variant="ghost" className="mt-2">Open the calendar</LinkButton>
      </Section>

      <Section title="Suggested actions for this plot" icon={Target}>
        {actions.length ? (
          <ul className="space-y-2">
            {actions.slice(0, 4).map((action) => (
              <li key={action.id} className="rounded-lg border border-forest-100 bg-cream-50 p-2">
                <p className="flex items-center justify-between gap-2 text-sm font-semibold text-forest-800">
                  {action.title}
                  <Badge tone={action.priority === 'high' ? 'danger' : action.priority === 'medium' ? 'warning' : 'neutral'}>
                    {action.priority}
                  </Badge>
                </p>
                <p className="mt-1 text-xs text-forest-600">{action.reason}</p>
                <p className="mt-1 text-xs text-forest-500">
                  {action.has_cost_band
                    ? `${money(action.cost_min)}–${money(action.cost_max)} · ${action.cost_basis}`
                    : action.cost_unavailable_reason}
                  {' · '}method: {action.method_label}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-forest-600">
            The planner has no open suggestion for this plot right now. It regenerates from your rows
            whenever you press "Rebuild plan".
          </p>
        )}
        <LinkButton to={`/planner?farm=${farmId}&crop=${record.id}`} variant="secondary" className="mt-2" icon={ArrowRight}>
          Decide in the action planner
        </LinkButton>
      </Section>

      <Section title="Money and health on record" icon={Wallet}>
        <p className="text-sm text-forest-800">
          {record.finance.expense_total
            ? `${money(record.finance.expense_total)} of expenses in this scope`
            : record.finance.note}
        </p>
        <p className="text-xs text-forest-500">{record.finance.scope}</p>
        {record.finance.by_category.length ? (
          <ul className="mt-2 space-y-1">
            {record.finance.by_category.map((row) => (
              <li key={row.category} className="flex items-center justify-between text-sm">
                <span className="text-forest-700">{row.label}</span>
                <span className="font-medium text-forest-900">{money(row.total)}</span>
              </li>
            ))}
          </ul>
        ) : null}
        <p className="mt-2 text-sm text-forest-700">{health.note}</p>
        {health.predictions.length ? (
          <ul className="mt-1 space-y-1">
            {health.predictions.map((row) => (
              <li key={row.id} className="text-xs text-forest-600">
                Image analysis {relativeTime(row.on)}: <span className="font-medium">{row.disease_name}</span>
                {row.confidence !== null ? ` (${Math.round(row.confidence * 100)}% by the installed classifier)` : ''}
                {' · '}status {row.status_label}
              </li>
            ))}
          </ul>
        ) : null}
        {health.observations.length ? (
          <ul className="mt-1 space-y-1">
            {health.observations.map((row) => (
              <li key={row.id} className="text-xs text-forest-600">
                {dateOnly(row.observed_on)} · {row.severity} · {row.notes}
                {row.follow_up_required ? ' · follow-up asked' : ''}
              </li>
            ))}
          </ul>
        ) : null}
      </Section>

      {record.traceability.batches.length ? (
        <Section title="Produce lots traced from this crop" icon={QrCode}>
          <ul className="space-y-1">
            {record.traceability.batches.map((batch) => (
              <li key={batch.id} className="flex items-center justify-between text-sm">
                <Link to={`/trace/${batch.public_code}`} className="font-mono text-forest-700 hover:underline">
                  {batch.public_code}
                </Link>
                <span className="text-xs text-forest-500">{batch.quantity_quintal} q · {batch.status} · {dateOnly(batch.harvest_date)}</span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      <p className="mt-3 text-xs text-forest-500">{data.basis}</p>
    </Card>
  )
}

const Detail = ({ label, value }) => {
  const { t } = useLanguage()
  return (
    <div className="rounded-lg bg-cream-50 p-2">
      <dt className="text-[11px] uppercase tracking-wide text-forest-500">{t(label)}</dt>
      <dd className="text-sm font-medium text-forest-800">{value || t('Not recorded')}</dd>
    </div>
  )
}

function Section({ title, icon: Icon, children }) {
  const { t } = useLanguage()
  return (
    <section className="mt-4 border-t border-forest-100 pt-3">
      <h3 className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-forest-800">
        <Icon size={14} className="text-forest-500" aria-hidden="true" />
        {t(title)}
      </h3>
      {children}
    </section>
  )
}

function WeatherCard({ weather }) {
  const { t } = useLanguage()
  const days = weather.forecast || []
  const maxPrecip = Math.max(1, ...days.map((d) => Number(d.precip_mm) || 0))
  return (
    <Card
      title="Weather the twin is allowed to use"
      subtitle={weather.is_fresh
        ? `Cached ${weather.age_hours}h ago for this farm's coordinates`
        : 'Not used for anything until it is refreshed'}
      action={<Badge tone={weather.is_fresh ? 'success' : 'warning'}>{weather.is_fresh ? 'Fresh' : 'Stale'}</Badge>}
    >
      {weather.is_fresh ? (
        <>
          <p className="text-sm text-forest-800">
            {weather.current?.weather_text || 'Conditions not stated by the cache'}
            {weather.current?.temp_c !== undefined && weather.current?.temp_c !== null
              ? ` · ${weather.current.temp_c}°C` : ''}
            {weather.current?.wind_kmh !== undefined && weather.current?.wind_kmh !== null
              ? ` · wind ${weather.current.wind_kmh} km/h` : ''}
          </p>
          {days.length ? (
            <div className="mt-3 flex items-end gap-1" aria-label="Rain in the cached forecast">
              {days.map((day) => (
                <div key={day.date} className="flex-1 text-center">
                  <div
                    className="mx-auto w-full rounded-t bg-market-400"
                    style={{ height: `${Math.max(2, ((Number(day.precip_mm) || 0) / maxPrecip) * 56)}px` }}
                    title={`${day.precip_mm} mm on ${day.date}`}
                  />
                  <p className="mt-1 text-[10px] text-forest-500">{String(day.date).slice(8)}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-2 text-xs text-forest-500">The cache holds current conditions only, no daily rows.</p>
          )}
        </>
      ) : (
        <p className="text-sm text-forest-700">{weather.note}</p>
      )}
      {weather.alerts.length ? (
        <ul className="mt-3 space-y-2">
          {weather.alerts.map((alert) => (
            <li key={alert.id} className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900">
              <p className="font-semibold">{alert.message}</p>
              <p className="mt-0.5 opacity-80">{alert.source} · {dateOnly(alert.date_bucket)}</p>
            </li>
          ))}
        </ul>
      ) : null}
    </Card>
  )
}

function SoilCard({ soil, irrigation }) {
  const { t } = useLanguage()
  const latest = soil.latest
  return (
    <Card
      title="Soil and water on record"
      subtitle={soil.note}
      action={latest ? <Badge tone={latest.state === 'ok' ? 'success' : 'warning'}>{latest.age_days}d old</Badge> : <Badge tone="danger">None</Badge>}
    >
      {latest ? (
        <>
          <p className="text-sm text-forest-800">
            {Object.entries(latest.values).slice(0, 5).map(([key, value]) => `${key} ${value}`).join(' · ')}
          </p>
          <p className="mt-1 text-xs text-forest-500">
            Ratings come from this app's documented ranges; lab on the record: {latest.lab_name || 'not stated'}.
          </p>
        </>
      ) : (
        <LinkButton to="/soil" variant="secondary" className="mt-1">Record a soil test</LinkButton>
      )}
      <div className="mt-3 space-y-2">
        {irrigation.schedules.length ? irrigation.schedules.map((schedule) => (
          <p key={schedule.id} className="flex items-center justify-between rounded-lg bg-cream-50 p-2 text-sm">
            <span className="flex items-center gap-1.5 text-forest-700">
              <Droplets size={14} className="text-market-500" aria-hidden="true" />
              {schedule.method_label} every {schedule.frequency_days} days
              {schedule.crop_id ? '' : ' (whole farm)'}
            </span>
            <span className={`text-xs ${schedule.due_in_days < 0 ? 'font-semibold text-rose-700' : 'text-forest-500'}`}>
              {schedule.due_in_days < 0 ? `${Math.abs(schedule.due_in_days)}d past due` : `due in ${schedule.due_in_days}d`}
            </span>
          </p>
        )) : <p className="text-sm text-forest-600">{irrigation.note}</p>}
      </div>
    </Card>
  )
}

function CompletenessCard({ completeness, totals }) {
  const { t } = useLanguage()
  const percent = completeness.percent
  return (
    <Card title="How complete this farm's records are" subtitle={completeness.note}>
      <div className="flex items-center gap-3">
        <div className="relative h-16 w-16 shrink-0">
          <svg viewBox="0 0 36 36" className="h-16 w-16 -rotate-90" aria-hidden="true">
            <circle cx="18" cy="18" r="15.9" fill="none" stroke="#e5d6ac" strokeWidth="3" />
            <circle
              cx="18" cy="18" r="15.9" fill="none" stroke="#4a8049" strokeWidth="3" strokeLinecap="round"
              strokeDasharray={`${percent}, 100`}
            />
          </svg>
          <span className="absolute inset-0 flex items-center justify-center text-sm font-semibold text-forest-800">
            {percent}%
          </span>
        </div>
        <p className="text-sm text-forest-700">
          {completeness.filled} of {completeness.checks} record groups the twin reads are filled in.
          This is a count of your own fields, not a score.
        </p>
      </div>
      {completeness.missing.length ? (
        <ul className="mt-3 space-y-1">
          {completeness.missing.map((item) => (
            <li key={item.field} className="flex items-center justify-between gap-2 text-sm">
              <span className="text-forest-700">{item.label}</span>
              <Link to={item.link} className="text-xs font-semibold text-forest-600 underline-offset-2 hover:underline">
                Fix
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
      {totals.overallocation_note && totals.overallocation ? (
        <p className="mt-3 flex items-start gap-2 rounded-lg bg-rose-50 p-2 text-xs text-rose-900">
          <AlertTriangle size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
          {totals.overallocation_note}
        </p>
      ) : null}
    </Card>
  )
}

function TasksCard({ tasks }) {
  const { t } = useLanguage()
  return (
    <Card
      title="Tasks sitting on this farm"
      subtitle={`Open ${tasks.farm_level.open}, overdue ${tasks.farm_level.overdue}, completed in the last ${tasks.window_days} days ${tasks.farm_level.completed_recent}`}
      action={<LinkButton to="/tasks" variant="ghost">Calendar</LinkButton>}
    >
      {tasks.upcoming.length ? (
        <Table
          columns={[
            { key: 'title', header: 'Task', render: (row) => (
              <span className="flex items-center gap-1.5">
                <CalendarClock size={14} className="text-forest-400" aria-hidden="true" />
                <span className="min-w-0">
                  <span className="block truncate text-forest-800">{row.title}</span>
                  {row.from_planner ? <span className="text-[11px] text-forest-500">created from an accepted action</span> : null}
                </span>
              </span>
            ) },
            { key: 'due_date', header: 'Due', render: (row) => <span className={row.overdue ? 'font-semibold text-rose-700' : ''}>{dateOnly(row.due_date)}</span> },
            { key: 'priority', header: 'Priority' },
          ]}
          rows={tasks.upcoming}
        />
      ) : (
        <p className="text-sm text-forest-600">
          Nothing is scheduled on this farm. Accepted planner actions land here as real tasks.
        </p>
      )}
    </Card>
  )
}

function HistoryCard({ history }) {
  const { t } = useLanguage()
  return (
    <Card title={`Cultivation and harvest history (${history.window_years} years)`} subtitle={history.note}>
      {history.cultivation.length ? (
        <Table
          columns={[
            { key: 'crop_name', header: 'Crop', render: (row) => <span className="flex items-center gap-1.5 text-forest-800"><Leaf size={13} className="text-forest-400" aria-hidden="true" />{row.crop_name}{row.variety ? ` · ${row.variety}` : ''}</span> },
            { key: 'season_label', header: 'Season' },
            { key: 'planted_date', header: 'Sown', render: (row) => dateOnly(row.planted_date) },
            { key: 'harvested_date', header: 'Harvested', render: (row) => dateOnly(row.harvested_date) },
            { key: 'area', header: 'Area', render: (row) => (row.area ? `${row.area} ${row.area_unit}` : '—') },
          ]}
          rows={history.cultivation}
          emptyMessage="No closed crop record yet - every crop on this farm is still open."
        />
      ) : null}
      {history.harvest_entries.length ? (
        <div className="mt-3">
          <p className="mb-1 flex items-center gap-1.5 text-sm font-semibold text-forest-800">
            <FlaskConical size={14} className="text-forest-500" aria-hidden="true" />
            {t('Harvest entries saved on season plans')}
          </p>
          <Table
            columns={[
              { key: 'crop_name', header: 'Crop' },
              { key: 'recorded_on', header: 'Recorded', render: (row) => dateOnly(row.recorded_on) },
              { key: 'quantity_quintal', header: 'Quantity', render: (row) => `${row.quantity_quintal} q` },
              { key: 'sold_price_per_quintal', header: 'Price', render: (row) => (row.sold_price_per_quintal ? money(row.sold_price_per_quintal) : '—') },
              { key: 'buyer_name', header: 'Buyer', render: (row) => row.buyer_name || '—' },
            ]}
            rows={history.harvest_entries}
          />
        </div>
      ) : null}
      {!history.cultivation.length && !history.harvest_entries.length ? (
        <EmptyState icon={Sprout} title="No closed season yet" message="When a crop is marked harvested, or a harvest entry is saved on a season plan, it appears here." />
      ) : null}
    </Card>
  )
}
