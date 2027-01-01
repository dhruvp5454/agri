import { useEffect, useMemo, useState } from 'react'
import { BookOpen, Edit3, FlaskConical, Plus, Trash2 } from 'lucide-react'
import { farms, soilTests } from '../services'
import { api } from '../services/api'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  FormErrors,
  Loading,
  Modal,
  PageHeader,
  Select,
  Table,
  TextArea,
  TextInput,
} from '../components/ui'
import { dateOnly, errorMessage, fieldErrors, num, toDateInputValue } from '../utils/format'

const PARAMS = [
  { key: 'ph', label: 'pH', unit: '', required: true, step: '0.01', max: '14' },
  { key: 'nitrogen', label: 'Nitrogen (N)', unit: 'ppm', required: true, step: '0.01', max: '500' },
  { key: 'phosphorus', label: 'Phosphorus (P₂O₅)', unit: 'ppm', required: true, step: '0.01', max: '500' },
  { key: 'potassium', label: 'Potassium (K₂O)', unit: 'ppm', required: true, step: '0.01', max: '500' },
  { key: 'organic_carbon', label: 'Organic carbon', unit: '%', required: true, step: '0.01', max: '20' },
  { key: 'sulfur', label: 'Sulphur (S)', unit: 'ppm', required: false, step: '0.01', max: '500' },
  { key: 'zinc', label: 'Zinc (Zn)', unit: 'ppm', required: false, step: '0.01', max: '500' },
  { key: 'iron', label: 'Iron (Fe)', unit: 'ppm', required: false, step: '0.01', max: '500' },
  { key: 'ec', label: 'EC (salinity)', unit: 'dS/m', required: false, step: '0.01', max: '10' },
]

const LEVEL_TONES = { low: 'warning', medium: 'success', high: 'info' }

const EMPTY_FORM = {
  farm: '',
  test_date: '',
  ph: '',
  nitrogen: '',
  phosphorus: '',
  potassium: '',
  organic_carbon: '',
  sulfur: '',
  zinc: '',
  iron: '',
  ec: '',
  lab_name: '',
  notes: '',
}

function ratingSummary(rating) {
  const lows = Object.values(rating || {}).filter((v) => v === 'low').length
  const highs = Object.values(rating || {}).filter((v) => v === 'high').length
  return { lows, highs }
}

