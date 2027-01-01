import { useState } from 'react'
import { History, Leaf, RefreshCw, Sparkles, Sprout } from 'lucide-react'
import { farms, recommendations } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  Loading,
  PageHeader,
  Select,
  TextInput,
} from '../components/ui'
import { dateOnly, errorMessage, percent, relativeTime } from '../utils/format'

// Ranges and units mirror the backend exactly:
// recommendations/serializers.py CropPredictSerializer +
// ai_engine/crop_recommendation/predictor.py FEATURE_RANGES.
const FEATURES = [
  { name: 'N', label: 'Nitrogen (N)', min: 0, max: 200, step: '0.01', unit: 'kg/ha', hint: 'Soil nitrogen available to the crop.' },
  { name: 'P', label: 'Phosphorus (P)', min: 0, max: 200, step: '0.01', unit: 'kg/ha', hint: 'Soil phosphorus level.' },
  { name: 'K', label: 'Potassium (K)', min: 0, max: 250, step: '0.01', unit: 'kg/ha', hint: 'Soil potassium level.' },
  { name: 'temperature', label: 'Temperature', min: -5, max: 60, step: '0.01', unit: '°C', hint: 'Average growing temperature.' },
  { name: 'humidity', label: 'Humidity', min: 0, max: 100, step: '0.01', unit: '%', hint: 'Average relative humidity.' },
  { name: 'ph', label: 'Soil pH', min: 0, max: 14, step: '0.01', unit: '', hint: 'Soil acidity/alkalinity (0–14).' },
  { name: 'rainfall', label: 'Rainfall', min: 0, max: 500, step: '0.01', unit: 'mm', hint: 'Annual/season rainfall in millimetres.' },
]

const TOP_N_OPTIONS = [1, 2, 3, 4, 5, 6, 7].map((n) => ({ value: String(n), label: `Top ${n}` }))

const EMPTY_FORM = FEATURES.reduce((acc, f) => ({ ...acc, [f.name]: '' }), { farm: '', top_n: '3' })

// Pull the exact setup command the backend returns in its 503 message.
function commandFromError(message) {
  const match = /Run:\s*(.+)/.exec(message || '')
  return match ? match[1].trim() : null
}

