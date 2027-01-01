import { useEffect, useMemo, useState } from 'react'
import { CalendarCheck2, Check, Copy, Cpu, Droplets, Edit3, Eye, KeyRound, RefreshCw, Trash2 } from 'lucide-react'
import { crops, farms, irrigation } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  Checkbox,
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
import { IRRIGATION_METHODS } from '../utils/constants'
import { dateOnly, dateTime, dayStatus, errorMessage, fieldErrors, num, toDateInputValue } from '../utils/format'

const EMPTY_FORM = {
  farm: '',
  crop: '',
  method: '',
  frequency_days: '',
  next_due_date: '',
  amount_note: '',
  active: true,
}

function ScheduleFormModal({ open, schedule, farmOptions, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const cropRes = useApi(
    () => crops.list({ farm: form.farm || undefined, page_size: 100 }),
    [form.farm],
    { skip: !open },
  )
  const cropOptions = cropRes.data?.results ?? []

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm(
      schedule
        ? {
            farm: String(schedule.farm ?? ''),
            crop: schedule.crop != null ? String(schedule.crop) : '',
            method: schedule.method ?? '',
            frequency_days: String(schedule.frequency_days ?? ''),
            next_due_date: toDateInputValue(schedule.next_due_date),
            amount_note: schedule.amount_note ?? '',
            active: schedule.active,
          }
        : { ...EMPTY_FORM, next_due_date: toDateInputValue(new Date()) },
    )
  }, [open, schedule])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  const formInvalid = !form.farm || form.frequency_days === '' || !form.next_due_date

  async function submit(event) {
    event.preventDefault()
    if (formInvalid) return
    setBusy(true)
    setError(null)
    try {
      const payload = {
        farm: Number(form.farm),
        frequency_days: Number(form.frequency_days),
        next_due_date: form.next_due_date,
        amount_note: form.amount_note,
        active: form.active,
      }
      if (form.method) payload.method = form.method
      if (form.crop) payload.crop = Number(form.crop)
      if (schedule) await irrigation.schedules.update(schedule.id, payload)
      else await irrigation.schedules.create(payload)
      toast.success(schedule ? 'Schedule updated.' : 'Irrigation schedule created.')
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
    <Modal open={open} onClose={onClose} title={schedule ? 'Edit schedule' : 'New irrigation schedule'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Farm" htmlFor="sch-farm" error={errors.farm} required>
          <Select
            id="sch-farm"
            value={form.farm}
            onChange={update('farm')}
            error={errors.farm}
            placeholder="Select farm"
            options={(farmOptions || []).map((f) => ({ value: String(f.id), label: f.name }))}
          />
        </Field>
        <Field
          label="Crop (optional)"
          htmlFor="sch-crop"
          error={errors.crop}
          hint="Links the plan to one crop so the stage can inform recommendations."
        >
          <Select
            id="sch-crop"
            value={form.crop}
            onChange={update('crop')}
            error={errors.crop}
            placeholder={form.farm ? 'No crop' : 'Pick a farm first'}
            disabled={!form.farm}
            options={cropOptions.map((c) => ({ value: String(c.id), label: `${c.crop_name}${c.variety ? ` (${c.variety})` : ''}` }))}
          />
        </Field>
        <Field label="Method" htmlFor="sch-method" error={errors.method} hint="Leave blank to inherit the farm's irrigation method.">
          <Select id="sch-method" value={form.method} onChange={update('method')} error={errors.method} placeholder="Farm default" options={IRRIGATION_METHODS} />
        </Field>
        <Field label="Frequency (days)" htmlFor="sch-frequency" error={errors.frequency_days} required hint="Between 1 and 60 days between irrigations.">
          <TextInput
            id="sch-frequency"
            type="number"
            min="1"
            max="60"
            step="1"
            value={form.frequency_days}
            onChange={update('frequency_days')}
            error={errors.frequency_days}
            required
          />
        </Field>
        <Field label="Next due date" htmlFor="sch-next-due" error={errors.next_due_date} required hint="Today or later — past dates are rejected.">
          <TextInput id="sch-next-due" type="date" value={form.next_due_date} onChange={update('next_due_date')} error={errors.next_due_date} required />
        </Field>
        <Field label="Amount per event (your words)" htmlFor="sch-amount" error={errors.amount_note} hint="Only what you actually know (e.g. 'one borewell run ~2 hours'). The app never converts this into claimed litres.">
          <TextArea id="sch-amount" rows={2} value={form.amount_note} onChange={update('amount_note')} />
        </Field>
        <div className="sm:col-span-2">
          <Checkbox id="sch-active" label="Schedule is active" checked={form.active} onChange={(e) => setForm((f) => ({ ...f, active: e.target.checked }))} />
        </div>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy} disabled={formInvalid}>
            {schedule ? 'Save changes' : 'Create schedule'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function CompleteWateringModal({ open, schedule, onClose, onDone }) {
  const toast = useToast()
  const [doneDate, setDoneDate] = useState('')
  const [amount, setAmount] = useState('')
  const [notes, setNotes] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setDoneDate(toDateInputValue(new Date()))
    setAmount('')
    setNotes('')
  }, [open, schedule])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const payload = { done_date: doneDate }
      if (amount !== '') payload.water_amount = Number(amount)
      if (notes) payload.notes = notes
      await irrigation.complete(schedule.id, payload)
      toast.success('Watering logged — next due date advanced.')
      onDone()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  return (
    <Modal open={open} onClose={onClose} title={schedule ? `Complete watering — ${schedule.farm_name}` : 'Complete watering'}>
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <p className="text-sm text-forest-500">
          Logs one irrigation session and moves the next due date by {schedule ? schedule.frequency_days : '—'} day(s)
          from the later of the old due date and today.
        </p>
        <Field label="Done on" htmlFor="done-date" error={errors.done_date} required>
          <TextInput id="done-date" type="date" value={doneDate} onChange={(e) => setDoneDate(e.target.value)} error={errors.done_date} required />
        </Field>
        <Field label="Water amount (optional)" htmlFor="water-amount" error={errors.water_amount} hint="Only if you actually metered it (e.g. m³ or litres as you record them).">
          <TextInput id="water-amount" type="number" min="0" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} error={errors.water_amount} />
        </Field>
        <Field label="Notes" htmlFor="complete-notes" error={errors.notes}>
          <TextArea id="complete-notes" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />
        </Field>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy} icon={CalendarCheck2}>Log watering</Button>
        </div>
      </form>
    </Modal>
  )
}

