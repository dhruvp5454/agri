import { useEffect, useMemo, useState } from 'react'
import { CalendarClock, Edit3, Handshake, Plus, Trash2, UserCog } from 'lucide-react'
import { consultations } from '../services'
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
import { dateTime, errorMessage, fieldErrors } from '../utils/format'

const WEEKDAYS = [
  { value: '0', label: 'Monday' },
  { value: '1', label: 'Tuesday' },
  { value: '2', label: 'Wednesday' },
  { value: '3', label: 'Thursday' },
  { value: '4', label: 'Friday' },
  { value: '5', label: 'Saturday' },
  { value: '6', label: 'Sunday' },
]

const EMPTY_PROFILE = {
  headline: '',
  bio: '',
  expertise: '',
  languages: 'English',
  years_experience: '0',
  is_accepting_requests: true,
  max_open_requests: '10',
}

function emptyWindow() {
  return { weekday: '0', start_time: '09:00', end_time: '12:00', is_active: true }
}

function hhmm(value) {
  return value ? String(value).slice(0, 5) : ''
}

function AvailabilityModal({ open, window, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(emptyWindow)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm(
      window
        ? {
            weekday: String(window.weekday),
            start_time: hhmm(window.start_time),
            end_time: hhmm(window.end_time),
            is_active: Boolean(window.is_active),
          }
        : emptyWindow(),
    )
  }, [open, window])

  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.start_time || !form.end_time) client.end_time = 'Set both a start and an end time.'
    else if (form.start_time >= form.end_time) client.end_time = 'The window must end after it starts.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        weekday: Number(form.weekday),
        start_time: form.start_time,
        end_time: form.end_time,
        is_active: form.is_active,
      }
      if (window) await consultations.availability.update(window.id, payload)
      else await consultations.availability.create(payload)
      toast.success(window ? 'Availability window updated.' : 'Availability window added.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={window ? 'Edit availability window' : 'Add availability window'} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Weekday" htmlFor="av-weekday" error={errors.weekday} required>
          <Select
            id="av-weekday"
            value={form.weekday}
            onChange={(event) => setForm((f) => ({ ...f, weekday: event.target.value }))}
            options={WEEKDAYS}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="From" htmlFor="av-start" error={errors.start_time} required>
            <TextInput
              id="av-start"
              type="time"
              value={form.start_time}
              onChange={(event) => setForm((f) => ({ ...f, start_time: event.target.value }))}
              error={errors.start_time}
              required
            />
          </Field>
          <Field label="To" htmlFor="av-end" error={errors.end_time} required>
            <TextInput
              id="av-end"
              type="time"
              value={form.end_time}
              onChange={(event) => setForm((f) => ({ ...f, end_time: event.target.value }))}
              error={errors.end_time}
              required
            />
          </Field>
        </div>
        <Checkbox
          id="av-active"
          label="Window is active — farmers can book a consultation in it"
          checked={form.is_active}
          onChange={(event) => setForm((f) => ({ ...f, is_active: event.target.checked }))}
        />
        <p className="text-xs text-forest-500">
          Windows must not overlap on the same weekday. Deactivate a window instead of deleting it to keep the record.
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            {window ? 'Save changes' : 'Add window'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function ExpertProfileSettings() {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_PROFILE)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const [windowModal, setWindowModal] = useState({ open: false, window: null })
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const profileRes = useApi(() => consultations.expertProfile.get(), [])
  const availabilityRes = useApi(() => consultations.availability.list({ page_size: 100 }), [])

  useEffect(() => {
    if (!profileRes.data) return
    const profile = profileRes.data
    setForm({
      headline: profile.headline ?? '',
      bio: profile.bio ?? '',
      expertise: profile.expertise ?? '',
      languages: profile.languages ?? 'English',
      years_experience: String(profile.years_experience ?? 0),
      is_accepting_requests: Boolean(profile.is_accepting_requests),
      max_open_requests: String(profile.max_open_requests ?? 10),
    })
  }, [profileRes.data])

  const windows = availabilityRes.data?.results ?? []
  const activeWindows = useMemo(() => windows.filter((window) => window.is_active).length, [windows])
  const profile = profileRes.data
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function saveProfile(event) {
    event.preventDefault()
    const client = {}
    const years = Number(form.years_experience)
    if (Number.isNaN(years) || years < 0 || years > 80) client.years_experience = 'Enter 0–80 years.'
    const capacity = Number(form.max_open_requests)
    if (!Number.isInteger(capacity) || capacity < 0 || capacity > 200) client.max_open_requests = 'Enter a whole number between 0 and 200.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      await consultations.expertProfile.update({
        headline: form.headline.trim(),
        bio: form.bio.trim(),
        expertise: form.expertise.trim(),
        languages: form.languages.trim(),
        years_experience: years,
        is_accepting_requests: form.is_accepting_requests,
        max_open_requests: capacity,
      })
      toast.success('Expert profile saved.')
      profileRes.reload()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await consultations.availability.remove(deleting.id)
      toast.success('Availability window removed.')
      setDeleting(null)
      availabilityRes.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Expert Profile"
        description="What farmers see in the expert directory, and the weekly windows you take consultations in."
        breadcrumbs={[{ label: 'Expert Dashboard', to: '/expert' }, { label: 'Expert Profile' }]}
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          label="Open requests"
          value={profileRes.loading ? '…' : profile ? `${profile.open_request_count} / ${profile.max_open_requests}` : '—'}
          icon={Handshake}
          hint="Open means requested, accepted or scheduled."
        />
        <StatCard
          label="Active weekly windows"
          value={availabilityRes.loading ? '…' : String(activeWindows)}
          icon={CalendarClock}
          tone="harvest"
        />
        <StatCard
          label="Taking new work"
          value={profileRes.loading ? '…' : profile?.has_capacity ? 'Yes' : 'No'}
          icon={UserCog}
          tone={profile && !profile.has_capacity ? 'earth' : 'forest'}
          hint={
            profile
              ? profile.has_capacity
                ? 'Accepting requests within your capacity.'
                : profile.is_accepting_requests
                  ? 'At capacity — raise the limit or close requests to change this.'
                  : 'Requests are paused on your profile.'
              : undefined
          }
        />
      </div>

      {profileRes.error ? (
        <div className="mb-6">
          <ErrorState error={profileRes.error} onRetry={profileRes.reload} />
        </div>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Public profile" subtitle="Shown in the expert directory and on requests assigned to you.">
          {profileRes.loading ? (
            <Loading label="Loading profile…" />
          ) : (
            <form className="grid gap-4" onSubmit={saveProfile} noValidate>
              <FormErrors errors={errors} />
              <Field label="Headline" htmlFor="ep-headline" error={errors.headline} hint="One line, e.g. ‘Cotton agronomy, 12 years in Vidarbha’.">
                <TextInput
                  id="ep-headline"
                  maxLength={120}
                  value={form.headline}
                  onChange={(event) => setForm((f) => ({ ...f, headline: event.target.value }))}
                  error={errors.headline}
                />
              </Field>
              <Field label="About your work" htmlFor="ep-bio" error={errors.bio}>
                <TextArea
                  id="ep-bio"
                  rows={4}
                  value={form.bio}
                  onChange={(event) => setForm((f) => ({ ...f, bio: event.target.value }))}
                  placeholder="How you work with farmers, typical problems you solve, and what you do not cover."
                />
              </Field>
              <Field label="Expertise" htmlFor="ep-expertise" error={errors.expertise} hint="Comma-separated crops or topics, e.g. cotton, soil health, irrigation.">
                <TextInput
                  id="ep-expertise"
                  maxLength={300}
                  value={form.expertise}
                  onChange={(event) => setForm((f) => ({ ...f, expertise: event.target.value }))}
                  error={errors.expertise}
                />
              </Field>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Languages" htmlFor="ep-languages" error={errors.languages} hint="e.g. English, हिन्दी, मराठी.">
                  <TextInput
                    id="ep-languages"
                    maxLength={120}
                    value={form.languages}
                    onChange={(event) => setForm((f) => ({ ...f, languages: event.target.value }))}
                    error={errors.languages}
                  />
                </Field>
                <Field label="Years of experience" htmlFor="ep-years" error={errors.years_experience}>
                  <TextInput
                    id="ep-years"
                    type="number"
                    min="0"
                    max="80"
                    value={form.years_experience}
                    onChange={(event) => setForm((f) => ({ ...f, years_experience: event.target.value }))}
                    error={errors.years_experience}
                  />
                </Field>
              </div>
              <Field label="Concurrent open requests" htmlFor="ep-capacity" error={errors.max_open_requests} hint="New requests stop being offered once this many are open.">
                <TextInput
                  id="ep-capacity"
                  type="number"
                  min="0"
                  max="200"
                  value={form.max_open_requests}
                  onChange={(event) => setForm((f) => ({ ...f, max_open_requests: event.target.value }))}
                  error={errors.max_open_requests}
                />
              </Field>
              <Checkbox
                id="ep-accepting"
                label="I am accepting new consultation requests"
                checked={form.is_accepting_requests}
                onChange={(event) => setForm((f) => ({ ...f, is_accepting_requests: event.target.checked }))}
              />
              {profile && profile.updated_at ? (
                <p className="text-xs text-forest-500">Last saved {dateTime(profile.updated_at)}.</p>
              ) : null}
              <div className="flex justify-end">
                <Button type="submit" loading={busy}>
                  Save profile
                </Button>
              </div>
            </form>
          )}
        </Card>

        <Card
          title="Weekly availability"
          subtitle="Farmers pick a preferred date and slot; these windows tell them when you are reachable."
          action={
            <Button icon={Plus} onClick={() => setWindowModal({ open: true, window: null })}>
              Add window
            </Button>
          }
        >
          {availabilityRes.loading ? (
            <Loading label="Loading availability…" />
          ) : availabilityRes.error ? (
            <ErrorState error={availabilityRes.error} onRetry={availabilityRes.reload} />
          ) : windows.length === 0 ? (
            <EmptyState
              icon={CalendarClock}
              title="No availability windows yet"
              message="Add the weekday and hours you take consultations in. Farmers see these windows in the directory."
              action={<Button icon={Plus} onClick={() => setWindowModal({ open: true, window: null })}>Add your first window</Button>}
            />
          ) : (
            <Table
              columns={[
                { key: 'weekday_display', header: 'Weekday' },
                {
                  key: 'window',
                  header: 'Hours',
                  render: (window) => `${hhmm(window.start_time)} – ${hhmm(window.end_time)}`,
                },
                {
                  key: 'is_active',
                  header: 'Status',
                  render: (window) => (
                    <Badge tone={window.is_active ? 'success' : 'neutral'}>
                      {window.is_active ? 'Active' : 'Paused'}
                    </Badge>
                  ),
                },
              ]}
              rows={windows}
              actions={(window) => (
                <span className="inline-flex gap-1">
                  <button
                    type="button"
                    onClick={() => setWindowModal({ open: true, window })}
                    aria-label={`Edit ${window.weekday_display} window`}
                    className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700"
                  >
                    <Edit3 size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeleting(window)}
                    aria-label={`Delete ${window.weekday_display} window`}
                    className="rounded-lg p-2 text-red-500 hover:bg-red-50"
                  >
                    <Trash2 size={16} />
                  </button>
                </span>
              )}
            />
          )}
        </Card>
      </div>

      <AvailabilityModal
        open={windowModal.open}
        window={windowModal.window}
        onClose={() => setWindowModal({ open: false, window: null })}
        onSaved={() => {
          setWindowModal({ open: false, window: null })
          availabilityRes.reload()
          profileRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Remove the ${deleting?.weekday_display || ''} window?`}
        message="Farmers will no longer see this availability window. Existing consultation requests are unaffected."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
