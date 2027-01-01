import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  BadgeCheck,
  CheckCircle2,
  EyeOff,
  MapPin,
  Plus,
  QrCode,
  Send,
  Truck,
  Undo2,
} from 'lucide-react'
import { trace, traceBatches } from '../../services/trace'
import { useApi } from '../../hooks/useApi'
import { useToast } from '../../context/ToastContext'
import { useLanguage } from '../../i18n/LanguageContext'
import { dateOnly, toDateInputValue } from '../../utils/format'
import { CheckBadge, ProvenanceBadge } from './provenance'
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
  StatusBadge,
  TextArea,
  TextInput,
} from '../../components/ui'

/*
 * One lot's journey, as its owner sees it - the Crop Journey Passport.
 *
 * The timeline is what a buyer will eventually scan, so every stage typed here is a statement
 * the farmer is standing behind, and the page says whose statement it is: each row carries the
 * source of its own words. An administrator on this page may additionally record that they
 * compared one entry with the lot's records, which is the only thing that can put a stage in
 * the "checked" state - and the sentence under the heading keeps that claim to exactly what it
 * is, because a check here is not a lab test and not a certificate.
 *
 * The server (`traceability/services.py`) rejects a future date, refuses a stage for a lot
 * somebody else owns, and refuses a check from anyone who is not an administrator. The `can_*`
 * flags decide which buttons this page offers, and Django re-checks each one.
 */

const STAGES = [
  { value: 'sown', label: 'Sown' },
  { value: 'planted', label: 'Planted' },
  { value: 'harvested', label: 'Harvested' },
  { value: 'graded', label: 'Graded' },
  { value: 'stored', label: 'Stored' },
  { value: 'transported', label: 'Transported' },
  { value: 'inspected', label: 'Inspected' },
  { value: 'sold', label: 'Sold' },
]

const STAGE_ICONS = {
  sown: Plus,
  planted: Plus,
  harvested: CheckCircle2,
  graded: CheckCircle2,
  stored: MapPin,
  transported: Truck,
  inspected: EyeOff,
  sold: Send,
}

const todayInput = () => toDateInputValue(new Date())

const BLANK_EVENT = { stage: 'harvested', occurred_on: '', label: '', note: '' }

function StageRow({ event, last, onCheck, onUncheck, busy }) {
  const Icon = STAGE_ICONS[event.stage] || CheckCircle2
  const { t } = useLanguage()
  return (
    <li className="relative flex gap-3 pb-4 last:pb-0">
      {!last && <span className="absolute left-[13px] top-7 h-full w-px bg-forest-100" aria-hidden="true" />}
      <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full border border-forest-200 bg-cream-50 text-forest-600">
        <Icon size={14} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-forest-900">{event.stage_display}</span>
          <span className="text-xs text-forest-500">{dateOnly(event.occurred_on)}</span>
          <ProvenanceBadge provenance={event.provenance} />
          {event.recorded_by_name && (
            <span className="text-xs text-forest-400">{t('recorded by')} {event.recorded_by_name}</span>
          )}
        </div>
        {event.label && <p className="mt-0.5 text-sm text-forest-700">{event.label}</p>}
        {event.note && <p className="mt-0.5 text-sm text-forest-500">{event.note}</p>}
        <div className="mt-1.5 flex flex-wrap items-center gap-2">
          <CheckBadge
            checked={event.checked}
            checkedOn={event.checked_on}
            showName
            verifiedByName={event.verified_by_name}
            note={event.verification_note}
          />
          {event.can_verify && (
            event.checked ? (
              <Button
                variant="ghost"
                className="px-2 py-1 text-xs"
                icon={Undo2}
                loading={busy}
                onClick={() => onUncheck(event)}
              >
                Remove check
              </Button>
            ) : (
              <Button
                variant="ghost"
                className="px-2 py-1 text-xs"
                icon={BadgeCheck}
                loading={busy}
                onClick={() => onCheck(event)}
              >
                Record a check
              </Button>
            )
          )}
        </div>
      </div>
    </li>
  )
}

