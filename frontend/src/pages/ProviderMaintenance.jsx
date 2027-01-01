import { useEffect, useMemo, useState } from 'react'
import { CalendarClock, ClipboardList, Edit3, IndianRupee, Plus, Trash2, Wrench } from 'lucide-react'
import { equipment, maintenanceRecords } from '../services'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../context/AuthContext'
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
  LinkButton,
  Loading,
  Modal,
  PageHeader,
  Select,
  StatCard,
  Table,
  TextArea,
  TextInput,
} from '../components/ui'
import { dateOnly, errorMessage, fieldErrors, money, num, toDateInputValue } from '../utils/format'

function todayInput() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}

function emptyForm(machines) {
  return {
    equipment: machines[0] ? String(machines[0].id) : '',
    performed_on: todayInput(),
    description: '',
    cost: '',
    completed: true,
  }
}

function MaintenanceFormModal({ open, record, machines, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(() => emptyForm(machines))
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm(
      record
        ? {
            equipment: record.equipment != null ? String(record.equipment) : '',
            performed_on: toDateInputValue(record.performed_on),
            description: record.description ?? '',
            cost: record.cost != null ? String(record.cost) : '',
            completed: Boolean(record.completed),
          }
        : emptyForm(machines),
    )
  }, [open, record, machines])

  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.equipment) client.equipment = 'Choose the machine this work belongs to.'
    if (!form.performed_on) client.performed_on = 'Pick the date the work happened or is planned.'
    if ((form.description || '').trim().length < 4) client.description = 'Describe the work in a few words.'
    const cost = form.cost === '' ? null : Number(form.cost)
    if (cost !== null && (Number.isNaN(cost) || cost < 0)) client.cost = 'Cost cannot be negative.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        equipment: Number(form.equipment),
        performed_on: form.performed_on,
        description: form.description.trim(),
        cost,
        completed: form.completed,
      }
      if (record) await maintenanceRecords.update(record.id, payload)
      else await maintenanceRecords.create(payload)
      toast.success(record ? 'Maintenance entry updated.' : 'Maintenance entry added to the machine history.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={record ? 'Edit maintenance entry' : 'Log maintenance work'}
      size="md"
    >
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Machine" htmlFor="mt-equipment" error={errors.equipment} required>
          <Select
            id="mt-equipment"
            value={form.equipment}
            onChange={(event) => setForm((f) => ({ ...f, equipment: event.target.value }))}
            error={errors.equipment}
            placeholder="Choose a machine"
            options={machines.map((machine) => ({ value: String(machine.id), label: machine.name }))}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Date" htmlFor="mt-date" error={errors.performed_on} required hint="The day the service happened, or is planned for.">
            <TextInput
              id="mt-date"
              type="date"
              value={form.performed_on}
              onChange={(event) => setForm((f) => ({ ...f, performed_on: event.target.value }))}
              error={errors.performed_on}
              required
            />
          </Field>
          <Field label="Cost (₹)" htmlFor="mt-cost" error={errors.cost} hint="Optional — parts and labour.">
            <TextInput
              id="mt-cost"
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              value={form.cost}
              onChange={(event) => setForm((f) => ({ ...f, cost: event.target.value }))}
              error={errors.cost}
            />
          </Field>
        </div>
        <Field label="Work description" htmlFor="mt-description" error={errors.description} required>
          <TextArea
            id="mt-description"
            rows={3}
            maxLength={2000}
            value={form.description}
            onChange={(event) => setForm((f) => ({ ...f, description: event.target.value }))}
            error={errors.description}
            placeholder="Replaced hydraulic hose, serviced engine, changed blades…"
          />
        </Field>
        <Checkbox
          id="mt-completed"
          label="Work is completed"
          checked={form.completed}
          onChange={(event) => setForm((f) => ({ ...f, completed: event.target.checked }))}
        />
        <p className="text-xs text-forest-500">
          The latest entry date is shown on your machine card as its last service, helping renters judge condition.
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            {record ? 'Save changes' : 'Add entry'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function ProviderMaintenance() {
  const toast = useToast()
  const { user } = useAuth()
  const [modal, setModal] = useState({ open: false, record: null })
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const equipmentRes = useApi(() => equipment.list({ page_size: 100 }), [])
  const listRes = useApi(() => maintenanceRecords.list({ page_size: 100 }), [])
  const summaryRes = useApi(() => maintenanceRecords.summary(), [])

  const machines = useMemo(
    () => (equipmentRes.data?.results ?? []).filter((machine) => user && machine.owner_id === user.id),
    [equipmentRes.data, user],
  )
  const rows = listRes.data?.results ?? []
  const summary = summaryRes.data ?? { count: 0, completed: 0, planned: 0, total_cost: 0 }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await maintenanceRecords.remove(deleting.id)
      toast.success('Maintenance entry deleted.')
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
        title="Maintenance Log"
        description="Service history for your machines. Renters see the latest service date as a signal of condition."
        breadcrumbs={[{ label: 'Provider Dashboard', to: '/provider' }, { label: 'Maintenance Log' }]}
        actions={
          <>
            <LinkButton to="/provider/reviews" variant="secondary" icon={ClipboardList}>
              Rental reviews
            </LinkButton>
            <Button
              icon={Plus}
              onClick={() => setModal({ open: true, record: null })}
              disabled={machines.length === 0}
            >
              Log maintenance
            </Button>
          </>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Service entries" value={summaryRes.loading ? '…' : num(summary.count, 0)} icon={ClipboardList} />
        <StatCard label="Completed" value={summaryRes.loading ? '…' : num(summary.completed, 0)} icon={Wrench} />
        <StatCard label="Planned" value={summaryRes.loading ? '…' : num(summary.planned, 0)} icon={CalendarClock} tone="harvest" />
        <StatCard
          label="Recorded spend"
          value={summaryRes.loading ? '…' : money(summary.total_cost, { compact: true })}
          icon={IndianRupee}
          tone="earth"
        />
      </div>

      <Card
        title="Service history"
        subtitle="Only your own machines appear here. Each entry can be corrected or deleted."
      >
        {equipmentRes.loading || listRes.loading ? (
          <Loading label="Loading maintenance records…" />
        ) : equipmentRes.error || listRes.error ? (
          <ErrorState error={equipmentRes.error || listRes.error} onRetry={() => { equipmentRes.reload(); listRes.reload() }} />
        ) : machines.length === 0 ? (
          <EmptyState
            icon={Wrench}
            title="No machines registered yet"
            message="Add a machine to your rental catalogue before keeping a service history for it."
            action={<LinkButton to="/equipment">Manage my machinery</LinkButton>}
          />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={ClipboardList}
            title="No maintenance logged yet"
            message="Record services, repairs and planned work. The newest date becomes the machine's last-service signal."
            action={<Button icon={Plus} onClick={() => setModal({ open: true, record: null })}>Log the first entry</Button>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'equipment_name',
                header: 'Machine',
                render: (row) => <span className="font-semibold text-forest-900">{row.equipment_name}</span>,
              },
              { key: 'performed_on', header: 'Date', render: (row) => dateOnly(row.performed_on) },
              {
                key: 'description',
                header: 'Work',
                render: (row) => (
                  <span className="line-clamp-2 max-w-md text-sm text-forest-600">{row.description}</span>
                ),
              },
              { key: 'cost', header: 'Cost', align: 'right', render: (row) => money(row.cost) },
              {
                key: 'completed',
                header: 'Status',
                render: (row) => (
                  <Badge tone={row.completed ? 'success' : 'warning'}>
                    {row.completed ? 'Completed' : 'Planned'}
                  </Badge>
                ),
              },
            ]}
            rows={rows}
            actions={(row) => (
              <span className="inline-flex gap-1">
                <button
                  type="button"
                  onClick={() => setModal({ open: true, record: row })}
                  aria-label={`Edit maintenance entry for ${row.equipment_name}`}
                  className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700"
                >
                  <Edit3 size={16} />
                </button>
                <button
                  type="button"
                  onClick={() => setDeleting(row)}
                  aria-label={`Delete maintenance entry for ${row.equipment_name}`}
                  className="rounded-lg p-2 text-red-500 hover:bg-red-50"
                >
                  <Trash2 size={16} />
                </button>
              </span>
            )}
          />
        )}
      </Card>

      <MaintenanceFormModal
        open={modal.open}
        record={modal.record}
        machines={machines}
        onClose={() => setModal({ open: false, record: null })}
        onSaved={() => {
          setModal({ open: false, record: null })
          listRes.reload()
          summaryRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete the ${deleting?.equipment_name || 'machine'} service entry?`}
        message="The entry is removed from the machine history permanently. The rental record itself is not affected."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
