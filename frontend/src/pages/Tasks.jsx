import { useEffect, useMemo, useState } from 'react'
import { AlertCircle, CalendarClock, CheckCircle2, Edit3, Plus, Trash2 } from 'lucide-react'
import { crops, farms, tasks } from '../services'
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
import { PRIORITIES, TASK_STATUSES, TASK_TYPES } from '../utils/constants'
import { dateOnly, errorMessage, fieldErrors, toDateInputValue } from '../utils/format'

const PRIORITY_TONES = { high: 'danger', medium: 'warning', low: 'neutral' }

const STATUS_FILTERS = [
  { value: '', label: 'All open + done' },
  { value: 'upcoming', label: 'Upcoming' },
  { value: 'overdue', label: 'Overdue' },
  { value: 'completed', label: 'Completed' },
]

const EMPTY_FORM = {
  title: '',
  farm: '',
  crop: '',
  task_type: 'other',
  due_date: '',
  priority: 'medium',
  status: 'pending',
  description: '',
  notes: '',
}

function TaskFormModal({ open, task, farmOptions, onClose, onSaved }) {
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
      task
        ? {
            title: task.title ?? '',
            farm: task.farm != null ? String(task.farm) : '',
            crop: task.crop != null ? String(task.crop) : '',
            task_type: task.task_type ?? 'other',
            due_date: toDateInputValue(task.due_date),
            priority: task.priority ?? 'medium',
            status: task.status ?? 'pending',
            description: task.description ?? '',
            notes: task.notes ?? '',
          }
        : { ...EMPTY_FORM, due_date: toDateInputValue(new Date()) },
    )
  }, [open, task])

  // Keep the crop select honest: a crop must belong to the selected farm.
  useEffect(() => {
    if (form.crop && cropRes.data && !cropOptions.some((c) => String(c.id) === form.crop)) {
      setForm((f) => ({ ...f, crop: '' }))
    }
  }, [cropRes.data, cropOptions, form.crop])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  const formInvalid = !form.title.trim() || !form.due_date

  async function submit(event) {
    event.preventDefault()
    if (formInvalid) return
    setBusy(true)
    setError(null)
    try {
      const payload = { ...form }
      if (payload.farm === '') delete payload.farm
      else payload.farm = Number(payload.farm)
      if (payload.crop === '') delete payload.crop
      else payload.crop = Number(payload.crop)
      if (task) await tasks.update(task.id, payload)
      else await tasks.create(payload)
      toast.success(task ? 'Task updated.' : 'Task added.')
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
    <Modal open={open} onClose={onClose} title={task ? 'Edit task' : 'Add task'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Title" htmlFor="title" error={errors.title} required className="sm:col-span-2">
          <TextInput id="title" value={form.title} onChange={update('title')} error={errors.title} required placeholder="e.g. Spray neem oil on tomato plot" />
        </Field>
        <Field label="Farm (optional)" htmlFor="farm" error={errors.farm}>
          <Select
            id="farm"
            value={form.farm}
            onChange={update('farm')}
            error={errors.farm}
            placeholder="No farm"
            options={(farmOptions || []).map((f) => ({ value: String(f.id), label: f.name }))}
          />
        </Field>
        <Field label="Crop (optional)" htmlFor="crop" error={errors.crop} hint="Only crops on the selected farm are offered.">
          <Select
            id="crop"
            value={form.crop}
            onChange={update('crop')}
            error={errors.crop}
            placeholder={form.farm ? 'No crop' : 'Pick a farm first'}
            disabled={!form.farm}
            options={cropOptions.map((c) => ({ value: String(c.id), label: `${c.crop_name}${c.variety ? ` (${c.variety})` : ''}` }))}
          />
        </Field>
        <Field label="Task type" htmlFor="task_type" error={errors.task_type}>
          <Select id="task_type" value={form.task_type} options={TASK_TYPES} onChange={update('task_type')} />
        </Field>
        <Field label="Due date" htmlFor="due_date" error={errors.due_date} required>
          <TextInput id="due_date" type="date" value={form.due_date} onChange={update('due_date')} error={errors.due_date} required />
        </Field>
        <Field label="Priority" htmlFor="priority" error={errors.priority}>
          <Select id="priority" value={form.priority} options={PRIORITIES} onChange={update('priority')} />
        </Field>
        <Field label="Status" htmlFor="status" error={errors.status}>
          <Select id="status" value={form.status} options={TASK_STATUSES} onChange={update('status')} />
        </Field>
        <Field label="Description" htmlFor="description" error={errors.description} className="sm:col-span-2">
          <TextArea id="description" rows={2} value={form.description} onChange={update('description')} />
        </Field>
        <Field label="Notes" htmlFor="notes" error={errors.notes} className="sm:col-span-2">
          <TextArea id="notes" rows={2} value={form.notes} onChange={update('notes')} />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy} disabled={formInvalid}>
            {task ? 'Save changes' : 'Add task'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Tasks() {
  const toast = useToast()
  const [query, setQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [farmFilter, setFarmFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [modal, setModal] = useState({ open: false, task: null })
  const [completingId, setCompletingId] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const farmOptions = farmsRes.data?.results ?? []

  const dashRes = useApi(() => tasks.dashboard(), [])

  const params = useMemo(
    () => ({
      status: statusFilter || undefined,
      farm: farmFilter || undefined,
      task_type: typeFilter || undefined,
      search: query || undefined,
      page_size: 100,
    }),
    [statusFilter, farmFilter, typeFilter, query],
  )
  const listRes = useApi(() => tasks.list(params), [params])
  const rows = listRes.data?.results ?? []

  async function completeTask(task) {
    setCompletingId(task.id)
    try {
      await tasks.action(task.id, 'complete')
      toast.success(`“${task.title}” marked completed.`)
      listRes.reload()
      dashRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setCompletingId(null)
    }
  }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await tasks.remove(deleting.id)
      toast.success('Task deleted.')
      setDeleting(null)
      listRes.reload()
      dashRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  const dash = dashRes.data

  return (
    <div>
      <PageHeader
        title="Tasks & Calendar"
        description="Your farm work queue: sowing, irrigation, spraying, harvesting and anything else you need to remember."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Tasks' }]}
        actions={<Button icon={Plus} onClick={() => setModal({ open: true, task: null })}>Add task</Button>}
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Overdue"
          value={dash ? dash.overdue.length : '—'}
          hint={dash && dash.overdue.length > 0 ? 'Needs attention first' : undefined}
          icon={AlertCircle}
          tone="danger"
        />
        <StatCard label="Due next 7 days" value={dash ? dash.upcoming.length : '—'} icon={CalendarClock} />
        <StatCard label="Due today" value={dash ? dash.due_today_count : '—'} icon={CalendarClock} tone="harvest" />
        <StatCard label="Completed this week" value={dash ? dash.completed_this_week.length : '—'} icon={CheckCircle2} tone="earth" />
      </div>

      <Card
        title="Task list"
        action={<SearchBox value={query} onChange={setQuery} placeholder="Search title…" className="w-56" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Status">
            <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} options={STATUS_FILTERS} aria-label="Filter by status" />
          </Field>
          <Field label="Farm">
            <Select
              value={farmFilter}
              onChange={(e) => setFarmFilter(e.target.value)}
              placeholder="All farms"
              aria-label="Filter by farm"
              options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
            />
          </Field>
          <Field label="Type">
            <Select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} placeholder="All types" aria-label="Filter by task type" options={TASK_TYPES} />
          </Field>
        </div>

        {listRes.loading ? (
          <Loading label="Loading tasks…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={CalendarClock}
            title="No tasks match"
            message={
              statusFilter || farmFilter || typeFilter || query
                ? 'Try clearing the filters above — this view only shows tasks matching them.'
                : 'Add your first task (e.g. "Sow groundnut in Plot 2") to keep every farm activity on the calendar.'
            }
            action={<Button icon={Plus} onClick={() => setModal({ open: true, task: null })}>Add task</Button>}
          />
        ) : (
          <Table
            columns={[
              {
                key: 'title',
                header: 'Task',
                render: (t) => (
                  <div>
                    <p className="font-semibold text-forest-900">{t.title}</p>
                    <p className="text-xs text-forest-500">
                      {t.farm_name || 'No farm'} · {t.task_type_display}
                    </p>
                  </div>
                ),
              },
              {
                key: 'due_date',
                header: 'Due',
                render: (t) => (
                  <span className="inline-flex items-center gap-2">
                    {dateOnly(t.due_date)}
                    {t.is_overdue && <Badge tone="danger">overdue</Badge>}
                  </span>
                ),
              },
              {
                key: 'priority',
                header: 'Priority',
                render: (t) => <Badge tone={PRIORITY_TONES[t.priority] || 'neutral'}>{t.priority}</Badge>,
              },
              { key: 'status', header: 'Status', render: (t) => <StatusBadge status={t.status} /> },
            ]}
            rows={rows}
            actions={(t) => (
              <span className="inline-flex gap-1">
                {t.status !== 'completed' && (
                  <button
                    type="button"
                    onClick={() => completeTask(t)}
                    disabled={completingId === t.id}
                    aria-label={`Complete task: ${t.title}`}
                    title="Mark completed"
                    className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700 disabled:opacity-50"
                  >
                    <CheckCircle2 size={16} />
                  </button>
                )}
                <button type="button" onClick={() => setModal({ open: true, task: t })} aria-label={`Edit ${t.title}`} className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                  <Edit3 size={16} />
                </button>
                <button type="button" onClick={() => setDeleting(t)} aria-label={`Delete ${t.title}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={16} />
                </button>
              </span>
            )}
          />
        )}
      </Card>

      <TaskFormModal
        open={modal.open}
        task={modal.task}
        farmOptions={farmOptions}
        onClose={() => setModal({ open: false, task: null })}
        onSaved={() => {
          setModal({ open: false, task: null })
          listRes.reload()
          dashRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete “${deleting?.title || 'task'}”?`}
        message="The task will be removed from your calendar. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
