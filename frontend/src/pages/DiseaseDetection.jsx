import { useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity,
  CheckCircle2,
  Copy,
  History,
  ImageOff,
  Microscope,
  RefreshCw,
  ScanSearch,
  ShieldAlert,
  Stethoscope,
  Upload,
  XCircle,
} from 'lucide-react'
import { system } from '../services'
import { api, buildQuery, toFormData, unwrapList } from '../services/api'
import { useApi, useDebounced } from '../hooks/useApi'
import { useList } from '../hooks/useList'
import { useToast } from '../context/ToastContext'
import { SearchBox } from '../layouts/AppLayout'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  LinkButton,
  Loading,
  Modal,
  PageHeader,
  Pagination,
  Select,
  StatCard,
  Table,
  TextInput,
} from '../components/ui'
import { dateOnly, dateTime, errorMessage, num, percent, relativeTime } from '../utils/format'

/**
 * Plant disease detection.
 *
 * Backend contract (disease_detection/views.py + serializers.py + ai_engine/disease_detection):
 *   POST /disease-detection/predict/   multipart: image (required), crop_hint?, top_n?
 *     -> success, id, status, disease_name, label, crop, confidence, healthy, advice,
 *        results[], needs_review, confidence_note, model_file, crop_hint, created_at
 *     400 `invalid_image`   -> error.errors = { id } (attempt stored, status=invalid_image)
 *     503 `service_unavailable` -> error.message is predictor.NO_MODEL_MESSAGE and
 *        error.errors = { status: "model_unavailable", docs: predictor.INSTALL_DOC }
 *   GET /disease-detection/history/    PredictionSerializer
 *     -> id, crop_hint, disease_name, confidence, status, raw_result, image_name,
 *        image_size, created_at, updated_at
 *     filters: status, crop (crop_hint icontains), search (disease_name icontains),
 *              date_from, date_to
 *
 * There is no model in this repository: `predictor.model_available()` is False until a
 * real artifact is installed, and then the API answers 503. This page renders that state
 * exactly — it never fabricates, simulates or echoes back a "prediction".
 */

// Mirrors ai_engine/disease_detection/preprocessor.py (MAX_BYTES, SUPPORTED_EXTENSIONS).
// The server re-validates everything; this only avoids a doomed 30 MB upload.
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024
const ACCEPTED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp']
const ACCEPT_ATTRIBUTE = ACCEPTED_EXTENSIONS.join(',')

// DiseasePredictSerializer: top_n is 1..8 (default predictor.TOP_N = 3), crop_hint max 80.
const TOP_N_OPTIONS = [1, 2, 3, 4, 5, 6, 7, 8].map((n) => ({ value: String(n), label: `Top ${n}` }))
const HISTORY_STATUSES = [
  { value: 'ok', label: 'Analysed' },
  { value: 'model_unavailable', label: 'No model installed' },
  { value: 'invalid_image', label: 'Image could not be used' },
]
const STATUS_TONES = { ok: 'success', model_unavailable: 'warning', invalid_image: 'danger' }

function fileTooLarge(file) {
  return Boolean(file) && typeof file.size === 'number' && file.size > MAX_UPLOAD_BYTES
}

function wrongExtension(file) {
  if (!file) return false
  const name = (file.name || '').toLowerCase()
  return !ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext))
}

function humanSize(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(Number(bytes))) return '—'
  return `${num(Number(bytes) / 1024, 0)} KB`
}

