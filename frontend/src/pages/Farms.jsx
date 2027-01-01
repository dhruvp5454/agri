import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Edit3, MapPin, Plus, Ruler, Sprout, Trash2 } from 'lucide-react'
import { farms } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import { SearchBox } from '../layouts/AppLayout'
import {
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
  StatCard,
  Table,
  TextArea,
  TextInput,
} from '../components/ui'
import { AREA_UNITS, IRRIGATION_METHODS, SOIL_TYPES } from '../utils/constants'
import { errorMessage, fieldErrors, num } from '../utils/format'

const EMPTY_FORM = {
  name: '',
  location: '',
  village: '',
  district: '',
  state: '',
  area: '',
  area_unit: 'acre',
  soil_type: 'loamy',
  irrigation_method: 'rainfed',
  latitude: '',
  longitude: '',
  notes: '',
}

function FarmFormModal({ open, farm, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm(
      farm
        ? {
            ...EMPTY_FORM,
            ...Object.fromEntries(
              Object.keys(EMPTY_FORM).map((key) => [key, farm[key] ?? EMPTY_FORM[key]]),
            ),
            area: farm.area != null ? String(farm.area) : '',
            latitude: farm.latitude ?? '',
            longitude: farm.longitude ?? '',
          }
        : EMPTY_FORM,
    )
  }, [open, farm])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const payload = { ...form }
      payload.area = Number(payload.area)
      if (payload.latitude === '') delete payload.latitude
      if (payload.longitude === '') delete payload.longitude
      if (farm) await farms.update(farm.id, payload)
      else await farms.create(payload)
      toast.success(farm ? 'Farm updated.' : 'Farm added.')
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
    <Modal open={open} onClose={onClose} title={farm ? `Edit ${farm.name}` : 'Add a farm'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Farm name" htmlFor="name" error={errors.name} required className="sm:col-span-2">
          <TextInput id="name" value={form.name} onChange={update('name')} error={errors.name} required />
        </Field>
        <Field label="Location" htmlFor="location" error={errors.location} required className="sm:col-span-2" hint="Village/tehsil and district, or any label you recognise.">
          <TextInput id="location" value={form.location} onChange={update('location')} error={errors.location} required />
        </Field>
        <Field label="Area" htmlFor="area" error={errors.area} required>
          <TextInput id="area" type="number" min="0.001" step="0.001" inputMode="decimal" value={form.area} onChange={update('area')} error={errors.area} />
        </Field>
        <Field label="Area unit" htmlFor="area_unit" error={errors.area_unit}>
          <Select id="area_unit" value={form.area_unit} options={AREA_UNITS} onChange={update('area_unit')} />
        </Field>
        <Field label="Soil type" htmlFor="soil_type" error={errors.soil_type}>
          <Select id="soil_type" value={form.soil_type} options={SOIL_TYPES} onChange={update('soil_type')} />
        </Field>
        <Field label="Irrigation method" htmlFor="irrigation_method" error={errors.irrigation_method}>
          <Select id="irrigation_method" value={form.irrigation_method} options={IRRIGATION_METHODS} onChange={update('irrigation_method')} />
        </Field>
        <Field label="Village" htmlFor="village" error={errors.village}>
          <TextInput id="village" value={form.village} onChange={update('village')} />
        </Field>
        <Field label="District" htmlFor="district" error={errors.district}>
          <TextInput id="district" value={form.district} onChange={update('district')} />
        </Field>
        <Field label="State" htmlFor="state" error={errors.state}>
          <TextInput id="state" value={form.state} onChange={update('state')} />
        </Field>
        <Field label="Notes" htmlFor="notes" error={errors.notes} className="sm:col-span-2">
          <TextArea id="notes" value={form.notes} onChange={update('notes')} rows={3} />
        </Field>
        <p className="sm:col-span-2 -mt-1 text-xs text-forest-500">
          Latitude/longitude (optional) improve weather accuracy for this farm.
        </p>
        <Field label="Latitude" htmlFor="latitude" error={errors.latitude}>
          <TextInput id="latitude" type="number" step="0.000001" value={form.latitude} onChange={update('latitude')} placeholder="22.5713" />
        </Field>
        <Field label="Longitude" htmlFor="longitude" error={errors.longitude}>
          <TextInput id="longitude" type="number" step="0.000001" value={form.longitude} onChange={update('longitude')} placeholder="88.3614" />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy}>{farm ? 'Save changes' : 'Add farm'}</Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Farms() {
  const toast = useToast()
  const [query, setQuery] = useState('')
  const [modal, setModal] = useState({ open: false, farm: null })
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const { data, loading, error, reload } = useApi(() => farms.list({ search: query || undefined, page_size: 100 }), [query])

  const rows = data?.results ?? []
  const stats = useMemo(() => {
    const unitTotals = rows.reduce((acc, farm) => {
      acc[farm.area_unit] = (acc[farm.area_unit] || 0) + Number(farm.area || 0)
      return acc
    }, {})
    return {
      count: rows.length,
      units: Object.entries(unitTotals).map(([unit, total]) => `${num(total, 2)} ${unit}`),
    }
  }, [rows])

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await farms.remove(deleting.id)
      toast.success(`${deleting.name} removed.`)
      setDeleting(null)
      reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="My Farms"
        description="Add every plot you cultivate. Farms power crop records, weather, irrigation and reports."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'My Farms' }]}
        actions={<Button icon={Plus} onClick={() => setModal({ open: true, farm: null })}>Add farm</Button>}
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard label="Farms" value={stats.count} icon={Sprout} to="/farms" />
        <StatCard label="Recorded area" value={stats.units.join(' · ') || '—'} icon={Ruler} tone="earth" />
        <StatCard label="Crops" value={<Link to="/crops" className="link">Manage crops</Link>} icon={Sprout} tone="harvest" />
      </div>

      <Card
        title="Farm list"
        action={<SearchBox value={query} onChange={setQuery} placeholder="Search name or location…" className="w-56" />}
      >
        {loading ? (
          <Loading label="Loading your farms…" />
        ) : error ? (
          <ErrorState error={error} onRetry={reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Sprout}
            title="No farms yet"
            message="Add your first farm to unlock crop records, weather for that location, irrigation planning and reports."
            action={<Button icon={Plus} onClick={() => setModal({ open: true, farm: null })}>Add your first farm</Button>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'name',
                header: 'Farm',
                render: (farm) => (
                  <div>
                    <p className="font-semibold text-forest-900">{farm.name}</p>
                    <p className="mt-0.5 flex items-center gap-1 text-xs text-forest-500">
                      <MapPinInline /> {farm.location}
                      {farm.state ? `, ${farm.state}` : ''}
                    </p>
                  </div>
                ),
              },
              { key: 'area', header: 'Area', align: 'right', render: (farm) => `${num(farm.area)} ${farm.area_unit}` },
              { key: 'soil_type', header: 'Soil', render: (farm) => farm.soil_type },
              { key: 'irrigation_method', header: 'Irrigation', render: (farm) => farm.irrigation_method },
              {
                key: 'crops',
                header: 'Crops',
                render: (farm) => (
                  <Link to={`/crops?farm=${farm.id}`} className="link text-sm">
                    View crops
                  </Link>
                ),
              },
            ]}
            rows={rows}
            actions={(farm) => (
              <span className="inline-flex gap-1">
                <button type="button" onClick={() => setModal({ open: true, farm })} aria-label={`Edit ${farm.name}`} className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                  <Edit3 size={16} />
                </button>
                <button type="button" onClick={() => setDeleting(farm)} aria-label={`Delete ${farm.name}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={16} />
                </button>
              </span>
            )}
          />
        )}
      </Card>

      <FarmFormModal
        open={modal.open}
        farm={modal.farm}
        onClose={() => setModal({ open: false, farm: null })}
        onSaved={() => {
          setModal({ open: false, farm: null })
          reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete ${deleting?.name || 'farm'}?`}
        message="This also removes the crop records attached to this farm. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}

function MapPinInline() {
  return <MapPin size={12} aria-hidden="true" />
}
