import { useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Bot,
  Cpu,
  FlaskConical,
  Images,
  Languages,
  Lock,
  ThumbsDown,
} from 'lucide-react'
import { adminpanel } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAdminAccess } from '../../hooks/useAdmin'
import {
  Badge,
  Card,
  ErrorState,
  Loading,
  PageHeader,
  Select,
  StatCard,
  Table,
} from '../../components/ui'
import { dateTime, num, percent, relativeTime } from '../../utils/format'

const WINDOWS = [
  { value: '7', label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
  { value: '90', label: 'Last 90 days' },
  { value: '365', label: 'Last year' },
]

const LEVEL_TONES = { error: 'danger', warning: 'warning', info: 'info' }

function bytes(value) {
  if (!value && value !== 0) return '—'
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${num(value / 1024, 1)} KB`
  return `${num(value / (1024 * 1024), 1)} MB`
}

function Row({ label, children }) {
  return (
    <p className="flex flex-wrap items-baseline justify-between gap-2 border-b border-forest-50 py-1.5 text-sm last:border-0">
      <span className="text-forest-500">{label}</span>
      <span className="font-semibold text-forest-900">{children ?? '—'}</span>
    </p>
  )
}

function ArtifactTable({ artifacts }) {
  return (
    <Table
      columns={[
        { key: 'name', header: 'File' },
        {
          key: 'present',
          header: 'On disk',
          render: (row) =>
            row.present ? (
              <Badge tone="success">present</Badge>
            ) : (
              <Badge tone="danger">missing</Badge>
            ),
        },
        { key: 'bytes', header: 'Size', align: 'right', render: (row) => bytes(row.bytes) },
        { key: 'modified', header: 'Written', render: (row) => (row.modified ? dateTime(row.modified) : '—') },
      ]}
      rows={artifacts || []}
      emptyMessage="No model files are expected here."
    />
  )
}

function CropCard({ crop }) {
  const meta = crop?.meta || {}
  return (
    <Card
      title="Crop recommendation model"
      subtitle="The RandomForest artefacts this server actually loads, plus what has been asked of it."
      action={<Badge tone={crop?.available ? 'success' : 'danger'}>{crop?.available ? 'usable' : 'not usable'}</Badge>}
    >
      <div className="space-y-4">
        <div className="grid gap-x-6 sm:grid-cols-2">
          <div>
            <Row label="Version">{meta.model_version}</Row>
            <Row label="Algorithm">{meta.algorithm}</Row>
            <Row label="Trained">{meta.trained_at ? dateTime(meta.trained_at) : '—'}</Row>
            <Row label="Hold-out accuracy">
              {meta.accuracy === undefined ? '—' : `${num(meta.accuracy * 100, 2)}%`}
            </Row>
            <Row label="Training rows">
              {meta.train_size !== undefined ? `${meta.train_size} of ${meta.n_samples}` : '—'}
            </Row>
          </div>
          <div>
            <Row label="Crop classes">{meta.n_classes}</Row>
            <Row label="Trees / min leaf">
              {meta.n_estimators !== undefined ? `${meta.n_estimators} / ${meta.min_samples_leaf}` : '—'}
            </Row>
            <Row label="sklearn">{meta.sklearn_version}</Row>
            <Row label="Dataset">{meta.dataset_file}</Row>
            <Row label="Feature order matches">{crop?.feature_order_matches ? 'yes' : 'no'}</Row>
          </div>
        </div>

        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Provenance</p>
          <p className="mt-1 text-sm text-forest-600">{meta.dataset_provenance || 'not recorded'}</p>
        </div>

        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Model files</p>
          <div className="mt-2">
            <ArtifactTable artifacts={crop?.artifacts} />
          </div>
          <p className="mt-1 text-xs text-forest-400">
            Directory: <code>{crop?.directory}</code>
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
              Recommendations stored
            </p>
            <p className="text-2xl font-semibold">{crop?.predictions_stored ?? 0}</p>
            {(crop?.model_versions_used || []).length ? (
              <ul className="mt-1 space-y-0.5 text-xs text-forest-500">
                {crop.model_versions_used.map((row) => (
                  <li key={row.model_version}>
                    {row.model_version} · {row.requests} requests
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-1 text-xs text-forest-400">No recommendation has recorded a version.</p>
            )}
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Crops recommended</p>
            {(crop?.most_recommended_crops || []).length ? (
              <div className="mt-1 flex flex-wrap gap-1.5">
                {crop.most_recommended_crops.map((row) => (
                  <Badge key={row.recommended_crop} tone="neutral">
                    {row.recommended_crop} · {row.times}
                  </Badge>
                ))}
              </div>
            ) : (
              <p className="text-xs text-forest-400">Nothing recommended yet.</p>
            )}
          </div>
        </div>

        <p className="rounded-lg border border-forest-100 bg-cream-100/60 px-3 py-2 text-xs text-forest-600">
          Retraining runs on the server, never from this page: <code>{crop?.retrain_command}</code>
        </p>
      </div>
    </Card>
  )
}

function DiseaseCard({ disease }) {
  const requests = disease?.requests || {}
  return (
    <Card
      title="Plant disease detection"
      subtitle="Whether a classifier is installed, and what happened to the uploads."
      action={<Badge tone={disease?.installed ? 'success' : 'warning'}>{disease?.installed ? 'model installed' : 'no model installed'}</Badge>}
    >
      <div className="space-y-4">
        <p className="rounded-lg border border-forest-100 bg-cream-100/60 px-3 py-2 text-sm text-forest-700">
          {disease?.what_this_means}
        </p>

        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard label="Analyses stored" value={requests.total ?? '—'} hint={`${requests.last_30_days ?? 0} in the last 30 days`} icon={Images} />
          <StatCard label="Successfully classified" value={requests.analysed ?? '—'} icon={Activity} />
          <StatCard label="Refused: no model" value={requests.no_model ?? '—'} hint="HTTP 503, never a guess" icon={ThumbsDown} />
          <StatCard label="Rejected: unreadable image" value={requests.invalid_image ?? '—'} icon={AlertTriangle} />
        </div>

        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
            Files this feature looks for
          </p>
          <div className="mt-2">
            <ArtifactTable artifacts={disease?.artifacts} />
          </div>
          <p className="mt-1 text-xs text-forest-400">
            Expected: {(disease?.expected_files || []).join(', ')} in <code>{disease?.directory}</code>
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Label catalogue</p>
            <p className="mt-1 text-sm">
              {disease?.label_catalog?.classes ?? 0} classes, {disease?.label_catalog?.healthy_classes ?? 0} of
              them “healthy”.
            </p>
            <p className="text-xs text-forest-500">{disease?.label_catalog?.note}</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Install instructions</p>
            <p className="mt-1 text-sm">
              <code>{disease?.install_doc}</code>
            </p>
            {disease?.artifact_in_use ? (
              <p className="text-xs text-forest-500">In use: {disease.artifact_in_use}</p>
            ) : null}
          </div>
        </div>

        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Recent problems</p>
          <p className="mt-1 text-xs text-forest-500">
            Account, outcome and time only. The uploaded photograph is not read out to this screen.
          </p>
          <div className="mt-2">
            <Table
              columns={[
                { key: 'created_at', header: 'When', render: (row) => relativeTime(row.created_at) },
                { key: 'username', header: 'Account' },
                { key: 'crop_hint', header: 'Crop hint', render: (row) => row.crop_hint || '—' },
                {
                  key: 'status',
                  header: 'Outcome',
                  render: (row) => (
                    <Badge tone={row.status === 'invalid_image' ? 'warning' : 'danger'}>
                      {row.status_display}
                    </Badge>
                  ),
                },
              ]}
              rows={disease?.recent_failures || []}
              emptyMessage="No failed analysis is on record."
            />
          </div>
        </div>
      </div>
    </Card>
  )
}

function AssistantCard({ assistant }) {
  const replies = assistant?.replies || {}
  return (
    <Card
      title="AI assistant"
      subtitle="Provider availability and how replies were produced. No key, no URL and no conversation text is shown here."
      action={
        <Badge tone={assistant?.provider_configured ? 'success' : 'warning'}>
          {assistant?.provider_configured ? 'provider configured' : 'no provider configured'}
        </Badge>
      }
    >
      <div className="space-y-4">
        <p className="rounded-lg border border-forest-100 bg-cream-100/60 px-3 py-2 text-sm text-forest-700">
          {assistant?.meaning}
        </p>
        <div className="grid gap-x-6 sm:grid-cols-2">
          <div>
            <Row label="Model named by the provider">{assistant?.model_name || 'none'}</Row>
            <Row label="Request timeout">{assistant?.timeout_seconds} s</Row>
            <Row label="Conversations on record">{assistant?.conversations}</Row>
          </div>
          <div>
            <Row label="Replies written">{replies.total}</Row>
            <Row label="From the provider">{replies.ai_generated}</Row>
            <Row label="From the offline knowledge base">{replies.offline_knowledge_base}</Row>
            <Row label="Written by staff">{replies.farmer_own_words}</Row>
            <Row label="Offline share">
              {assistant?.fallback_share_percent === null || assistant?.fallback_share_percent === undefined
                ? 'no replies yet'
                : percent(assistant.fallback_share_percent)}
            </Row>
          </div>
        </div>

        {(assistant?.models_seen || []).length ? (
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Provider models seen</p>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {assistant.models_seen.map((row) => (
                <Badge key={row.provider_model} tone="info">
                  {row.provider_model} · {row.replies}
                </Badge>
              ))}
            </div>
          </div>
        ) : null}

        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
            Offline knowledge base entries used
          </p>
          <div className="mt-2">
            <Table
              columns={[
                { key: 'knowledge_entry', header: 'Entry' },
                { key: 'uses', header: 'Replies served', align: 'right' },
              ]}
              rows={assistant?.knowledge_base_top_entries || []}
              emptyMessage="No reply has been served from the curated knowledge base yet."
            />
          </div>
        </div>

        <p className="flex items-start gap-2 text-xs text-forest-500">
          <Lock size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
          API keys and private farmer conversations are never read out of the database into this
          screen. Setting a key is a server configuration step, not an admin-panel form.
        </p>
      </div>
    </Card>
  )
}

function LanguagesCard({ languages }) {
  return (
    <Card title="Languages" subtitle="What accounts ask for and what the assistant answers in.">
      <Table
        columns={[
          { key: 'label', header: 'Language' },
          { key: 'accounts', header: 'Accounts preferring it', align: 'right' },
        ]}
        rows={languages?.accounts_by_language || []}
        emptyMessage="No language is recorded."
      />
      <p className="mt-3 text-xs text-forest-500">{languages?.assistant_language}</p>
      {(languages?.conversations_by_language || []).length ? (
        <div className="mt-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
            Assistant conversations by language
          </p>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {languages.conversations_by_language.map((row) => (
              <Badge key={row.value} tone="neutral">
                {row.label} · {row.conversations}
              </Badge>
            ))}
          </div>
        </div>
      ) : null}
    </Card>
  )
}

function LimitsCard({ limits }) {
  return (
    <Card
      title="Usage limits and cost"
      subtitle="What this installation can actually constrain - and what it cannot."
    >
      <Row label="Provider request timeout">{limits?.request_timeout_seconds} s</Row>
      <Row label="Per-user AI quota">
        {limits?.per_user_quota === null || limits?.per_user_quota === undefined
          ? 'not enforced'
          : limits.per_user_quota}
      </Row>
      <Row label="Spend tracking">
        {limits?.spend_tracking === null || limits?.spend_tracking === undefined
          ? 'not measured'
          : limits.spend_tracking}
      </Row>
      <p className="mt-3 text-xs text-forest-500">{limits?.assistant_history_window}</p>
      <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-amber-800">Not available here</p>
        <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-amber-800">
          {(limits?.not_available || []).map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </div>
    </Card>
  )
}

export default function AiMlManagement() {
  const { me } = useAdminAccess()
  const [days, setDays] = useState(30)
  const health = useApi(() => adminpanel.aiHealth(days), [days])

  if (me.loading) return <Loading label="Checking your administrator remits…" rows={4} />
  if (me.error) return <ErrorState error={me.error} onRetry={me.reload} />

  const data = health.data || {}
  const alerts = data.alerts || []

  return (
    <div className="page-canvas -m-5 space-y-5 p-5 sm:-m-6 sm:space-y-6 sm:p-6">
      <PageHeader
        title="AI & ML management"
        description="Model versions and artefacts on this server, assistant availability and failures, languages in use, and what the installation can limit. Every figure is read from the files and rows that exist now."
        breadcrumbs={[{ label: 'Admin' }, { label: 'AI & ML' }]}
        actions={
          <Select
            id="ai-window"
            aria-label="Alert window"
            value={String(days)}
            onChange={(e) => setDays(Number(e.target.value))}
            options={WINDOWS}
            className="max-w-[12rem]"
          />
        }
      />

      {health.error ? <ErrorState error={health.error} onRetry={health.reload} /> : null}
      {health.loading && !health.data ? <Loading label="Reading the models…" rows={8} /> : null}

      <Card
        title="Needs attention"
        subtitle={`Problems an administrator can act on, over the last ${data.window_days ?? days} days.`}
      >
        {alerts.length ? (
          <ul className="space-y-2">
            {alerts.map((alert) => (
              <li
                key={alert.title}
                className="flex items-start gap-3 rounded-xl border border-forest-100 bg-cream-100/50 p-3"
              >
                <AlertTriangle
                  size={16}
                  className={`mt-0.5 shrink-0 ${alert.level === 'error' ? 'text-red-600' : 'text-amber-600'}`}
                  aria-hidden="true"
                />
                <div>
                  <p className="flex flex-wrap items-center gap-2 text-sm font-semibold text-forest-900">
                    {alert.title}
                    <Badge tone={LEVEL_TONES[alert.level] || 'neutral'}>{alert.level}</Badge>
                  </p>
                  <p className="text-sm text-forest-600">{alert.detail}</p>
                  {alert.action ? (
                    <p className="mt-1 text-xs text-forest-500">
                      What to do: <code>{alert.action}</code>
                    </p>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-forest-600">
            Nothing needs attention: every model this installation claims is loaded, and the
            assistant is configured the way it says it is.
          </p>
        )}
      </Card>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Crop model"
          value={data.crop?.available ? 'Trained' : 'Missing'}
          hint={data.crop?.meta?.model_version ? `${data.crop.meta.model_version} · ${data.crop.meta.n_classes ?? '?'} crops` : 'no metadata readable'}
          icon={FlaskConical}
        />
        <StatCard
          label="Disease model"
          value={data.disease?.installed ? 'Installed' : 'Not installed'}
          hint={`${data.disease?.requests?.total ?? 0} analyses on record`}
          icon={Images}
        />
        <StatCard
          label="Assistant provider"
          value={data.assistant?.provider_configured ? 'Configured' : 'Not configured'}
          hint={`${data.assistant?.replies?.total ?? 0} replies written`}
          icon={Bot}
        />
        <StatCard
          label="Compute cost"
          value="Not metered"
          hint="The provider returns no usage, so no spend figure is invented"
          icon={Cpu}
        />
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <CropCard crop={data.crop} />
        <DiseaseCard disease={data.disease} />
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <AssistantCard assistant={data.assistant} />
        <div className="space-y-5">
          <LanguagesCard languages={data.languages} />
          <LimitsCard limits={data.limits} />
        </div>
      </div>

      <div className="flex items-start gap-2 rounded-xl border border-forest-100 bg-cream-100/60 p-4 text-sm text-forest-600">
        <Languages size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
        <p>
          This page reports the models that exist. A feature whose artefact is missing keeps
          answering HTTP 503 with an honest message rather than returning a guess, and this screen
          says so instead of showing a placeholder score. Counted {data.generated_at ? dateTime(data.generated_at) : 'now'}.
        </p>
      </div>
    </div>
  )
}