const EMPTY_DEVICE = {
  farm: '',
  name: '',
  device_id: '',
  mode: 'real',
  active: true,
  notes: '',
}

const DEVICE_MODES = [
  { value: 'real', label: 'Real hardware' },
  { value: 'simulated', label: 'Simulated / test device' },
]

function DeviceFormModal({ open, device, farmOptions, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_DEVICE)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm(
      device
        ? {
            farm: device.farm != null ? String(device.farm) : '',
            name: device.name ?? '',
            device_id: device.device_id ?? '',
            mode: device.mode ?? 'real',
            active: Boolean(device.active),
            notes: device.notes ?? '',
          }
        : { ...EMPTY_DEVICE, farm: farmOptions[0] ? String(farmOptions[0].id) : '' },
    )
  }, [open, device, farmOptions])

  const errors = { ...clientErrors, ...fieldErrors(error) }
  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.farm) client.farm = 'Choose the farm this node reports on.'
    if (!form.name.trim()) client.name = 'Give the device a name you will recognise.'
    if (!form.device_id.trim()) client.device_id = 'Enter the identifier the hardware sends.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        farm: Number(form.farm),
        name: form.name.trim(),
        device_id: form.device_id.trim().toUpperCase(),
        mode: form.mode,
        active: form.active,
        notes: form.notes,
      }
      if (device) {
        await irrigation.devices.update(device.id, payload)
        toast.success('Device updated.')
        onSaved(null)
      } else {
        const created = await irrigation.devices.create(payload)
        toast.success('Device registered.')
        onSaved(created)
      }
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={device ? `Edit ${device.name}` : 'Register a sensor device'} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Device name" htmlFor="dev-name" error={errors.name} required>
            <TextInput id="dev-name" maxLength={100} value={form.name} onChange={update('name')} error={errors.name} placeholder="North block moisture node" required />
          </Field>
          <Field label="Device ID" htmlFor="dev-id" error={errors.device_id} required hint="Exactly what the hardware sends, e.g. AGR-001.">
            <TextInput
              id="dev-id"
              maxLength={40}
              value={form.device_id}
              onChange={(event) => setForm((f) => ({ ...f, device_id: event.target.value.toUpperCase() }))}
              error={errors.device_id}
              placeholder="AGR-001"
              required
              disabled={Boolean(device)}
            />
          </Field>
        </div>
        <Field label="Farm" htmlFor="dev-farm" error={errors.farm} required>
          <Select
            id="dev-farm"
            value={form.farm}
            onChange={update('farm')}
            error={errors.farm}
            placeholder="Choose a farm"
            options={farmOptions.map((farm) => ({ value: String(farm.id), label: farm.name }))}
          />
        </Field>
        <Field
          label="Mode"
          htmlFor="dev-mode"
          error={errors.mode}
          hint="Simulated readings are stored and labelled as simulated — they are never presented as hardware data."
        >
          <Select id="dev-mode" value={form.mode} onChange={update('mode')} options={DEVICE_MODES} />
        </Field>
        <Field label="Notes" htmlFor="dev-notes" error={errors.notes} hint="Install location, firmware version, battery expectations…">
          <TextArea id="dev-notes" rows={2} value={form.notes} onChange={update('notes')} />
        </Field>
        <Checkbox
          id="dev-active"
          label="Device is active — telemetry from it is accepted"
          checked={form.active}
          onChange={(event) => setForm((f) => ({ ...f, active: event.target.checked }))}
        />
        {device ? (
          <p className="text-xs text-forest-500">
            The device key is not shown here. Use ‘Rotate key’ on the device row if the key is lost or compromised.
          </p>
        ) : (
          <p className="text-xs text-forest-500">
            A device key is generated on registration and shown exactly once. It is stored only as a hash — copy it
            into the hardware before closing the next dialog.
          </p>
        )}
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy}>{device ? 'Save changes' : 'Register device'}</Button>
        </div>
      </form>
    </Modal>
  )
}