function ResultCard({ result }) {
  const topRec = result.results?.[0]
  return (
    <Card title="Recommendation" subtitle={result.recommendation ? `Best match: ${result.recommendation}` : undefined} className="mb-6">
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex items-center gap-4 rounded-xl2 bg-forest-50 px-4 py-3">
          <span className="grid h-12 w-12 place-items-center rounded-full bg-forest-100 text-forest-700">
            <Sprout size={22} aria-hidden="true" />
          </span>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">Recommended crop</p>
            <p className="text-lg font-bold capitalize text-forest-900">{topRec?.crop || '—'}</p>
          </div>
        </div>
        <div className="flex items-center gap-4 rounded-xl2 bg-cream-100 px-4 py-3">
          <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
            <span>
              <span className="text-forest-500">Model</span> <span className="font-semibold text-forest-800">{result.model_version || 'unknown'}</span>
            </span>
            {result.model_accuracy != null && (
              <span>
                <span className="text-forest-500">Accuracy</span> <span className="font-semibold text-forest-800">{percent(Number(result.model_accuracy) * 100, 1)}</span>
              </span>
            )}
          </div>
        </div>
      </div>

      <h3 className="mt-5 mb-2 text-sm font-semibold text-forest-800">Top recommendations</h3>
      <ul className="space-y-2">
        {(result.results || []).map((rec, i) => (
          <li key={`${rec.crop}-${i}`} className="flex items-center gap-3">
            <span className="w-6 text-sm font-semibold text-forest-500">{i + 1}</span>
            <span className="w-40 capitalize text-sm font-medium text-forest-900">{rec.crop}</span>
            <span className="h-2.5 flex-1 overflow-hidden rounded-full bg-cream-200">
              <span className="block h-full rounded-full bg-forest-500" style={{ width: `${Math.max(0, Math.min(100, Number(rec.confidence) * 100))}%` }} />
            </span>
            <span className="w-16 text-right text-sm tabular-nums text-forest-600">{percent(Number(rec.confidence) * 100, 1)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-forest-500">
        Confidence is the model's predicted probability for each crop and is not a guarantee of yield.
      </p>
    </Card>
  )
}

export default function CropRecommendation() {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmOptions = farmsRes.data?.results ?? []

  const historyRes = useApi(() => recommendations.list({ page_size: 20 }), [])
  const historyRows = historyRes.data?.results ?? []

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  const missingRequired = FEATURES.some((f) => form[f.name] === '')

  const errors = error?.errors || {}

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const payload = {}
      FEATURES.forEach((f) => { payload[f.name] = form[f.name] })
      payload.top_n = Number(form.top_n)
      if (form.farm) payload.farm = Number(form.farm)
      const data = await recommendations.predict(payload)
      setResult(data)
      toast.success('Recommendation ready.')
      historyRes.reload()
    } catch (err) {
      setError(err.friendly || { message: errorMessage(err), errors: {} })
    } finally {
      setBusy(false)
    }
  }

  const isUnavailable = error?.status === 503 || error?.kind === 'unavailable'
  const setupCommand = isUnavailable ? commandFromError(error.message) : null

  return (
    <div>
      <PageHeader
        title="AI Crop Recommendation"
        description="Enter soil and climate readings for your field. The trained model ranks crops by predicted suitability using real probabilities."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Crop Recommendation' }]}
      />

      <Card title="Field inputs" className="mb-6">
        <form onSubmit={submit} noValidate>
          <FormErrors errors={errors} />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <Field
                key={f.name}
                label={`${f.label}${f.unit ? ` (${f.unit})` : ''}`}
                htmlFor={f.name}
                error={errors[f.name]}
                required
                hint={`${f.hint} Range ${f.min}–${f.max}${f.unit ? ` ${f.unit}` : ''}.`}
              >
                <TextInput
                  id={f.name}
                  type="number"
                  min={f.min}
                  max={f.max}
                  step={f.step}
                  inputMode="decimal"
                  value={form[f.name]}
                  onChange={update(f.name)}
                  error={errors[f.name]}
                  required
                />
              </Field>
            ))}
            <Field label="Farm" htmlFor="farm" hint="Optional — links this prediction to a farm.">
              <Select
                id="farm"
                value={form.farm}
                onChange={update('farm')}
                placeholder="No farm"
                options={farmOptions.map((farm) => ({ value: String(farm.id), label: farm.name }))}
              />
            </Field>
            <Field label="How many to rank" htmlFor="top_n" hint="The model can rank up to 7 crops.">
              <Select id="top_n" value={form.top_n} onChange={update('top_n')} options={TOP_N_OPTIONS} />
            </Field>
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Button type="submit" icon={Sparkles} loading={busy} disabled={missingRequired}>
              Get recommendation
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => { setForm(EMPTY_FORM); setResult(null); setError(null) }}
            >
              Reset
            </Button>
            {missingRequired && <span className="text-xs text-forest-500">Fill all seven field readings to run the model.</span>}
          </div>
        </form>
      </Card>

      {busy && <Loading label="Asking the model…" rows={2} />}

      {isUnavailable && !busy && (
        <Card className="mb-6">
          <div className="flex flex-col gap-3 rounded-xl2 border border-cream-300 bg-cream-50 p-4">
            <p className="text-sm font-semibold text-forest-800">The recommendation model is not trained yet.</p>
            <p className="text-sm text-forest-600">{error.message}</p>
            {setupCommand && (
              <div className="flex flex-wrap items-center gap-2">
                <code className="rounded-lg bg-forest-900 px-3 py-2 text-sm text-cream-50">{setupCommand}</code>
                <Button
                  variant="secondary"
                  onClick={() => {
                    navigator.clipboard?.writeText(setupCommand).then(
                      () => toast.success('Setup command copied.'),
                      () => toast.info('Copy the command manually.'),
                    )
                  }}
                >
                  Copy command
                </Button>
              </div>
            )}
          </div>
        </Card>
      )}

      {error && !isUnavailable && !busy && <div className="mb-6"><ErrorState error={error} onRetry={submit} /></div>}

      {result && !busy && <ResultCard result={result} />}

      <Card
        title="Recommendation history"
        subtitle="Your past predictions, newest first."
        action={
          <Button variant="secondary" icon={RefreshCw} onClick={historyRes.reload}>
            Refresh
          </Button>
        }
      >
        {historyRes.loading ? (
          <Loading label="Loading history…" />
        ) : historyRes.error ? (
          <ErrorState error={historyRes.error} onRetry={historyRes.reload} />
        ) : historyRows.length === 0 ? (
          <EmptyState icon={History} title="No predictions yet" message="Run a recommendation above and it will be saved here." />
        ) : (
          <ul className="divide-y divide-forest-100">
            {historyRows.map((item) => (
              <li key={item.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="font-semibold capitalize text-forest-900">
                    <Leaf size={14} className="mr-1 inline text-forest-500" aria-hidden="true" />
                    {item.recommended_crop}
                  </p>
                  <p className="mt-0.5 text-xs text-forest-500">
                    {item.farm_name ? `${item.farm_name} · ` : ''}
                    {item.model_version ? `model ${item.model_version} · ` : ''}
                    {relativeTime(item.created_at)} ({dateOnly(item.created_at)})
                  </p>
                  {Array.isArray(item.top_recommendations) && item.top_recommendations.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {item.top_recommendations.map((rec, i) => (
                        <Badge key={`${item.id}-${rec.crop}-${i}`} tone={i === 0 ? 'success' : 'neutral'}>
                          <span className="capitalize">{rec.crop}</span> · {percent(Number(rec.confidence) * 100, 0)}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