export default function Journey() {
  const { id } = useParams()
  const toast = useToast()
  const { t } = useLanguage()
  const batch = useApi(() => traceBatches.get(id), [id])
  const events = useApi(() => trace.events(id), [id])

  const [form, setForm] = useState(() => ({ ...BLANK_EVENT, occurred_on: todayInput() }))
  const [errors, setErrors] = useState(null)
  const [busy, setBusy] = useState(false)
  // A check is a decision with a sentence attached, so it gets a dialog rather than a click.
  const [checkTarget, setCheckTarget] = useState(null)
  const [checkNote, setCheckNote] = useState('')
  const [checkErrors, setCheckErrors] = useState(null)
  const [checkBusy, setCheckBusy] = useState(false)

  const data = batch.data
  const rows = Array.isArray(events.data) ? events.data : []

  function set(key) {
    return (event) => setForm((prev) => ({ ...prev, [key]: event.target.value }))
  }

  async function addStage(payload) {
    setBusy(true)
    setErrors(null)
    try {
      await trace.addEvent(id, payload)
      toast.success('Stage recorded.')
      setForm({ ...BLANK_EVENT, occurred_on: payload.occurred_on })
      events.reload()
      batch.reload()
    } catch (error) {
      setErrors(error?.friendly?.errors || null)
      toast.error(error?.friendly?.message || 'The stage could not be recorded.')
    } finally {
      setBusy(false)
    }
  }

  function openCheck(event) {
    setCheckTarget(event)
    setCheckNote(event.verification_note || '')
    setCheckErrors(null)
  }

  async function submitCheck() {
    if (!checkTarget) return
    setCheckBusy(true)
    setCheckErrors(null)
    try {
      await trace.checkStage(id, checkTarget.id, checkNote.trim())
      toast.success('Check recorded. A buyer sees the date, never your account name.')
      setCheckTarget(null)
      setCheckNote('')
      events.reload()
      batch.reload()
    } catch (error) {
      setCheckErrors(error?.friendly?.errors || null)
      toast.error(error?.friendly?.message || 'The check could not be recorded.')
    } finally {
      setCheckBusy(false)
    }
  }

  async function removeCheck(event) {
    setCheckBusy(true)
    try {
      await trace.uncheckStage(id, event.id)
      toast.success('Check removed. The stage and its words are untouched.')
      setCheckTarget(null)
      events.reload()
      batch.reload()
    } catch (error) {
      toast.error(error?.friendly?.message || 'The check could not be removed.')
    } finally {
      setCheckBusy(false)
    }
  }

  async function move(action) {
    setBusy(true)
    try {
      if (action === 'publish') await trace.publish(id)
      else await trace.withdraw(id)
      toast.success(
        action === 'publish'
          ? `${data.public_code} is published - the code now resolves for a scanner.`
          : `${data.public_code} is withdrawn - the printed code now answers "not found".`,
      )
      batch.reload()
      events.reload()
    } catch (error) {
      toast.error(error?.friendly?.message || 'That move was refused.')
    } finally {
      setBusy(false)
    }
  }

  if (batch.loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Lot journey" breadcrumbs={[{ label: 'Traceability', to: '/trace' }]} />
        <Loading label="Loading this lot…" />
      </div>
    )
  }

  if (batch.error) {
    return (
      <div className="space-y-6">
        <PageHeader title="Lot journey" breadcrumbs={[{ label: 'Traceability', to: '/trace' }]} />
        <ErrorState error={batch.error} onRetry={batch.reload} />
      </div>
    )
  }

  // Both sides are `YYYY-MM-DD`, so a plain string compare is the same as a date compare.
  const isFuture = Boolean(form.occurred_on) && form.occurred_on > todayInput()

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${data.crop_name}${data.variety ? ` · ${data.variety}` : ''}`}
        description={`Trace code ${data.public_code}. Stages you record here are what a buyer reads when the code is published.`}
        breadcrumbs={[
          { label: 'Traceability', to: '/trace' },
          { label: data.public_code },
        ]}
        actions={
          <>
            <Link
              to="/trace"
              className="btn-ghost inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm font-semibold text-forest-700"
            >
              <ArrowLeft size={16} aria-hidden="true" /> All lots
            </Link>
            {data.can_publish && (
              <Button icon={Send} loading={busy} onClick={() => move('publish')}>
                Publish
              </Button>
            )}
            {data.can_withdraw && (
              <Button variant="secondary" icon={EyeOff} loading={busy} onClick={() => move('withdraw')}>
                Withdraw
              </Button>
            )}
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card
          title="The lot"
          subtitle={
            <span className="flex flex-wrap items-center gap-2">
              <StatusBadge status={data.status} label={data.status_display} />
              {data.is_published && <Badge tone="success">Code live</Badge>}
            </span>
          }
          className="lg:col-span-2"
        >
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
            {[
              ['Farm', data.farm_name || '—'],
              ['Harvested', data.harvest_date ? dateOnly(data.harvest_date) : '—'],
              ['Quantity', `${data.quantity_quintal ?? '—'} quintals`],
              ['Shown to a scanner', data.quantity_band],
              ['Grade', data.grade_display],
              ['Moisture', data.moisture_percent == null ? '—' : `${data.moisture_percent}%`],
              ['Packaging', data.packaging || '—'],
              ['Linked listing', data.listing_label || '—'],
              ['Scans of this code', data.scan_count],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs font-semibold uppercase tracking-wide text-forest-400">{label}</dt>
                <dd className="mt-0.5 text-sm text-forest-800">{value}</dd>
              </div>
            ))}
          </dl>
          {data.notes && (
            <p className="mt-4 rounded-xl2 bg-cream-50 p-3 text-sm text-forest-600">
              <span className="font-semibold">Private note: </span>
              {data.notes}
            </p>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            <Badge tone={data.share_location ? 'info' : 'neutral'}>
              {data.share_location ? 'Village is shared' : 'Location hidden'}
            </Badge>
            <Badge tone={data.share_contact ? 'info' : 'neutral'}>
              {data.share_contact ? 'Contact line shared' : 'Contact hidden'}
            </Badge>
            <Link
              to={`/verify/${data.public_code}`}
              className="btn-ghost inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm font-semibold text-forest-700"
            >
              <QrCode size={15} aria-hidden="true" /> Preview the public page
            </Link>
          </div>
        </Card>

        <Card title="Record a stage" subtitle="A stage cannot be dated in the future.">
          <form
            onSubmit={(event) => {
              event.preventDefault()
              addStage({
                stage: form.stage,
                occurred_on: form.occurred_on,
                label: form.label.trim(),
                note: form.note.trim(),
              })
            }}
            className="space-y-4"
          >
            <FormErrors errors={errors} />
            <Field label="Stage" htmlFor="stage" error={errors?.stage}>
              <Select id="stage" value={form.stage} onChange={set('stage')} options={STAGES} />
            </Field>
            <Field label="Date" htmlFor="occurred_on" error={errors?.occurred_on}>
              <TextInput
                id="occurred_on"
                type="date"
                value={form.occurred_on}
                max={todayInput()}
                onChange={set('occurred_on')}
                required
                error={isFuture}
              />
            </Field>
            {isFuture && (
              <p className="text-xs font-medium text-red-600" role="alert">
                Pick today or earlier — a stage is something that already happened.
              </p>
            )}
            <Field label="Label" htmlFor="label" error={errors?.label} hint="One line a buyer will read.">
              <TextInput
                id="label"
                value={form.label}
                onChange={set('label')}
                placeholder="e.g. Harvested by hand at sunrise"
              />
            </Field>
            <Field label="Detail" htmlFor="note" error={errors?.note} hint="Optional.">
              <TextArea id="note" rows={3} value={form.note} onChange={set('note')} />
            </Field>
            <div className="flex justify-end">
              <Button type="submit" icon={Plus} loading={busy} disabled={isFuture}>
                Add stage
              </Button>
            </div>
          </form>
        </Card>
      </div>

      <Card
        title={`Journey — ${rows.length} stage${rows.length === 1 ? '' : 's'}`}
        subtitle={`${
          data.verified_stages
            ? `${data.verified_stages} of ${rows.length} compared by an AgriSathi administrator`
            : 'No stage has been compared by AgriSathi yet'
        }. Oldest first, exactly as typed — this ordered list is what the public page renders.`}
      >
        {(data.verified_stages > 0 || rows.some((event) => event.can_verify)) && (
          <p className="mb-3 rounded-xl2 border border-cream-300 bg-cream-50 px-3 py-2 text-xs text-forest-600">
            {t(data.verification_meaning)}
          </p>
        )}
        {events.loading ? (
          <Loading label="Loading the journey…" />
        ) : events.error ? (
          <ErrorState error={events.error} onRetry={events.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={QrCode}
            title="No stages yet"
            message="Record the first stage on the right. A lot with no story is a code that says nothing."
          />
        ) : (
          <ol className="list-none">
            {rows.map((event, i) => (
              <StageRow
                key={event.id}
                event={event}
                last={i === rows.length - 1}
                busy={checkBusy && checkTarget?.id === event.id}
                onCheck={openCheck}
                onUncheck={removeCheck}
              />
            ))}
          </ol>
        )}
      </Card>

      {checkTarget && (
        <Modal
          open
          title={`Check "${checkTarget.stage_display}" on ${data.public_code}`}
          onClose={() => setCheckTarget(null)}
        >
          <div className="space-y-4">
            <p className="text-sm text-forest-600">{t(data.verification_meaning)}</p>
            <FormErrors errors={checkErrors} />
            <Field
              label="What did you compare it with?"
              htmlFor="check-note"
              error={checkErrors?.note}
              hint="Optional, but an empty note tells a reader nothing. Never a phone number or an address."
            >
              <TextArea
                id="check-note"
                rows={3}
                value={checkNote}
                maxLength={200}
                onChange={(event) => setCheckNote(event.target.value)}
                placeholder="e.g. Compared with the weighment slip filed against this lot."
              />
            </Field>
            <p className="text-xs text-forest-500">
              The farmer sees your account name and this note. A buyer sees only the date. The
              stage itself is not edited, and cannot be edited from here.
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setCheckTarget(null)}>
                Cancel
              </Button>
              <Button icon={BadgeCheck} loading={checkBusy} onClick={submitCheck}>
                Record check
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  )
}