function ApiKeyModal({ open, payload, onClose }) {
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    setCopied(false)
  }, [open, payload])

  async function copyKey() {
    if (!payload?.api_key) return
    try {
      await navigator.clipboard.writeText(payload.api_key)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  return (
    <Modal
      open={open && Boolean(payload)}
      onClose={onClose}
      title="Device key — shown once"
      size="md"
      footer={<Button onClick={onClose}>I have copied this key</Button>}
    >
      {payload ? (
        <div className="space-y-4">
          <div className="rounded-lg border border-harvest-300 bg-harvest-50 px-3 py-2 text-sm text-forest-800">
            {payload.api_key_notice || 'Copy this key now. It cannot be shown again; rotate it if it is lost.'}
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">
              Device {payload.device_id || ''}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <code className="min-w-0 flex-1 break-all rounded-lg bg-forest-950 px-3 py-2 text-xs text-cream-100">
                {payload.api_key}
              </code>
              <Button variant="secondary" icon={copied ? Check : Copy} onClick={copyKey}>
                {copied ? 'Copied' : 'Copy'}
              </Button>
            </div>
          </div>
          <p className="text-xs text-forest-500">
            Send it as the <code>X-Device-Key</code> header on <code>POST /api/v1/irrigation/telemetry/</code> together
            with the device id. Losing the key does not expose readings: rotate it and update the hardware.
          </p>
        </div>
      ) : null}
    </Modal>
  )
}

function DeviceReadingsModal({ device, onClose }) {
  const res = useApi(() => irrigation.deviceReadings(device.id), [device?.id], { skip: !device })
  const rows = res.data?.results ?? []

  return (
    <Modal
      open={Boolean(device)}
      onClose={onClose}
      title={device ? `Readings — ${device.name}` : 'Readings'}
      size="lg"
    >
      <p className="mb-3 text-xs text-forest-500">
        Newest first, up to 100 readings. Mode: <strong>{device?.mode === 'simulated' ? 'simulated / test device' : 'real hardware'}</strong>.
        Readings keep the source label they were stored with, so simulated data is never presented as measured.
      </p>
      {res.loading ? (
        <Loading label="Loading readings…" />
      ) : res.error ? (
        <ErrorState error={res.error} onRetry={res.reload} />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={Cpu}
          title="No readings yet"
          message="Once the device posts to the telemetry endpoint with its key, readings appear here."
        />
      ) : (
        <div className="max-h-[60vh] overflow-auto">
          <Table
            columns={[
              { key: 'recorded_at', header: 'Recorded', render: (row) => dateTime(row.recorded_at) },
              {
                key: 'soil_moisture',
                header: 'Soil moisture',
                align: 'right',
                render: (row) => (row.soil_moisture != null ? `${num(row.soil_moisture, 1)}%` : '—'),
              },
              {
                key: 'temperature',
                header: 'Temp',
                align: 'right',
                render: (row) => (row.temperature != null ? `${num(row.temperature, 1)} °C` : '—'),
              },
              {
                key: 'humidity',
                header: 'Humidity',
                align: 'right',
                render: (row) => (row.humidity != null ? `${num(row.humidity, 1)}%` : '—'),
              },
              { key: 'pump_status', header: 'Pump', render: (row) => row.pump_status || '—' },
              {
                key: 'source',
                header: 'Source',
                render: (row) => (
                  <Badge tone={row.source === 'simulated' ? 'warning' : 'neutral'}>{row.source_label || row.source}</Badge>
                ),
              },
            ]}
            rows={rows}
          />
        </div>
      )}
    </Modal>
  )
}

export default function Irrigation() {
  const toast = useToast()
  const [farmFilter, setFarmFilter] = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  const [modal, setModal] = useState({ open: false, schedule: null })
  const [completing, setCompleting] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [deviceModal, setDeviceModal] = useState({ open: false, device: null })
  const [deviceKey, setDeviceKey] = useState(null)
  const [rotating, setRotating] = useState(null)
  const [rotateBusy, setRotateBusy] = useState(false)
  const [readingsDevice, setReadingsDevice] = useState(null)
  const [deletingDevice, setDeletingDevice] = useState(null)
  const [deviceDeleteBusy, setDeviceDeleteBusy] = useState(false)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmOptions = farmsRes.data?.results ?? []
  const devicesRes = useApi(() => irrigation.devices.list({ page_size: 100 }), [])
  const devices = devicesRes.data?.results ?? []

  const listParams = useMemo(
    () => ({ farm: farmFilter || undefined, active: activeFilter || undefined, page_size: 100 }),
    [farmFilter, activeFilter],
  )
  const listRes = useApi(() => irrigation.schedules.list(listParams), [listParams])
  const recRes = useApi(() => irrigation.recommendations({ farm: farmFilter || undefined }), [farmFilter])

  const rows = listRes.data?.results ?? []
  const recommendations = recRes.data?.recommendations ?? []

  const stats = useMemo(() => {
    let due = 0
    let overdue = 0
    for (const s of rows) {
      if (!s.active) continue
      const st = dayStatus(s.next_due_date)
      if (st === 'overdue') overdue += 1
      else if (st === 'today') due += 1
    }
    return { overdue, due }
  }, [rows])

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await irrigation.schedules.remove(deleting.id)
      toast.success('Schedule removed.')
      setDeleting(null)
      listRes.reload()
      recRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  async function confirmRotate() {
    setRotateBusy(true)
    try {
      const data = await irrigation.rotateDeviceKey(rotating.id)
      setDeviceKey(data)
      setRotating(null)
      devicesRes.reload()
      toast.success('Device key rotated — the previous key no longer works.')
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setRotateBusy(false)
    }
  }

  async function confirmDeviceDelete() {
    setDeviceDeleteBusy(true)
    try {
      await irrigation.devices.remove(deletingDevice.id)
      toast.success('Device removed with its stored readings.')
      setDeletingDevice(null)
      devicesRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeviceDeleteBusy(false)
    }
  }

  const dueTone = { overdue: 'danger', today: 'warning', upcoming: 'info' }
  const dueLabel = { overdue: 'overdue', today: 'due today', upcoming: 'upcoming', undated: '—', completed: '—' }

  return (
    <div>
      <PageHeader
        title="Smart Irrigation"
        description="Recurring watering plans per farm, watering logs, and rule-based recommendations that state exactly which inputs they used."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Irrigation' }]}
        actions={
          <>
            <Button variant="secondary" icon={RefreshCw} onClick={() => { listRes.reload(); recRes.reload() }}>
              Refresh
            </Button>
            <Button
              icon={Droplets}
              onClick={() => {
                if (farmOptions.length === 0) {
                  toast.info('Add a farm first — schedules belong to a farm.')
                  return
                }
                setModal({ open: true, schedule: null })
              }}
            >
              New schedule
            </Button>
          </>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard label="Schedules shown" value={listRes.loading ? '…' : rows.length} icon={Droplets} />
        <StatCard label="Due today" value={stats.due} icon={CalendarCheck2} tone="harvest" />
        <StatCard label="Overdue" value={stats.overdue} icon={CalendarCheck2} tone="danger" />
      </div>

      <Card
        title="Recommendations"
        subtitle="Derived from your schedules, farm soil type, crop stage and any cached forecast — the assumptions behind each suggestion are printed in full."
        className="mb-6"
        action={
          <Button variant="secondary" icon={RefreshCw} onClick={recRes.reload}>
            Recompute
          </Button>
        }
      >
        {recRes.loading ? (
          <Loading label="Computing recommendations…" rows={2} />
        ) : recRes.error ? (
          <ErrorState error={recRes.error} onRetry={recRes.reload} />
        ) : recommendations.length === 0 ? (
          <EmptyState
            icon={Droplets}
            title="No recommendations yet"
            message="Recommendations need at least one active irrigation schedule. Create one and the engine will suggest intervals based on soil, crop stage and cached weather."
            action={
              <Button onClick={() => setModal({ open: true, schedule: null })} disabled={farmOptions.length === 0}>
                New schedule
              </Button>
            }
          />
        ) : (
          <ul className="space-y-3">
            {recommendations.map((rec) => (
              <li key={rec.schedule} className="rounded-xl2 border border-forest-100 bg-cream-50 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-semibold text-forest-900">
                    {rec.farm_name}
                    {rec.crop_name ? ` · ${rec.crop_name}` : ''}
                  </p>
                  <Badge tone="success">suggested every ~{rec.frequency_days} days</Badge>
                  {rec.skip_next_irrigation && <Badge tone="warning">consider skipping next</Badge>}
                </div>
                <p className="mt-2 text-sm text-forest-800">{rec.suggestion}</p>
                <p className="mt-2 text-xs text-forest-500">
                  <span className="font-semibold text-forest-600">Assumptions: </span>
                  {rec.assumptions}
                </p>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="Schedules" subtitle="Watering plans you control. The server recomputes the next due date whenever you log a watering.">
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Farm">
            <Select
              value={farmFilter}
              onChange={(e) => setFarmFilter(e.target.value)}
              placeholder="All farms"
              aria-label="Filter by farm"
              options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
            />
          </Field>
          <Field label="Status">
            <Select
              value={activeFilter}
              onChange={(e) => setActiveFilter(e.target.value)}
              placeholder="All"
              aria-label="Filter active schedules"
              options={[
                { value: '1', label: 'Active only' },
                { value: '0', label: 'Inactive only' },
              ]}
            />
          </Field>
        </div>

        {listRes.loading ? (
          <Loading label="Loading schedules…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Droplets}
            title="No irrigation schedules yet"
            message="Create a schedule per farm (how often, which method, next due date) to get interval recommendations and watering reminders."
            action={
              <Button icon={Droplets} onClick={() => setModal({ open: true, schedule: null })} disabled={farmOptions.length === 0}>
                New schedule
              </Button>
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'farm',
                header: 'Farm / crop',
                render: (s) => (
                  <div>
                    <p className="font-semibold text-forest-900">{s.farm_name}</p>
                    <p className="text-xs text-forest-500">
                      {s.crop_name || 'Whole farm'} · every {s.frequency_days} days · {s.method}
                    </p>
                  </div>
                ),
              },
              {
                key: 'next_due_date',
                header: 'Next due',
                render: (s) => (
                  <span className="flex items-center gap-2">
                    {dateOnly(s.next_due_date)}
                    <Badge tone={dueTone[dayStatus(s.next_due_date)] || 'neutral'}>
                      {dueLabel[dayStatus(s.next_due_date)] || dayStatus(s.next_due_date)}
                    </Badge>
                  </span>
                ),
              },
              {
                key: 'events',
                header: 'Waterings logged',
                align: 'right',
                render: (s) => (
                  <span>
                    {s.events?.length ?? 0}
                    {s.events?.[0] ? (
                      <span className="ml-1 text-xs text-forest-500">last {dateOnly(s.events[0].done_date)}</span>
                    ) : null}
                  </span>
                ),
              },
              {
                key: 'active',
                header: 'Status',
                render: (s) => <Badge tone={s.active ? 'success' : 'neutral'}>{s.active ? 'active' : 'paused'}</Badge>,
              },
              {
                key: 'amount',
                header: 'Amount note',
                render: (s) => (s.amount_note ? <span className="text-xs text-forest-600">{s.amount_note}</span> : <span className="text-xs text-forest-400">none recorded — no litres claimed</span>),
              },
              {
                key: 'assumptions',
                header: 'Plan basis',
                render: (s) => (
                  s.assumptions ? (
                    <details>
                      <summary className="cursor-pointer text-xs font-semibold text-forest-600">Assumptions</summary>
                      <p className="mt-1 max-w-md text-xs text-forest-500">{s.assumptions}</p>
                    </details>
                  ) : (
                    <span className="text-xs text-forest-400">Recompute recommendations to see basis</span>
                  )
                ),
              },
            ]}
            rows={rows}
            actions={(s) => (
              <span className="inline-flex gap-1">
                <button type="button" onClick={() => setCompleting(s)} aria-label={`Complete watering for ${s.farm_name}`} className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                  <CalendarCheck2 size={16} />
                </button>
                <button type="button" onClick={() => setModal({ open: true, schedule: s })} aria-label={`Edit schedule ${s.id}`} className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                  <Edit3 size={16} />
                </button>
                <button type="button" onClick={() => setDeleting(s)} aria-label={`Delete schedule ${s.id}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={16} />
                </button>
              </span>
            )}
          />
        )}
      </Card>

      <Card
        title="Sensor devices"
        subtitle="Soil-moisture nodes that post telemetry. Real and simulated modes are stored separately, so test data is never presented as measured."
        className="mt-6"
        action={
          <Button
            icon={Cpu}
            onClick={() => {
              if (farmOptions.length === 0) {
                toast.info('Add a farm first — every device belongs to a farm.')
                return
              }
              setDeviceModal({ open: true, device: null })
            }}
          >
            Register device
          </Button>
        }
      >
        {devicesRes.loading ? (
          <Loading label="Loading devices…" />
        ) : devicesRes.error ? (
          <ErrorState error={devicesRes.error} onRetry={devicesRes.reload} />
        ) : devices.length === 0 ? (
          <EmptyState
            icon={Cpu}
            title="No sensor devices registered"
            message="Register a device to accept soil-moisture, temperature and humidity readings. The device posts to a key-protected endpoint; no pump command is ever accepted."
            action={
              <Button icon={Cpu} onClick={() => setDeviceModal({ open: true, device: null })} disabled={farmOptions.length === 0}>
                Register your first device
              </Button>
            }
          />
        ) : (
          <>
            <Table
              columns={[
                {
                  key: 'name',
                  header: 'Device',
                  render: (device) => (
                    <div>
                      <p className="font-semibold text-forest-900">{device.name}</p>
                      <p className="text-xs text-forest-500">{device.device_id} · {device.farm_name}</p>
                    </div>
                  ),
                },
                {
                  key: 'mode',
                  header: 'Mode',
                  render: (device) => (
                    <Badge tone={device.mode === 'simulated' ? 'warning' : 'success'}>
                      {device.mode === 'simulated' ? 'Simulated' : 'Real hardware'}
                    </Badge>
                  ),
                },
                {
                  key: 'latest_reading',
                  header: 'Latest reading',
                  render: (device) =>
                    device.latest_reading ? (
                      <div>
                        <p className="text-sm text-forest-800">
                          {device.latest_reading.soil_moisture != null
                            ? `${num(device.latest_reading.soil_moisture, 1)}% soil moisture`
                            : 'No moisture value'}
                        </p>
                        <p className="text-xs text-forest-500">{dateTime(device.latest_reading.recorded_at)}</p>
                      </div>
                    ) : (
                      <span className="text-xs text-forest-400">No readings yet</span>
                    ),
                },
                { key: 'reading_count', header: 'Readings', align: 'right', render: (device) => num(device.reading_count, 0) },
                {
                  key: 'last_seen_at',
                  header: 'Last seen',
                  render: (device) => (device.last_seen_at ? dateTime(device.last_seen_at) : 'Never'),
                },
                {
                  key: 'active',
                  header: 'Status',
                  render: (device) => (
                    <Badge tone={device.active ? 'success' : 'neutral'}>{device.active ? 'Active' : 'Paused'}</Badge>
                  ),
                },
              ]}
              rows={devices}
              actions={(device) => (
                <span className="inline-flex gap-1">
                  <button
                    type="button"
                    onClick={() => setReadingsDevice(device)}
                    aria-label={`View readings for ${device.name}`}
                    className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700"
                  >
                    <Eye size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setRotating(device)}
                    aria-label={`Rotate key for ${device.name}`}
                    className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700"
                  >
                    <KeyRound size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeviceModal({ open: true, device })}
                    aria-label={`Edit ${device.name}`}
                    className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700"
                  >
                    <Edit3 size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeletingDevice(device)}
                    aria-label={`Remove ${device.name}`}
                    className="rounded-lg p-2 text-red-500 hover:bg-red-50"
                  >
                    <Trash2 size={16} />
                  </button>
                </span>
              )}
            />

            <details className="mt-4 rounded-xl2 border border-forest-100 bg-cream-50 p-3">
              <summary className="cursor-pointer text-sm font-semibold text-forest-700">
                Telemetry endpoint &amp; key handling
              </summary>
              <div className="mt-3 space-y-2 text-xs text-forest-600">
                <p>
                  Devices post measurements — never pump commands — to{' '}
                  <code className="rounded bg-forest-100 px-1">POST /api/v1/irrigation/telemetry/</code>.
                  Authentication is the device id plus its key in an <code className="rounded bg-forest-100 px-1">X-Device-Key</code> header;
                  no user login is involved.
                </p>
                <pre className="overflow-x-auto rounded-lg bg-forest-950 p-3 text-[11px] leading-relaxed text-cream-100">
{`curl -X POST /api/v1/irrigation/telemetry/ \\
  -H "Content-Type: application/json" \\
  -H "X-Device-Key: <key shown once at registration>" \\
  -d '{"device_id":"AGR-001","soil_moisture":42.5,
       "temperature":28.1,"humidity":64.0,
       "pump_status":"off"}'`}
                </pre>
                <p>
                  Keys are stored only as hashes. A wrong key and an unknown device both return the same 401 sentence, so the
                  endpoint cannot be used to discover valid device ids. Rotate a key immediately if it is lost or shared.
                </p>
              </div>
            </details>
          </>
        )}
      </Card>

      <ScheduleFormModal
        open={modal.open}
        schedule={modal.schedule}
        farmOptions={farmOptions}
        onClose={() => setModal({ open: false, schedule: null })}
        onSaved={() => {
          setModal({ open: false, schedule: null })
          listRes.reload()
          recRes.reload()
        }}
      />

      <CompleteWateringModal
        open={Boolean(completing)}
        schedule={completing}
        onClose={() => setCompleting(null)}
        onDone={() => {
          setCompleting(null)
          listRes.reload()
          recRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title="Delete this schedule?"
        message={`The irrigation plan for ${deleting?.farm_name || 'this farm'} and its logged waterings (${num(deleting?.events?.length ?? 0, 0)} entries) will be removed. This cannot be undone.`}
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />

      <DeviceFormModal
        open={deviceModal.open}
        device={deviceModal.device}
        farmOptions={farmOptions}
        onClose={() => setDeviceModal({ open: false, device: null })}
        onSaved={(created) => {
          setDeviceModal({ open: false, device: null })
          devicesRes.reload()
          if (created?.api_key) setDeviceKey(created)
        }}
      />

      <ApiKeyModal
        open={Boolean(deviceKey)}
        payload={deviceKey}
        onClose={() => setDeviceKey(null)}
      />

      <DeviceReadingsModal device={readingsDevice} onClose={() => setReadingsDevice(null)} />

      <ConfirmDialog
        open={Boolean(rotating)}
        title={`Rotate the key for ${rotating?.name || 'this device'}?`}
        message="The current key stops working immediately. Update the hardware with the next key shown; telemetry sent with the old key is rejected."
        confirmLabel="Rotate key"
        loading={rotateBusy}
        onConfirm={confirmRotate}
        onCancel={() => setRotating(null)}
      />

      <ConfirmDialog
        open={Boolean(deletingDevice)}
        title={`Remove ${deletingDevice?.name || 'this device'}?`}
        message="The device registration and every reading stored for it are deleted. The hardware keeps working but its data leaves AgriSathi. This cannot be undone."
        confirmLabel="Remove device"
        loading={deviceDeleteBusy}
        onConfirm={confirmDeviceDelete}
        onCancel={() => setDeletingDevice(null)}
      />
    </div>
  )
}
