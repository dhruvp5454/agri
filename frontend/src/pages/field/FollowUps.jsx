import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  Ban,
  CheckCircle2,
  ListChecks,
  Pencil,
  PlayCircle,
  Plus,
  Search,
} from 'lucide-react'
import { followUps, observations } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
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
} from '../../components/ui'
import { dateOnly, dayStatus, errorMessage, fieldErrors, toDateInputValue } from '../../utils/format'

const TASK_STATUSES = [
  { value: 'open', label: 'Open' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'done', label: 'Done' },
  { value: 'cancelled', label: 'Cancelled' },
]

const OVERDUE_OPTIONS = [
  { value: '1', label: 'Overdue only' },
  { value: '0', label: 'Not overdue' },
]

const TODAY = new Date().toISOString().slice(0, 10)

const EMPTY_FORM = {
  title: '',
  description: '',
  farmer: '',
  farm: '',
  observation: '',
  assigned_to: '',
  due_date: '',
}

function TaskFormModal({ open, item, seed, observationOptions, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm(
      item
        ? {
            title: item.title ?? '',
            description: item.description ?? '',
            farmer: item.farmer != null ? String(item.farmer) : '',
            farm: item.farm != null ? String(item.farm) : '',
            observation: item.observation != null ? String(item.observation) : '',
            assigned_to: item.assigned_to != null ? String(item.assigned_to) : '',
            due_date: toDateInputValue(item.due_date),
          }
        : {
            ...EMPTY_FORM,
            observation: seed?.observation ? String(seed.observation) : '',
            farmer: seed?.farmer != null ? String(seed.farmer) : '',
            farm: seed?.farm != null ? String(seed.farm) : '',
            title: seed?.title ?? '',
          },
    )
  }, [open, item, seed])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.title.trim()) client.title = 'Say what has to be done.'
    if (!form.farmer.trim()) client.farmer = 'The farmer’s account id is required.'
    if (!form.due_date) client.due_date = 'Pick the date it is due by.'
    if (!item && form.due_date && form.due_date < TODAY) client.due_date = 'A new task cannot be due in the past.'
    ;['farmer', 'farm', 'observation', 'assigned_to'].forEach((key) => {
      if (form[key] && !/^\d+$/.test(String(form[key]).trim())) client[key] = 'Ids are whole numbers.'
    })
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        title: form.title.trim(),
        description: form.description,
        due_date: form.due_date,
      }
      // farmer / observation are create-only; a PATCH moves the task, not its identity.
      if (!item) {
        payload.farmer = Number(form.farmer)
        if (String(form.farm).trim()) payload.farm = Number(form.farm)
        if (String(form.observation).trim()) payload.observation = Number(form.observation)
        if (String(form.assigned_to).trim()) payload.assigned_to = Number(form.assigned_to)
      }
      if (item) await followUps.update(item.id, payload)
      else await followUps.create(payload)
      toast.success(item ? 'Task updated.' : 'Follow-up task created and both parties notified.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={item ? `Change task #${item.id}` : 'New follow-up task'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Task" htmlFor="ft-title" error={errors.title} required className="sm:col-span-2" hint="One line — e.g. “Re-check bollworm damage in block B”.">
          <TextInput id="ft-title" value={form.title} onChange={update('title')} error={errors.title} />
        </Field>
        <Field label="Detail (optional)" htmlFor="ft-desc" error={errors.description} className="sm:col-span-2">
          <TextArea id="ft-desc" rows={3} value={form.description} onChange={update('description')} error={errors.description} />
        </Field>
        {item ? (
          <p className="sm:col-span-2 rounded-lg border border-cream-300 bg-cream-50 px-3 py-2 text-xs text-forest-600">
            The farmer, the farm, the linked observation and the assignee are fixed once the task
            exists — only the title, detail and due date can be changed here.
          </p>
        ) : (
          <>
            <Field
              label="Farmer account id"
              htmlFor="ft-farmer"
              error={errors.farmer}
              required
              hint="Numeric id of the farmer this task is for. AgriSathi has no people-search endpoint, so it comes from their profile page or Django admin."
            >
              <TextInput id="ft-farmer" inputMode="numeric" value={form.farmer} onChange={update('farmer')} error={errors.farmer} placeholder="e.g. 42" />
            </Field>
            <Field label="Due date" htmlFor="ft-due" error={errors.due_date} required hint="Today or later. A past date makes the task overdue.">
              <TextInput id="ft-due" type="date" min={TODAY} value={form.due_date} onChange={update('due_date')} error={errors.due_date} />
            </Field>
            <Field label="Assign to account id (optional)" htmlFor="ft-assignee" error={errors.assigned_to} hint="Blank means the task is yours; Django sets the assignee to the creating officer.">
              <TextInput id="ft-assignee" inputMode="numeric" value={form.assigned_to} onChange={update('assigned_to')} error={errors.assigned_to} />
            </Field>
            <Field label="Farm id (optional)" htmlFor="ft-farm" error={errors.farm} hint="It must belong to that farmer — the server refuses another person’s farm.">
              <TextInput id="ft-farm" inputMode="numeric" value={form.farm} onChange={update('farm')} error={errors.farm} />
            </Field>
            <Field
              label="Linked observation (optional)"
              htmlFor="ft-observation"
              error={errors.observation}
              className="sm:col-span-2"
              hint="Pick the field finding this task came from so the two stay connected."
            >
              <Select
                id="ft-observation"
                value={form.observation}
                placeholder="Not linked to an observation"
                options={observationOptions.map((o) => ({
                  value: String(o.id),
                  label: `#${o.id} · ${o.crop} · ${o.observation_type_display} · ${o.severity_display} · ${o.farm_name}`,
                }))}
                onChange={update('observation')}
              />
            </Field>
          </>
        )}
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy} icon={item ? Pencil : Plus}>
            {item ? 'Save changes' : 'Create task'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function CancelModal({ task, onClose, onDone }) {
  const toast = useToast()
  const [note, setNote] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setNote('')
    setError(null)
  }, [task?.id])

  if (!task) return null
  const errors = fieldErrors(error)

  async function submit(event) {
    event.preventDefault()
    if (!note.trim()) {
      setError({ friendly: { errors: { note: ['The farmer is told why the task was dropped — write the reason.'] } } })
      return
    }
    setBusy(true)
    setError(null)
    try {
      // followUps.cancel(id) in services/index.js sends no body, so the note goes
      // through the resource’s generic action(), which posts to the same route.
      await followUps.action(task.id, 'cancel', { note: note.trim() })
      toast.success('Task cancelled and the farmer notified.')
      onDone()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open onClose={onClose} title={`Cancel “${task.title}”?`} size="sm">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <p className="text-sm text-forest-600">
          Due {dateOnly(task.due_date)} for {task.farmer_name}. A cancelled task stays in the record
          with this note attached; it cannot be reopened.
        </p>
        <Field label="Reason" htmlFor="ft-cancel-note" error={errors.note} required>
          <TextArea id="ft-cancel-note" rows={3} value={note} onChange={(e) => setNote(e.target.value)} error={errors.note} autoFocus />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Keep the task
          </Button>
          <Button type="submit" variant="danger" loading={busy} icon={Ban}>
            Cancel task
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function FieldFollowUps() {
  const toast = useToast()
  const { hasWorkspace } = useAuth()
  const [params, setParams] = useSearchParams()

  const isOfficer = hasWorkspace('field_officer')
  const isAdmin = hasWorkspace('admin')
  const canManageWorkspace = isOfficer || isAdmin

  const [status, setStatus] = useState('')
  const [overdue, setOverdue] = useState('')
  const [farmFilter, setFarmFilter] = useState('')
  const [modal, setModal] = useState({ open: false, item: null, seed: null })
  const [cancelTarget, setCancelTarget] = useState(null)
  const [busyKey, setBusyKey] = useState(null)
  const [actionError, setActionError] = useState(null)

  const obsRes = useApi(() => observations.list({ page_size: 100 }), [], { skip: !canManageWorkspace })
  const obsRows = useMemo(() => obsRes.data?.results ?? [], [obsRes.data])

  const listRes = useApi(
    () =>
      followUps.list({
        page_size: 100,
        status: status || undefined,
        overdue: overdue || undefined,
        farm: /^\d+$/.test(farmFilter.trim()) ? farmFilter.trim() : undefined,
      }),
    [status, overdue, farmFilter],
  )

  const rows = useMemo(() => listRes.data?.results ?? [], [listRes.data])
  const stats = useMemo(
    () => ({
      shown: rows.length,
      open: rows.filter((t) => t.status === 'open').length,
      running: rows.filter((t) => t.status === 'in_progress').length,
      overdue: rows.filter((t) => t.is_overdue).length,
    }),
    [rows],
  )

  // Arriving from an observation row: open the create form already linked to that finding.
  useEffect(() => {
    if (!canManageWorkspace) return
    const observationId = params.get('observation')
    if (observationId && !modal.open) {
      const obs = obsRows.find((o) => String(o.id) === String(observationId))
      setModal({
        open: true,
        item: null,
        seed: {
          observation: observationId,
          farm: obs?.farm,
          title: obs ? `${obs.severity_display} ${obs.observation_type_display} in ${obs.crop}` : '',
          // The farmer is not seeded: an observation row carries no farmer id, and guessing
          // one would post a task against the wrong account. The officer types it.
          farmer: '',
        },
      })
      setParams({})
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canManageWorkspace, params, obsRows])

  async function perform(task, action) {
    setBusyKey(`${task.id}:${action}`)
    setActionError(null)
    try {
      await followUps[action](task.id)
      toast.success(action === 'start' ? 'Task started.' : 'Task marked done.')
      listRes.reload()
    } catch (err) {
      const friendly = err.friendly || { message: errorMessage(err, `Could not ${action} the task.`) }
      setActionError({ task, error: friendly })
      toast.error(friendly.message)
    } finally {
      setBusyKey(null)
    }
  }

  if (!canManageWorkspace) {
    return (
      <div>
        <PageHeader
          title="Follow-up Tasks"
          description="The action list that comes out of field visits and crop observations."
          breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Field', to: '/field' }, { label: 'Follow-ups' }]}
        />
        <Card title="This list belongs to officers">
          <EmptyState
            icon={ListChecks}
            title="Your account does not hold the Field Officer workspace"
            message="Creating and closing follow-up tasks is officer work. The grant is issued by an administrator, so there is nothing to add from here until that happens."
            action={
              <Link to="/help" className="link">
                Ask support about your workspace
              </Link>
            }
          />
        </Card>
      </div>
    )
  }

  const filtersActive = Boolean(status || overdue || farmFilter)

  return (
    <div>
      <PageHeader
        title="Follow-up Tasks"
        description="Work an officer owes a farmer: re-checks, treatments to verify, inputs to arrange. Overdue means the due date has passed and the task is neither done nor cancelled."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Field', to: '/field' }, { label: 'Follow-ups' }]}
        actions={
          <span className="flex flex-wrap gap-2">
            <Button icon={Plus} onClick={() => setModal({ open: true, item: null, seed: null })}>
              New task
            </Button>
            <Link to="/field/observations" className="btn-secondary">
              Observations
            </Link>
          </span>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Tasks in this list" value={listRes.loading ? '…' : stats.shown} icon={ListChecks} />
        <StatCard label="Not started" value={listRes.loading ? '…' : stats.open} icon={PlayCircle} tone="harvest" />
        <StatCard label="In progress" value={listRes.loading ? '…' : stats.running} icon={Search} />
        <StatCard label="Overdue" value={listRes.loading ? '…' : stats.overdue} icon={AlertCircle} tone="danger" />
      </div>

      <Card
        title="Task list"
        subtitle="Due date first — the follow-ups endpoint fixes the ordering"
        action={
          <Button variant="ghost" onClick={listRes.reload} loading={listRes.loading}>
            Refresh
          </Button>
        }
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <Field label="Status" htmlFor="ft-f-status">
            <Select id="ft-f-status" value={status} placeholder="All statuses" options={TASK_STATUSES} onChange={(e) => setStatus(e.target.value)} />
          </Field>
          <Field label="Overdue" htmlFor="ft-f-overdue" hint="Calculated by the server from the due date.">
            <Select id="ft-f-overdue" value={overdue} placeholder="Any date" options={OVERDUE_OPTIONS} onChange={(e) => setOverdue(e.target.value)} />
          </Field>
          <Field label="Farm id" htmlFor="ft-f-farm">
            <TextInput id="ft-f-farm" inputMode="numeric" value={farmFilter} onChange={(e) => setFarmFilter(e.target.value)} placeholder="e.g. 7" />
          </Field>
        </div>

        {actionError ? (
          <div className="mb-4">
            <ErrorState compact error={actionError.error} onRetry={() => setActionError(null)} />
            <p className="mt-1 text-xs text-forest-500">
              Task #{actionError.task.id}: {actionError.task.title}, due {dateOnly(actionError.task.due_date)} —
              still {actionError.task.status_display} on the server.{' '}
              <button type="button" className="link" onClick={listRes.reload}>
                Reload tasks
              </button>
            </p>
          </div>
        ) : null}

        {listRes.loading ? (
          <Loading label="Loading tasks…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={ListChecks}
            title={filtersActive ? 'No task matches these filters' : 'No follow-up tasks yet'}
            message={
              filtersActive
                ? 'Clear the status, overdue and farm filters to see every task.'
                : 'Create a task for a farmer with a due date, or raise one straight from a crop observation that needs another look.'
            }
            action={
              filtersActive ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setStatus('')
                    setOverdue('')
                    setFarmFilter('')
                  }}
                >
                  Clear filters
                </Button>
              ) : (
                <Button icon={Plus} onClick={() => setModal({ open: true, item: null, seed: null })}>
                  Create the first task
                </Button>
              )
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'title',
                header: 'Task',
                render: (t) => (
                  <div className="min-w-0">
                    <p className="font-semibold text-forest-900">{t.title}</p>
                    <p className="text-xs text-forest-500">
                      {t.farm_name ? `${t.farm_name} · ` : 'No farm · '}
                      {t.farmer_name}
                    </p>
                    {t.description ? <p className="mt-0.5 line-clamp-2 max-w-xs text-xs text-forest-500">{t.description}</p> : null}
                  </div>
                ),
              },
              {
                key: 'due_date',
                header: 'Due',
                render: (t) => (
                  <div>
                    <p>{dateOnly(t.due_date)}</p>
                    {t.is_overdue ? (
                      <Badge tone="danger" className="mt-1">
                        overdue
                      </Badge>
                    ) : dayStatus(t.due_date, { status: t.status }) === 'today' ? (
                      <Badge tone="info" className="mt-1">
                        today
                      </Badge>
                    ) : null}
                  </div>
                ),
              },
              {
                key: 'assigned_to_name',
                header: 'Assignee',
                render: (t) => t.assigned_to_name || <span className="text-forest-400">Unassigned</span>,
              },
              {
                key: 'observation_label',
                header: 'From',
                render: (t) =>
                  t.observation ? (
                    // The observations endpoint filters by visit, not observation id, so this
                    // opens the log rather than pretending to deep-link one row.
                    <Link to="/field/observations" className="link">
                      {t.observation_label || `Observation #${t.observation}`}
                    </Link>
                  ) : (
                    <span className="text-forest-400">Raised directly</span>
                  ),
              },
              { key: 'status', header: 'Status', render: (t) => <StatusBadge status={t.status} label={t.status_display} /> },
              {
                key: 'created_at',
                header: 'Opened',
                render: (t) => (
                  <div>
                    <p>{dateOnly(t.created_at)}</p>
                    {t.completed_at ? <p className="text-xs text-forest-500">done {dateOnly(t.completed_at)}</p> : null}
                  </div>
                ),
              },
            ]}
            rows={rows}
            actions={(t) => {
              const busy = (action) => busyKey === `${t.id}:${action}`
              const waitingForOthers = Boolean(busyKey)
              const controls = []
              if (t.can_manage && t.status === 'open') {
                controls.push(
                  <Button key="start" icon={PlayCircle} loading={busy('start')} disabled={waitingForOthers} onClick={() => perform(t, 'start')}>
                    Start
                  </Button>,
                )
              }
              if (t.can_manage && t.status === 'in_progress') {
                controls.push(
                  <Button key="complete" icon={CheckCircle2} loading={busy('complete')} disabled={waitingForOthers} onClick={() => perform(t, 'complete')}>
                    Mark done
                  </Button>,
                )
              }
              if (t.can_manage && (t.status === 'open' || t.status === 'in_progress')) {
                controls.push(
                  <Button key="cancel" variant="danger" icon={Ban} disabled={waitingForOthers} onClick={() => setCancelTarget(t)}>
                    Cancel
                  </Button>,
                )
              }
              if (t.can_manage && t.status === 'open') {
                controls.push(
                  <Button key="edit" variant="ghost" icon={Pencil} disabled={waitingForOthers} onClick={() => setModal({ open: true, item: t, seed: null })}>
                    Edit
                  </Button>,
                )
              }
              if (controls.length) return <span className="inline-flex flex-wrap justify-end gap-1.5">{controls}</span>
              return (
                <Badge tone={t.is_overdue ? 'danger' : 'neutral'}>
                  {t.status === 'done' ? 'Closed — nothing to do' : t.status === 'cancelled' ? 'Cancelled' : 'Not yours to run'}
                </Badge>
              )
            }}
          />
        )}

        <p className="mt-4 text-xs leading-relaxed text-forest-500">
          Django allows open → in progress → done, and open or in progress → cancelled with a reason;
          done and cancelled are final, and only the assignee (or an administrator) sees those
          buttons. “Overdue” is a date comparison the server does on every read — it is not a
          reminder engine, and nothing here escalates, emails or reassigns a task that slips its due
          date. A task records that an officer promised an action; AgriSathi cannot verify the action
          was actually carried out in the field.
        </p>
      </Card>

      <TaskFormModal
        open={modal.open}
        item={modal.item}
        seed={modal.seed}
        observationOptions={obsRows}
        onClose={() => setModal({ open: false, item: null, seed: null })}
        onSaved={() => {
          setModal({ open: false, item: null, seed: null })
          listRes.reload()
        }}
      />
      <CancelModal
        task={cancelTarget}
        onClose={() => setCancelTarget(null)}
        onDone={() => {
          setCancelTarget(null)
          listRes.reload()
        }}
      />
    </div>
  )
}
