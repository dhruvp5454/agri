import { useEffect, useMemo, useState } from 'react'
import { Edit3, Leaf, Plus, Trash2 } from 'lucide-react'
import { crops, farms } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import { SearchBox } from '../layouts/AppLayout'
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
  StatCard,
  StatusBadge,
  Table,
  TextArea,
  TextInput,
} from '../components/ui'
import { CROP_SEASONS, CROP_STATUSES } from '../utils/constants'
import { dateOnly, errorMessage, fieldErrors, num, toDateInputValue } from '../utils/format'

const EMPTY_FORM = {
  farm: '',
  crop_name: '',
  variety: '',
  season: 'kharif',
  planted_date: '',
  expected_harvest_date: '',
  harvested_date: '',
  area: '',
  status: 'active',
  notes: '',
}

function CropFormModal({ open, crop, farmOptions, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm(
      crop
        ? {
            farm: String(crop.farm ?? ''),
            crop_name: crop.crop_name ?? '',
            variety: crop.variety ?? '',
            season: crop.season ?? 'kharif',
            planted_date: toDateInputValue(crop.planted_date),
            expected_harvest_date: toDateInputValue(crop.expected_harvest_date),
            harvested_date: toDateInputValue(crop.harvested_date),
            area: crop.area != null ? String(crop.area) : '',
            status: crop.status ?? 'active',
            notes: crop.notes ?? '',
          }
        : { ...EMPTY_FORM, farm: farmOptions?.[0]?.id ? String(farmOptions[0].id) : '' },
    )
  }, [open, crop, farmOptions])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const payload = { ...form, farm: Number(form.farm) }
      if (payload.area === '') delete payload.area
      if (payload.harvested_date === '') delete payload.harvested_date
      if (crop) await crops.update(crop.id, payload)
      else await crops.create(payload)
      toast.success(crop ? 'Crop record updated.' : 'Crop record added.')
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
    <Modal open={open} onClose={onClose} title={crop ? `Edit ${crop.crop_name}` : 'Add a crop record'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Farm" htmlFor="farm" error={errors.farm} required>
          <Select
            id="farm"
            value={form.farm}
            onChange={update('farm')}
            error={errors.farm}
            placeholder="Select farm"
            options={(farmOptions || []).map((f) => ({ value: String(f.id), label: `${f.name} (${num(f.area)} ${f.area_unit})` }))}
          />
        </Field>
        <Field label="Season" htmlFor="season" error={errors.season}>
          <Select id="season" value={form.season} options={CROP_SEASONS} onChange={update('season')} />
        </Field>
        <Field label="Crop name" htmlFor="crop_name" error={errors.crop_name} required>
          <TextInput id="crop_name" value={form.crop_name} onChange={update('crop_name')} error={errors.crop_name} required />
        </Field>
        <Field label="Variety" htmlFor="variety" error={errors.variety} hint="Optional, e.g. GW-366, CO-3">
          <TextInput id="variety" value={form.variety} onChange={update('variety')} />
        </Field>
        <Field label="Planting date" htmlFor="planted_date" error={errors.planted_date}>
          <TextInput id="planted_date" type="date" value={form.planted_date} onChange={update('planted_date')} />
        </Field>
        <Field label="Expected harvest" htmlFor="expected_harvest_date" error={errors.expected_harvest_date}>
          <TextInput id="expected_harvest_date" type="date" value={form.expected_harvest_date} onChange={update('expected_harvest_date')} />
        </Field>
        <Field label="Actual harvest date" htmlFor="harvested_date" error={errors.harvested_date} hint="Set automatically when you mark the crop harvested.">
          <TextInput id="harvested_date" type="date" value={form.harvested_date} onChange={update('harvested_date')} />
        </Field>
        <Field label="Area cultivated" htmlFor="area" error={errors.area} hint="Leave blank to use the farm's full area.">
          <TextInput id="area" type="number" step="0.001" min="0" value={form.area} onChange={update('area')} />
        </Field>
        <Field label="Status" htmlFor="status" error={errors.status}>
          <Select id="status" value={form.status} options={CROP_STATUSES} onChange={update('status')} />
        </Field>
        <Field label="Notes" htmlFor="notes" error={errors.notes} className="sm:col-span-2">
          <TextArea id="notes" rows={3} value={form.notes} onChange={update('notes')} />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy}>{crop ? 'Save changes' : 'Add crop'}</Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Crops() {
  const toast = useToast()
  const [query, setQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [farmFilter, setFarmFilter] = useState('')
  const [modal, setModal] = useState({ open: false, crop: null })
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const params = useMemo(
    () => ({ search: query || undefined, status: statusFilter || undefined, farm: farmFilter || undefined, page_size: 100 }),
    [query, statusFilter, farmFilter],
  )
  const listRes = useApi(() => crops.list(params), [params])
  const summaryRes = useApi(() => crops.summary(), [])
  const upcomingRes = useApi(() => crops.upcomingHarvests(), [])

  const rows = listRes.data?.results ?? []
  const farmOptions = farmsRes.data?.results ?? []

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await crops.remove(deleting.id)
      toast.success(`${deleting.crop_name} record deleted.`)
      setDeleting(null)
      listRes.reload()
      summaryRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Crops"
        description="Track what is planted where, when it is due for harvest, and what is finished."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Crops' }]}
        actions={
          <Button
            icon={Plus}
            onClick={() => {
              if (farmOptions.length === 0) {
                toast.info('Add a farm first — crops must belong to one.')
                return
              }
              setModal({ open: true, crop: null })
            }}
          >
            Add crop
          </Button>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total records" value={summaryRes.data?.total ?? '—'} icon={Leaf} />
        <StatCard label="Active" value={summaryRes.data?.active ?? '—'} icon={Leaf} tone="forest" />
        <StatCard label="Planned" value={summaryRes.data?.planned ?? '—'} icon={Leaf} tone="harvest" />
        <StatCard label="Harvested" value={summaryRes.data?.harvested ?? '—'} icon={Leaf} tone="earth" />
      </div>

      {upcomingRes.data?.results?.length > 0 && (
        <Card title="Harvests in the next 45 days" className="mb-6">
          <ul className="divide-y divide-forest-100">
            {upcomingRes.data.results.map((crop) => (
              <li key={crop.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                <span className="font-medium text-forest-800">
                  {crop.crop_name}
                  {crop.variety ? ` · ${crop.variety}` : ''}
                  <span className="ml-2 text-xs text-forest-500">@ {crop.farm_name}</span>
                </span>
                <span className="flex items-center gap-3">
                  <Badge tone="warning">{dateOnly(crop.expected_harvest_date)}</Badge>
                  <StatusBadge status={crop.status} />
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card
        title="Crop records"
        action={<SearchBox value={query} onChange={setQuery} placeholder="Search crop or farm…" className="w-56" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Status">
            <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} placeholder="All statuses" options={CROP_STATUSES} />
          </Field>
          <Field label="Farm">
            <Select
              value={farmFilter}
              onChange={(e) => setFarmFilter(e.target.value)}
              placeholder="All farms"
              options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
            />
          </Field>
        </div>

        {listRes.loading ? (
          <Loading label="Loading crops…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Leaf}
            title="No crop records yet"
            message="Add a crop to a farm to start tracking sowing dates, harvest windows and per-crop costs."
            action={<Button icon={Plus} onClick={() => setModal({ open: true, crop: null })}>Add crop</Button>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'crop_name',
                header: 'Crop',
                render: (crop) => (
                  <div>
                    <p className="font-semibold text-forest-900">
                      {crop.crop_name}
                      {crop.variety ? <span className="text-forest-500"> · {crop.variety}</span> : null}
                    </p>
                    <p className="text-xs text-forest-500">{crop.farm_name} · {crop.season}</p>
                  </div>
                ),
              },
              { key: 'planted_date', header: 'Sown', render: (crop) => dateOnly(crop.planted_date) },
              { key: 'expected_harvest_date', header: 'Expected harvest', render: (crop) => dateOnly(crop.expected_harvest_date) },
              { key: 'area', header: 'Area', align: 'right', render: (crop) => (crop.area ? `${num(crop.area)} ${crop.effective_area_unit || ''}` : 'Farm area') },
              { key: 'status', header: 'Status', render: (crop) => <StatusBadge status={crop.status} /> },
            ]}
            rows={rows}
            actions={(crop) => (
              <span className="inline-flex gap-1">
                <button type="button" onClick={() => setModal({ open: true, crop })} aria-label={`Edit ${crop.crop_name}`} className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                  <Edit3 size={16} />
                </button>
                <button type="button" onClick={() => setDeleting(crop)} aria-label={`Delete ${crop.crop_name}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={16} />
                </button>
              </span>
            )}
          />
        )}
      </Card>

      <CropFormModal
        open={modal.open}
        crop={modal.crop}
        farmOptions={farmOptions}
        onClose={() => setModal({ open: false, crop: null })}
        onSaved={() => {
          setModal({ open: false, crop: null })
          listRes.reload()
          summaryRes.reload()
          upcomingRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete ${deleting?.crop_name || 'crop record'}?`}
        message="The crop record and its link to cost/income entries will be removed. Financial transactions are kept but lose the crop link."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