function SoilTestFormModal({ open, test, farmOptions, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm(
      test
        ? {
            ...EMPTY_FORM,
            ...Object.fromEntries(Object.keys(EMPTY_FORM).map((key) => [key, test[key] ?? EMPTY_FORM[key]])),
            farm: String(test.farm ?? ''),
            test_date: toDateInputValue(test.test_date),
            ph: test.ph != null ? String(test.ph) : '',
            nitrogen: test.nitrogen != null ? String(test.nitrogen) : '',
            phosphorus: test.phosphorus != null ? String(test.phosphorus) : '',
            potassium: test.potassium != null ? String(test.potassium) : '',
            organic_carbon: test.organic_carbon != null ? String(test.organic_carbon) : '',
            sulfur: test.sulfur != null ? String(test.sulfur) : '',
            zinc: test.zinc != null ? String(test.zinc) : '',
            iron: test.iron != null ? String(test.iron) : '',
            ec: test.ec != null ? String(test.ec) : '',
          }
        : { ...EMPTY_FORM, test_date: toDateInputValue(new Date()) },
    )
  }, [open, test])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  const missing = PARAMS.filter((p) => p.required && form[p.key] === '').map((p) => p.label)
  const formInvalid = missing.length > 0 || !form.farm

  async function submit(event) {
    event.preventDefault()
    if (formInvalid) return
    setBusy(true)
    setError(null)
    try {
      const payload = { ...form, farm: Number(form.farm) }
      for (const p of PARAMS) {
        if (p.required) payload[p.key] = Number(payload[p.key])
        else if (payload[p.key] === '') delete payload[p.key]
      }
      if (test) await soilTests.update(test.id, payload)
      else await soilTests.create(payload)
      toast.success(test ? 'Soil test updated.' : 'Soil test saved.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  return (
    <Modal open={open} onClose={onClose} title={test ? 'Edit soil test' : 'Add soil test'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Farm" htmlFor="farm" error={errors.farm} required>
          <Select
            id="farm"
            value={form.farm}
            onChange={update('farm')}
            error={errors.farm}
            placeholder="Select farm"
            options={(farmOptions || []).map((f) => ({ value: String(f.id), label: f.name }))}
          />
        </Field>
        <Field label="Test date" htmlFor="test_date" error={errors.test_date} required hint="Lab report date. Future dates are rejected.">
          <TextInput id="test_date" type="date" value={form.test_date} onChange={update('test_date')} error={errors.test_date} required />
        </Field>
        {PARAMS.map((p) => (
          <Field
            key={p.key}
            label={`${p.label}${p.unit ? ` (${p.unit})` : ''}`}
            htmlFor={p.key}
            error={errors[p.key]}
            required={p.required}
            hint={p.required ? undefined : 'Optional'}
          >
            <TextInput
              id={p.key}
              type="number"
              min="0"
              max={p.max}
              step={p.step}
              inputMode="decimal"
              value={form[p.key]}
              onChange={update(p.key)}
              error={errors[p.key]}
            />
          </Field>
        ))}
        <Field label="Lab name" htmlFor="lab_name" error={errors.lab_name}>
          <TextInput id="lab_name" value={form.lab_name} onChange={update('lab_name')} placeholder="e.g. District Soil Lab" />
        </Field>
        <Field label="Notes" htmlFor="notes" error={errors.notes} className="sm:col-span-2">
          <TextArea id="notes" rows={3} value={form.notes} onChange={update('notes')} />
        </Field>
        {missing.length > 0 && (
          <p className="sm:col-span-2 text-xs font-medium text-red-600" role="alert">
            Please fill: {missing.join(', ')}{!form.farm ? ', Farm' : ''}.
          </p>
        )}
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy} disabled={formInvalid}>
            {test ? 'Save changes' : 'Save soil test'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function GuidanceModal({ open, test, onClose }) {
  const res = useApi(() => api.get(`/soil-tests/${test.id}/guidance/`).then((r) => r.data), [test?.id], { skip: !open || !test })

  return (
    <Modal open={open} onClose={onClose} title={test ? `Guidance — ${test.farm_name} (${dateOnly(test.test_date)})` : 'Guidance'} size="lg">
      {res.loading ? (
        <Loading label="Building guidance…" rows={2} />
      ) : res.error ? (
        <ErrorState error={res.error} onRetry={res.reload} />
      ) : res.data ? (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {Object.entries(res.data.ratings || {}).map(([key, level]) => (
              <Badge key={key} tone={LEVEL_TONES[level] || 'neutral'}>
                {PARAMS.find((p) => p.key === key)?.label || key}: {level}
              </Badge>
            ))}
          </div>
          <ul className="space-y-2">
            {(res.data.guidance || []).map((text, i) => (
              <li key={i} className="rounded-lg border border-forest-100 bg-cream-50 px-3 py-2 text-sm text-forest-800">
                {text}
              </li>
            ))}
          </ul>
          <p className="text-xs font-medium text-harvest-600">{res.data.disclaimer}</p>
        </div>
      ) : null}
    </Modal>
  )
}

export default function SoilHealth() {
  const toast = useToast()
  const [farmFilter, setFarmFilter] = useState('')
  const [modal, setModal] = useState({ open: false, test: null })
  const [guidanceFor, setGuidanceFor] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmOptions = farmsRes.data?.results ?? []

  const params = useMemo(
    () => ({ farm: farmFilter || undefined, page_size: 100 }),
    [farmFilter],
  )
  const listRes = useApi(() => soilTests.list(params), [params])
  const rows = listRes.data?.results ?? []

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await soilTests.remove(deleting.id)
      toast.success('Soil test deleted.')
      setDeleting(null)
      listRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Soil Health"
        description="Record lab soil tests per farm. pH, N, P, K and organic carbon are classified against documented thresholds."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Soil Health' }]}
        actions={
          <Button
            icon={Plus}
            onClick={() => {
              if (farmOptions.length === 0) {
                toast.info('Add a farm first — soil tests belong to a farm.')
                return
              }
              setModal({ open: true, test: null })
            }}
          >
            Add soil test
          </Button>
        }
      />

      <Card
        title="Test history"
        subtitle="Newest tests first. Values and ranges come from the server; nothing here is estimated."
        action={
          <div className="w-48">
            <Select
              value={farmFilter}
              onChange={(e) => setFarmFilter(e.target.value)}
              placeholder="All farms"
              aria-label="Filter by farm"
              options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
            />
          </div>
        }
      >
        {listRes.loading ? (
          <Loading label="Loading soil tests…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={FlaskConical}
            title="No soil tests yet"
            message="Enter your lab report values (pH, N, P, K, organic carbon, EC) to get classification and general improvement guidance for each farm."
            action={<Button icon={Plus} onClick={() => setModal({ open: true, test: null })}>Add soil test</Button>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'farm',
                header: 'Farm / date',
                render: (t) => (
                  <div>
                    <p className="font-semibold text-forest-900">{t.farm_name}</p>
                    <p className="text-xs text-forest-500">{dateOnly(t.test_date)}{t.lab_name ? ` · ${t.lab_name}` : ''}</p>
                  </div>
                ),
              },
              { key: 'ph', header: 'pH', align: 'right', render: (t) => num(t.ph, 2) },
              { key: 'nitrogen', header: 'N ppm', align: 'right', render: (t) => num(t.nitrogen) },
              { key: 'phosphorus', header: 'P ppm', align: 'right', render: (t) => num(t.phosphorus) },
              { key: 'potassium', header: 'K ppm', align: 'right', render: (t) => num(t.potassium) },
              { key: 'organic_carbon', header: 'OC %', align: 'right', render: (t) => num(t.organic_carbon, 2) },
              { key: 'ec', header: 'EC dS/m', align: 'right', render: (t) => (t.ec == null ? '—' : num(t.ec, 2)) },
              {
                key: 'rating',
                header: 'Flagged',
                render: (t) => {
                  const { lows, highs } = ratingSummary(t.rating)
                  if (lows === 0 && highs === 0) return <Badge tone="success">balanced</Badge>
                  return (
                    <span className="inline-flex gap-1">
                      {lows > 0 && <Badge tone="warning">{lows} low</Badge>}
                      {highs > 0 && <Badge tone="info">{highs} high</Badge>}
                    </span>
                  )
                },
              },
            ]}
            rows={rows}
            actions={(t) => (
              <span className="inline-flex gap-1">
                <button type="button" onClick={() => setGuidanceFor(t)} aria-label={`Guidance for soil test ${t.id}`} className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                  <BookOpen size={16} />
                </button>
                <button type="button" onClick={() => setModal({ open: true, test: t })} aria-label={`Edit soil test ${t.id}`} className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                  <Edit3 size={16} />
                </button>
                <button type="button" onClick={() => setDeleting(t)} aria-label={`Delete soil test ${t.id}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={16} />
                </button>
              </span>
            )}
          />
        )}
      </Card>

      <SoilTestFormModal
        open={modal.open}
        test={modal.test}
        farmOptions={farmOptions}
        onClose={() => setModal({ open: false, test: null })}
        onSaved={() => {
          setModal({ open: false, test: null })
          listRes.reload()
        }}
      />

      <GuidanceModal open={Boolean(guidanceFor)} test={guidanceFor} onClose={() => setGuidanceFor(null)} />

      <ConfirmDialog
        open={Boolean(deleting)}
        title="Delete this soil test?"
        message={`The soil test for ${deleting?.farm_name || 'this farm'} dated ${deleting ? dateOnly(deleting.test_date) : ''} will be removed. This cannot be undone.`}
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