function confidenceValue(value) {
  if (value === null || value === undefined || value === '') return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

/** Pull the setup reference straight out of the backend's own 503 message. */
function setupRefs(message, errors) {
  const refs = []
  const run = /Run:\s*([^\s].*)/.exec(message || '')
  if (run) refs.push(run[1].trim())
  ;((message || '').match(/[\w./-]*\.md/g) || []).forEach((ref) => refs.push(ref))
  if (errors?.docs) refs.push(errors.docs)
  return [...new Set(refs.filter(Boolean))]
}

/**
 * core/exceptions.py flattens a serializer rejection to "Invalid input." and moves the
 * real messages into error.errors, so surface the backend's own field text when present.
 */
function readableMessage(friendly) {
  if (friendly.message !== 'Invalid input.') return friendly.message
  const values = Object.values(friendly.errors || {}).flat()
  const first = values.find((value) => typeof value === 'string' && value.trim())
  return first || friendly.message
}

function StatusBadgeValue({ status }) {
  if (!status) return <span className="text-sm text-forest-400">—</span>
  const label = HISTORY_STATUSES.find((option) => option.value === status)?.label || status
  return <Badge tone={STATUS_TONES[status] || 'neutral'}>{label}</Badge>
}

function ConfidenceBar({ value }) {
  const pct = Math.max(0, Math.min(100, Number(value || 0) * 100))
  return (
    <span className="h-2.5 flex-1 overflow-hidden rounded-full bg-cream-200">
      <span className="block h-full rounded-full bg-forest-500" style={{ width: `${pct}%` }} />
    </span>
  )
}

function RankedResults({ results, title }) {
  if (!Array.isArray(results) || results.length === 0) return null
  return (
    <div className="mt-5">
      <h3 className="mb-2 text-sm font-semibold text-forest-800">{title}</h3>
      <ul className="space-y-2">
        {results.map((row, index) => (
          <li key={`${row.label || 'label'}-${index}`} className="flex flex-wrap items-center gap-3">
            <span className="w-6 text-sm font-semibold text-forest-500">{index + 1}</span>
            <span className="w-56 truncate text-sm font-medium text-forest-900" title={row.disease || row.label}>
              {row.disease || row.label || '—'}
            </span>
            <ConfidenceBar value={confidenceValue(row.confidence)} />
            <span className="w-16 text-right text-sm tabular-nums text-forest-600">
              {percent(Number(confidenceValue(row.confidence) ?? 0) * 100, 1)}
            </span>
            {row.healthy ? <Badge tone="success">Healthy</Badge> : null}
            {row.crop ? <span className="text-xs text-forest-500">{row.crop}</span> : null}
          </li>
        ))}
      </ul>
    </div>
  )
}

function DiagnosisPanel({ result }) {
  const confidence = confidenceValue(result.confidence)
  return (
    <Card
      className="mb-6"
      title={result.disease_name || 'No disease name returned by the model'}
      subtitle={`Record #${result.id} · status ${result.status} · ${dateTime(result.created_at)}`}
      action={
        <span className="flex flex-wrap gap-2">
          {result.healthy === true ? (
            <Badge tone="success">
              <CheckCircle2 size={12} aria-hidden="true" /> Healthy
            </Badge>
          ) : result.healthy === false ? (
            <Badge tone="danger">
              <ShieldAlert size={12} aria-hidden="true" /> Symptoms reported
            </Badge>
          ) : null}
          {result.needs_review ? <Badge tone="warning">Needs review</Badge> : null}
        </span>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex items-center gap-4 rounded-xl2 bg-forest-50 px-4 py-3">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-forest-100 text-forest-700">
            <Microscope size={22} aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Prediction</p>
            <p className="text-lg font-bold text-forest-900">{result.disease_name || '—'}</p>
            <p className="mt-0.5 truncate text-xs text-forest-500" title={result.label}>
              model label: {result.label || '—'}
            </p>
          </div>
        </div>
        <div className="rounded-xl2 bg-cream-100 px-4 py-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Confidence</p>
          <p className="mt-1 text-2xl font-bold tabular-nums text-forest-900">
            {confidence === null ? '—' : percent(confidence * 100, 2)}
          </p>
          <div className="mt-2 flex items-center gap-3">
            <ConfidenceBar value={confidence} />
            <span className="text-xs text-forest-500">softmax probability</span>
          </div>
        </div>
      </div>

      {result.confidence_note ? (
        <p className="mt-4 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700">
          {result.confidence_note}
        </p>
      ) : null}

      <div className="mt-5">
        <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-forest-800">
          <Stethoscope size={15} aria-hidden="true" /> Treatment advice returned by the API
        </h3>
        {result.advice ? (
          <p className="whitespace-pre-wrap rounded-xl2 border border-forest-200 bg-forest-50 px-4 py-3 text-sm text-forest-900">
            {result.advice}
          </p>
        ) : (
          <p className="rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-600">
            The backend returned no management note for label <code>{result.label || '—'}</code>, so none is
            shown here. Confirm with your KVK or agriculture officer before spending on chemicals.
          </p>
        )}
      </div>

      <RankedResults results={result.results} title="Ranked classes from this run" />

      <dl className="mt-5 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-forest-500">Model artifact</dt>
          <dd className="mt-0.5 break-all font-semibold text-forest-800">{result.model_file || '—'}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-forest-500">Crop detected</dt>
          <dd className="mt-0.5 text-forest-800">{result.crop || '—'}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-forest-500">Crop hint sent</dt>
          <dd className="mt-0.5 text-forest-800">{result.crop_hint || 'none'}</dd>
        </div>
        <div>
          <dt className="text-xs font-semibold uppercase tracking-wide text-forest-500">Record status</dt>
          <dd className="mt-0.5">
            <StatusBadgeValue status={result.status} />
          </dd>
        </div>
      </dl>

      <p className="mt-4 text-xs text-forest-500">
        Advice text is the label catalog note attached to the predicted class — general guidance, not a
        laboratory diagnosis.
      </p>
    </Card>
  )
}

function HistoryDetailModal({ row, onClose }) {
  const raw = row?.raw_result || {}
  const confidence = confidenceValue(row?.confidence)
  return (
    <Modal
      open={Boolean(row)}
      onClose={onClose}
      size="lg"
      title={row?.disease_name || `Record #${row?.id ?? ''}`}
      footer={
        <Button variant="secondary" onClick={onClose}>
          Close
        </Button>
      }
    >
      {row ? (
        <div className="space-y-4 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadgeValue status={row.status} />
            <span className="text-forest-500">
              {row.image_name || 'no file stored'} · {humanSize(row.image_size)}
            </span>
          </div>
          <dl className="grid gap-3 sm:grid-cols-2">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-forest-500">Confidence</dt>
              <dd className="tabular-nums text-forest-800">
                {confidence === null ? 'not reported' : percent(confidence * 100, 2)}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-forest-500">Crop hint</dt>
              <dd className="text-forest-800">{row.crop_hint || '—'}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-forest-500">Uploaded</dt>
              <dd className="text-forest-800">{dateTime(row.created_at)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-forest-500">Last change</dt>
              <dd className="text-forest-800">{dateTime(row.updated_at)}</dd>
            </div>
          </dl>

          {raw.error ? (
            <div className="rounded-xl2 border border-red-200 bg-red-50 px-4 py-3 text-red-800">
              <p className="font-semibold">Backend error for this attempt{raw.stage ? ` (${raw.stage})` : ''}</p>
              <p className="mt-1 whitespace-pre-wrap">{raw.error}</p>
            </div>
          ) : null}

          {raw.docs || raw.model_dir ? (
            <div className="rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-forest-700">
              <p className="font-semibold text-forest-800">Model lookup reported by the backend</p>
              {raw.model_dir ? <p className="mt-1 break-all">Directory: <code>{raw.model_dir}</code></p> : null}
              {Array.isArray(raw.looked_for) ? <p className="mt-1">Files looked for: <code>{raw.looked_for.join(', ')}</code></p> : null}
              {raw.docs ? <p className="mt-1">Setup doc: <code>{raw.docs}</code></p> : null}
            </div>
          ) : null}

          {raw.advice ? (
            <div>
              <h3 className="mb-1 font-semibold text-forest-800">Advice</h3>
              <p className="whitespace-pre-wrap rounded-xl2 border border-forest-200 bg-forest-50 px-4 py-3">
                {raw.advice}
              </p>
            </div>
          ) : null}

          {raw.confidence_note ? (
            <p className="rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-forest-700">
              {raw.confidence_note}
            </p>
          ) : null}

          <RankedResults results={raw.results} title="Ranked classes stored with this record" />

          {raw.catalog ? (
            <div className="rounded-xl2 border border-forest-200 bg-white px-4 py-3">
              <h3 className="mb-2 font-semibold text-forest-800">Label catalog check</h3>
              <p className="text-forest-700">
                Catalog classes: {num(raw.catalog.expected_classes, 0)} · model classes:{' '}
                {num(raw.catalog.model_classes, 0)}
              </p>
              {Array.isArray(raw.catalog.unmapped_model_labels) && raw.catalog.unmapped_model_labels.length > 0 ? (
                <p className="mt-1 text-forest-600">
                  Unmapped model labels: <code>{raw.catalog.unmapped_model_labels.join(', ')}</code>
                </p>
              ) : null}
              {Array.isArray(raw.catalog.catalog_labels_absent_from_model) &&
              raw.catalog.catalog_labels_absent_from_model.length > 0 ? (
                <p className="mt-1 text-forest-600">
                  Catalog labels this model cannot output:{' '}
                  <code>{raw.catalog.catalog_labels_absent_from_model.slice(0, 8).join(', ')}</code>
                  {raw.catalog.catalog_labels_absent_from_model.length > 8 ? '…' : ''}
                </p>
              ) : null}
            </div>
          ) : null}

          {raw.model_file || raw.model_kind ? (
            <p className="text-xs text-forest-500">
              Model file: <code>{raw.model_file || '—'}</code>
              {raw.model_kind ? ` · adapter: ${raw.model_kind}` : ''}
            </p>
          ) : null}
        </div>
      ) : null}
    </Modal>
  )
}

export default function DiseaseDetection() {
  const toast = useToast()
  const [file, setFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const [cropHint, setCropHint] = useState('')
  const [topN, setTopN] = useState('3')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const [predictError, setPredictError] = useState(null)
  const [detail, setDetail] = useState(null)
  const [cropFilter, setCropFilter] = useState('')
  const debouncedCrop = useDebounced(cropFilter, 400)
  const cropApplied = useRef(false)

  const integrations = useApi(() => system.integrations(), [])
  const diseaseModel = integrations.data?.integrations?.disease_model

  const list = useList(
    ({ page, page_size, search, ...filters }) =>
      api
        .get(
          `/disease-detection/history/?${buildQuery({
            page,
            page_size,
            search: search || undefined,
            status: filters.status || undefined,
            crop: filters.crop || undefined,
            date_from: filters.date_from || undefined,
            date_to: filters.date_to || undefined,
          })}`,
        )
        .then((response) => unwrapList(response.data)),
    { pageSize: 20 },
  )

  const setListFilter = list.setFilter
  useEffect(() => {
    // The empty first pass is skipped so typing this filter does not double-load page 1.
    if (!cropApplied.current && debouncedCrop === '') {
      cropApplied.current = true
      return
    }
    cropApplied.current = true
    setListFilter('crop', debouncedCrop)
  }, [debouncedCrop, setListFilter])

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null)
      return undefined
    }
    const url = window.URL.createObjectURL(file)
    setPreviewUrl(url)
    return () => window.URL.revokeObjectURL(url)
  }, [file])

  const stats = useMemo(() => {
    const rows = list.rows
    return {
      total: list.count,
      ok: rows.filter((row) => row.status === 'ok').length,
      noModel: rows.filter((row) => row.status === 'model_unavailable').length,
      unusable: rows.filter((row) => row.status === 'invalid_image').length,
    }
  }, [list.rows, list.count])

  const localRejection = wrongExtension(file)
    ? 'The backend only accepts JPG, PNG or WEBP photos (the file name must end in one of those).'
    : fileTooLarge(file)
      ? `That file is ${humanSize(file.size)}; the API rejects anything over ${MAX_UPLOAD_BYTES / 1048576} MB.`
      : null

  const unavailable = predictError?.status === 503 || predictError?.kind === 'unavailable'
  const fieldErr = predictError?.status === 400 ? predictError.errors || {} : {}
  const refs = unavailable ? setupRefs(predictError.message, predictError.errors) : []
  const setupHint = diseaseModel?.configured ? null : diseaseModel?.setup_hint
  const allRefs = [...new Set([...refs, ...(setupHint ? [setupHint] : [])])]

  function resetForm() {
    setFile(null)
    setCropHint('')
    setTopN('3')
  }

  async function analyse(event) {
    event?.preventDefault()
    if (!file) {
      toast.info('Choose a leaf photo first.')
      return
    }
    if (localRejection) {
      toast.error(localRejection)
      return
    }
    setBusy(true)
    setPredictError(null)
    setResult(null)
    try {
      // The shared api instance defaults to application/json, which makes axios JSON-encode
      // a FormData body and drop the file. Forcing the multipart header is what keeps this a
      // real multipart upload; the browser then adds the boundary. Auth is the normal Bearer
      // header added by the api interceptor, so no token goes into the URL.
      const { data } = await api.post(
        '/disease-detection/predict/',
        toFormData({ image: file, crop_hint: cropHint, top_n: topN }),
        { headers: { 'Content-Type': 'multipart/form-data' } },
      )
      setResult(data)
      toast.success(
        data.needs_review
          ? 'Analysed — the model itself flags this answer for review.'
          : 'Analysed by the installed classifier.',
      )
      list.reload()
      integrations.reload()
    } catch (err) {
      const raw = err.friendly || { message: errorMessage(err), errors: {}, status: 0 }
      const friendly = { ...raw, message: readableMessage(raw) }
      setPredictError(friendly)
      // Failed attempts are stored with an honest status, so show them in the history.
      list.reload()
      if (friendly.status === 503 || friendly.kind === 'unavailable') {
        toast.info('No classifier is installed, so nothing was analysed.')
      } else {
        toast.error(friendly.message)
      }
    } finally {
      setBusy(false)
    }
  }

  function copyRef(value) {
    if (!navigator.clipboard?.writeText) {
      toast.info('Copy the text above manually.')
      return
    }
    navigator.clipboard.writeText(value).then(
      () => toast.success('Setup reference copied.'),
      () => toast.info('Copy the text above manually.'),
    )
  }

  return (
    <div>
      <PageHeader
        title="Plant Disease Detection"
        description="Upload a leaf photo and the installed classifier returns its own top classes, confidence and the management note attached to the predicted label."
        breadcrumbs={[{ label: 'Advisory', to: '/dashboard' }, { label: 'Disease Detection' }]}
        actions={
          <>
            <Button
              variant="secondary"
              icon={RefreshCw}
              onClick={() => {
                integrations.reload()
                list.reload()
              }}
            >
              Refresh status
            </Button>
            <LinkButton to="/assistant">Ask the assistant</LinkButton>
          </>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Classifier"
          value={
            integrations.loading
              ? '…'
              : diseaseModel
                ? diseaseModel.configured
                  ? 'Installed'
                  : 'Not installed'
                : 'Unknown'
          }
          icon={Microscope}
          tone={diseaseModel?.configured ? 'forest' : 'harvest'}
          hint={diseaseModel?.label || 'Reported by /system/integrations/'}
        />
        <StatCard label="Analyses on record" value={stats.total || '—'} icon={History} hint="Your history, newest first" />
        <StatCard label="Analysed (this page)" value={stats.ok || '—'} icon={CheckCircle2} tone="earth" />
        <StatCard label="Blocked attempts" value={stats.noModel + stats.unusable || '—'} icon={ImageOff} tone="harvest" hint="No model / unusable image" />
      </div>

      <Card
        title="Analyse a leaf photo"
        subtitle="One leaf or plant per photo works best. JPG, PNG or WEBP up to 5 MB."
        className="mb-6"
      >
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={analyse} noValidate>
          <FormErrors errors={fieldErr} />
          <Field
            label="Photo"
            htmlFor="disease-image"
            required
            error={fieldErr.image}
            hint={file ? `${file.name} · ${humanSize(file.size)}` : 'Your file is stored privately and never served by URL.'}
          >
            <input
              id="disease-image"
              name="image"
              type="file"
              accept={ACCEPT_ATTRIBUTE}
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              className="input"
            />
          </Field>
          <Field label="Crop hint" htmlFor="crop_hint" error={fieldErr.crop_hint} hint="Optional. A hint only re-ranks matching crop classes; it never creates a label the model did not score.">
            <TextInput
              id="crop_hint"
              name="crop_hint"
              value={cropHint}
              maxLength={80}
              onChange={(event) => setCropHint(event.target.value)}
              placeholder="e.g. tomato, potato, Grape"
            />
          </Field>
          <Field label="Ranked classes to return" htmlFor="top_n" error={fieldErr.top_n} hint="The API accepts 1-8 and defaults to 3.">
            <Select id="top_n" name="top_n" value={topN} onChange={(event) => setTopN(event.target.value)} options={TOP_N_OPTIONS} />
          </Field>
          <div className="flex flex-wrap items-end gap-3">
            <Button type="submit" icon={Upload} loading={busy} disabled={!file || Boolean(localRejection)}>
              Analyse photo
            </Button>
            <Button type="button" variant="secondary" onClick={resetForm} disabled={busy || !file}>
              Clear
            </Button>
          </div>

          {localRejection ? (
            <p className="sm:col-span-2 -mt-1 text-xs font-medium text-red-600" role="alert">
              {localRejection}
            </p>
          ) : null}

          {previewUrl ? (
            <div className="sm:col-span-2 flex items-center gap-3 rounded-xl2 border border-forest-100 bg-cream-50 p-3">
              <img
                src={previewUrl}
                alt={file ? `Preview of ${file.name}` : 'Selected leaf photo'}
                className="h-24 w-24 rounded-lg border border-forest-100 object-cover"
              />
              <p className="text-xs text-forest-500">
                Local preview only — nothing is sent or analysed until you press Analyse photo.
              </p>
            </div>
          ) : null}
        </form>

        <p className="mt-4 text-xs text-forest-500">
          The diagnosis below is only ever what the installed model returned. AgriSathi has no bundled
          classifier, so a missing model is reported as “not available”, never as a guessed disease.
        </p>
      </Card>

      {busy ? <div className="mb-6"><Loading label="Sending the photo to the classifier…" rows={2} /></div> : null}

      {unavailable && !busy ? (
        <Card className="mb-6">
          <div className="rounded-xl2 border border-cream-300 bg-cream-50 p-4">
            <p className="flex items-center gap-2 text-sm font-semibold text-forest-800">
              <XCircle size={16} className="text-harvest-600" aria-hidden="true" />
              The disease model is not trained or installed yet.
            </p>
            <p className="mt-2 whitespace-pre-wrap text-sm text-forest-600">{predictError.message}</p>
            <p className="mt-3 text-sm text-forest-600">
              The API replied HTTP {predictError.status} reporting status{' '}
              <code>{predictError.errors?.status || 'model_unavailable'}</code>. No prediction was invented
              or simulated in the browser — check the history below to see how this attempt was recorded.
            </p>
            {allRefs.length > 0 ? (
              <ul className="mt-3 space-y-2">
                {allRefs.map((ref) => (
                  <li key={ref} className="flex flex-wrap items-center gap-2">
                    <code className="rounded-lg bg-forest-900 px-3 py-2 text-sm break-all text-cream-50">{ref}</code>
                    <Button variant="secondary" icon={Copy} onClick={() => copyRef(ref)}>
                      Copy
                    </Button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-sm text-forest-600">
                The backend did not include a setup reference in this reply. See Settings → Integration status
                for what it reports about this feature.
              </p>
            )}
            <div className="mt-4 flex flex-wrap gap-2">
              <Button icon={RefreshCw} onClick={analyse} loading={busy} disabled={!file}>
                Try again
              </Button>
              <LinkButton variant="secondary" to="/settings">
                Integration status
              </LinkButton>
            </div>
          </div>
        </Card>
      ) : null}

      {predictError && !unavailable && !busy ? (
        <div className="mb-6">
          <ErrorState error={predictError} onRetry={analyse} />
          {predictError.status === 400 && predictError.errors?.id ? (
            <p className="mt-2 text-xs text-forest-500">
              The backend stored this attempt as record #{predictError.errors.id} with status{' '}
              <code>invalid_image</code> — you can see it in the history below.
            </p>
          ) : null}
        </div>
      ) : null}

      {result && !busy ? <DiagnosisPanel result={result} /> : null}

      <Card
        title="Analysis history"
        subtitle="Every attempt you have made, with the status the backend recorded."
        action={<SearchBox value={list.search} onChange={list.setSearch} placeholder="Search disease name…" className="w-56" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Status" htmlFor="history-status">
            <Select
              id="history-status"
              value={list.filters.status || ''}
              onChange={(event) => list.setFilter('status', event.target.value)}
              placeholder="All statuses"
              options={HISTORY_STATUSES}
            />
          </Field>
          <Field label="Crop hint" htmlFor="history-crop" hint="Debounced; matches the hint you sent.">
            <TextInput
              id="history-crop"
              value={cropFilter}
              onChange={(event) => setCropFilter(event.target.value)}
              placeholder="e.g. tomato"
            />
          </Field>
          <Field label="From date" htmlFor="history-from">
            <TextInput id="history-from" type="date" value={list.filters.date_from || ''} onChange={(event) => list.setFilter('date_from', event.target.value)} />
          </Field>
          <Field label="To date" htmlFor="history-to">
            <TextInput id="history-to" type="date" value={list.filters.date_to || ''} onChange={(event) => list.setFilter('date_to', event.target.value)} />
          </Field>
        </div>

        {list.loading ? (
          <Loading label="Loading your history…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : list.rows.length === 0 ? (
          <EmptyState
            icon={Activity}
            title="No analyses yet"
            message="Upload a leaf photo above. Even blocked attempts (no model, unusable image) are recorded here with an honest status."
            action={
              <Button icon={Upload} onClick={() => document.getElementById('disease-image')?.click()}>
                Choose a photo
              </Button>
            }
          />
        ) : (
          <>
            <Table
              columns={[
                {
                  key: 'image_name',
                  header: 'Photo',
                  render: (row) => (
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-forest-900">{row.image_name || '—'}</p>
                      <p className="mt-0.5 text-xs text-forest-500">{humanSize(row.image_size)}</p>
                    </div>
                  ),
                },
                {
                  key: 'disease_name',
                  header: 'Result',
                  render: (row) => (
                    <div className="min-w-0">
                      <p className="font-medium text-forest-900">
                        {row.disease_name || (row.status === 'ok' ? 'No name returned' : 'Not diagnosed')}
                      </p>
                      {row.crop_hint ? <p className="mt-0.5 text-xs text-forest-500">hint: {row.crop_hint}</p> : null}
                    </div>
                  ),
                },
                {
                  key: 'confidence',
                  header: 'Confidence',
                  align: 'right',
                  render: (row) => {
                    const value = confidenceValue(row.confidence)
                    return value === null ? '—' : percent(value * 100, 1)
                  },
                },
                { key: 'status', header: 'Status', render: (row) => <StatusBadgeValue status={row.status} /> },
                {
                  key: 'created_at',
                  header: 'When',
                  render: (row) => (
                    <span title={dateTime(row.created_at)}>
                      {dateOnly(row.created_at)}
                      <span className="block text-xs text-forest-500">{relativeTime(row.created_at)}</span>
                    </span>
                  ),
                },
              ]}
              rows={list.rows}
              actions={(row) => (
                <button
                  type="button"
                  onClick={() => setDetail(row)}
                  aria-label={`Details for record ${row.id}`}
                  className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-sm font-semibold text-forest-700 hover:bg-forest-50"
                >
                  <ScanSearch size={15} aria-hidden="true" /> Details
                </button>
              )}
            />
            <Pagination
              page={list.page}
              next={list.next}
              previous={list.previous}
              count={list.count}
              onPage={list.setPage}
            />
          </>
        )}
      </Card>

      <HistoryDetailModal row={detail} onClose={() => setDetail(null)} />
    </div>
  )
}
