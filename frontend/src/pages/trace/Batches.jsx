import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Copy,
  Download,
  EyeOff,
  Link2,
  Pencil,
  Plus,
  QrCode,
  ScanLine,
  Search,
  Send,
  Trash2,
} from 'lucide-react'
import { qrFileName, trace, traceBatches, traceFarms, traceListings } from '../../services/trace'
import { useApi } from '../../hooks/useApi'
import { useList } from '../../hooks/useList'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { downloadBlob } from '../../utils/format'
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
  Pagination,
  Select,
  StatCard,
  StatusBadge,
  Table,
  TextArea,
  TextInput,
} from '../../components/ui'

/*
 * Crop traceability - the farmer's own lots.
 *
 * A lot starts as a draft: its code exists but resolves to nothing. Publishing is the only way
 * a code becomes scannable, and withdrawing it makes the same printed code answer "not found"
 * again. Those moves are made by the server (`traceability/services.py`); the buttons here only
 * appear when the server's own `can_publish` / `can_withdraw` flags say they may work.
 */

const GRADES = [
  { value: 'a', label: 'Grade A' },
  { value: 'b', label: 'Grade B' },
  { value: 'c', label: 'Grade C' },
  { value: 'ungraded', label: 'Ungraded' },
]

const STATUS_FILTERS = [
  { value: '', label: 'Any status' },
  { value: 'draft', label: 'Draft' },
  { value: 'published', label: 'Published' },
  { value: 'withdrawn', label: 'Withdrawn' },
]

const BLANK = {
  crop_name: '',
  variety: '',
  farm: '',
  listing: '',
  quantity_quintal: '',
  harvest_date: '',
  grade: 'ungraded',
  moisture_percent: '',
  packaging: '',
  notes: '',
  share_location: false,
  share_contact: false,
}

function toForm(batch) {
  return {
    crop_name: batch.crop_name || '',
    variety: batch.variety || '',
    farm: batch.farm ?? '',
    listing: batch.listing ?? '',
    quantity_quintal: batch.quantity_quintal ?? '',
    harvest_date: batch.harvest_date || '',
    grade: batch.grade || 'ungraded',
    moisture_percent: batch.moisture_percent ?? '',
    packaging: batch.packaging || '',
    notes: batch.notes || '',
    share_location: Boolean(batch.share_location),
    share_contact: Boolean(batch.share_contact),
  }
}

function toPayload(form) {
  return {
    crop_name: form.crop_name.trim(),
    variety: form.variety.trim(),
    farm: form.farm ? Number(form.farm) : null,
    listing: form.listing ? Number(form.listing) : null,
    quantity_quintal: form.quantity_quintal === '' ? null : Number(form.quantity_quintal),
    harvest_date: form.harvest_date || null,
    grade: form.grade,
    moisture_percent: form.moisture_percent === '' ? null : Number(form.moisture_percent),
    packaging: form.packaging.trim(),
    notes: form.notes.trim(),
    share_location: form.share_location,
    share_contact: form.share_contact,
  }
}

/* --------------------------------------------------------------------- QR panel */

function QrPanel({ batch, onClose }) {
  const [picture, setPicture] = useState(null)
  const [failed, setFailed] = useState(null)
  const [busy, setBusy] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    let url = null
    setPicture(null)
    setFailed(null)
    setBusy(true)
    trace
      .qrBlob(batch.id, 'svg')
      .then((blob) => {
        if (cancelled) return
        url = window.URL.createObjectURL(blob)
        setPicture(url)
      })
      .catch((error) => {
        if (!cancelled) setFailed(error?.friendly?.message || 'Could not load the QR picture.')
      })
      .finally(() => {
        if (!cancelled) setBusy(false)
      })
    return () => {
      cancelled = true
      if (url) window.URL.revokeObjectURL(url)
    }
  }, [batch.id])

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(batch.qr_target)
      setFailed(null)
    } catch {
      setFailed('This browser would not let the page copy the link. Select it and copy it manually.')
    }
  }

  /**
   * The PNG goes through the same authenticated blob call as the SVG. A plain link would carry
   * no Bearer token, and this endpoint is deliberately private - a QR of a draft lot is a dead
   * handle, so it cannot be handed out to an unauthenticated GET.
   */
  async function downloadPng() {
    setSaving(true)
    try {
      const blob = await trace.qrBlob(batch.id, 'png')
      downloadBlob(blob, qrFileName(batch.public_code, 'png'))
      setFailed(null)
    } catch (error) {
      setFailed(error?.friendly?.message || 'The PNG could not be downloaded.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal open onClose={onClose} title={`Trace code ${batch.public_code}`} size="md">
      <div className="space-y-4">
        <p className="text-sm text-forest-600">
          {batch.is_published
            ? 'This code is live: anybody who scans it sees the story you published, and nothing else.'
            : 'This lot is not published, so the link below opens nothing for a scanner yet. Publish it when the record is ready.'}
        </p>

        <div className="grid place-items-center rounded-xl2 border border-forest-100 bg-white p-4">
          {busy && <Loading label="Drawing the code…" rows={1} />}
          {!busy && picture && (
            <img src={picture} alt={`QR code for lot ${batch.public_code}`} className="h-48 w-48" />
          )}
          {!busy && !picture && (
            <p className="py-8 text-center text-sm text-red-600" role="alert">
              {failed || 'No picture available.'}
            </p>
          )}
        </div>

        <Field label="Verification link" htmlFor="qr-link">
          <TextInput
            id="qr-link"
            readOnly
            value={batch.qr_target || ''}
            onFocus={(event) => event.target.select()}
          />
        </Field>
        <div className="flex flex-wrap gap-2">
          <Button icon={Copy} onClick={copyLink}>
            Copy link
          </Button>
          <Button variant="secondary" icon={Download} loading={saving} onClick={downloadPng}>
            Download PNG
          </Button>
          <Link
            to={`/verify/${batch.public_code}`}
            className="btn-secondary inline-flex items-center gap-2 rounded-lg border border-forest-200 bg-white px-3 py-2 text-sm font-semibold text-forest-700"
          >
            <Link2 size={16} aria-hidden="true" /> Open the public page
          </Link>
        </div>
        {failed && (
          <p className="text-xs font-medium text-red-600" role="alert">
            {failed}
          </p>
        )}
      </div>
    </Modal>
  )
}

/* --------------------------------------------------------------------- form */

function BatchForm({ initial, farms, listings, submitting, errors, onSubmit, onCancel }) {
  const [form, setForm] = useState(initial)
  const set = (key) => (event) => {
    const value = event.target.type === 'checkbox' ? event.target.checked : event.target.value
    setForm((prev) => ({ ...prev, [key]: value }))
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit(toPayload(form))
      }}
      className="space-y-4"
    >
      <FormErrors errors={errors} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Crop" htmlFor="crop_name" required error={errors?.crop_name}>
          <TextInput id="crop_name" value={form.crop_name} onChange={set('crop_name')} required />
        </Field>
        <Field label="Variety" htmlFor="variety" error={errors?.variety} hint="Optional.">
          <TextInput id="variety" value={form.variety} onChange={set('variety')} />
        </Field>
        <Field label="Farm" htmlFor="farm" error={errors?.farm}>
          <Select
            id="farm"
            value={form.farm ?? ''}
            onChange={set('farm')}
            options={farms.map((farm) => ({ value: farm.id, label: farm.name }))}
            placeholder="Not linked to a farm"
          />
        </Field>
        <Field
          label="Harvest date"
          htmlFor="harvest_date"
          required
          error={errors?.harvest_date}
          hint="A traceable lot is a lot that has been harvested."
        >
          <TextInput
            id="harvest_date"
            type="date"
            value={form.harvest_date}
            onChange={set('harvest_date')}
            required
          />
        </Field>
        <Field label="Quantity (quintals)" htmlFor="quantity_quintal" required error={errors?.quantity_quintal}>
          <TextInput
            id="quantity_quintal"
            type="number"
            step="0.001"
            min="0"
            value={form.quantity_quintal}
            onChange={set('quantity_quintal')}
            required
          />
        </Field>
        <Field label="Grade" htmlFor="grade" error={errors?.grade}>
          <Select id="grade" value={form.grade} onChange={set('grade')} options={GRADES} />
        </Field>
        <Field
          label="Moisture %"
          htmlFor="moisture_percent"
          error={errors?.moisture_percent}
          hint="Optional lab figure - never published."
        >
          <TextInput
            id="moisture_percent"
            type="number"
            step="0.1"
            min="0"
            max="100"
            value={form.moisture_percent ?? ''}
            onChange={set('moisture_percent')}
          />
        </Field>
        <Field label="Packaging" htmlFor="packaging" error={errors?.packaging} hint="e.g. 50 kg jute bags.">
          <TextInput id="packaging" value={form.packaging} onChange={set('packaging')} />
        </Field>
      </div>

      <Field
        label="Link a marketplace listing"
        htmlFor="listing"
        error={errors?.listing}
        hint="Only your own listings appear here."
      >
        <Select
          id="listing"
          value={form.listing ?? ''}
          onChange={set('listing')}
          options={listings.map((row) => ({
            value: row.id,
            label: `${row.crop_name} · ${row.quantity} ${row.unit}`,
          }))}
          placeholder="No listing"
        />
      </Field>

      <Field
        label="Notes for your own record"
        htmlFor="notes"
        error={errors?.notes}
        hint="Private: notes never appear on the public page."
      >
        <TextArea id="notes" rows={3} value={form.notes} onChange={set('notes')} />
      </Field>

      <fieldset className="space-y-2 rounded-xl2 border border-forest-100 bg-cream-50 p-3">
        <legend className="px-1 text-xs font-bold uppercase tracking-wider text-forest-500">
          What a scanner may see
        </legend>
        <Checkbox
          id="share_location"
          label="Show the village or town, never the exact address"
          checked={form.share_location}
          onChange={set('share_location')}
        />
        <Checkbox
          id="share_contact"
          label="Show a line inviting a message through AgriSathi"
          checked={form.share_contact}
          onChange={set('share_contact')}
        />
      </fieldset>

      <div className="flex justify-end gap-2">
        <Button variant="ghost" type="button" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" loading={submitting} icon={Plus}>
          Save lot
        </Button>
      </div>
    </form>
  )
}

/* --------------------------------------------------------------------- page */

export default function Batches() {
  const toast = useToast()
  const { user } = useAuth()
  const list = useList((params) => traceBatches.list(params), { pageSize: 20 })
  const summary = useApi(() => trace.summary(), [])
  const farmsRes = useApi(() => traceFarms.list({ page_size: 100 }), [])
  const listingsRes = useApi(() => traceListings.list({ page_size: 100 }), [])

  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(BLANK)
  const [errors, setErrors] = useState(null)
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState(null)
  const [qr, setQr] = useState(null)

  const metrics = summary.data?.metrics ?? []
  const pick = (key) => metrics.find((row) => row.key === key)

  // `marketplace` has no "mine" filter, so the seller row is matched client-side.
  const myOwnListings = useMemo(
    () => (listingsRes.data?.results ?? []).filter((row) => user && row.seller_id === user.id),
    [listingsRes.data, user],
  )

  function openCreate() {
    setErrors(null)
    setForm(BLANK)
    setEditing({ id: null })
  }

  function openEdit(batch) {
    setErrors(null)
    setForm(toForm(batch))
    setEditing(batch)
  }

  async function save(payload) {
    setBusy(true)
    setErrors(null)
    try {
      if (editing?.id) {
        await traceBatches.update(editing.id, payload)
        toast.success('Lot updated.')
      } else {
        const created = await traceBatches.create(payload)
        toast.success(`Lot ${created.public_code} saved as a draft.`)
      }
      setEditing(null)
      list.reload()
      summary.reload()
    } catch (error) {
      setErrors(error?.friendly?.errors || null)
      toast.error(error?.friendly?.message || 'The lot could not be saved.')
    } finally {
      setBusy(false)
    }
  }

  async function move(batch, action) {
    setBusy(true)
    try {
      if (action === 'publish') await trace.publish(batch.id)
      else await trace.withdraw(batch.id)
      toast.success(
        action === 'publish'
          ? `${batch.public_code} is published - the code now resolves.`
          : `${batch.public_code} is withdrawn - the printed code now answers "not found".`,
      )
      list.reload()
      summary.reload()
    } catch (error) {
      toast.error(error?.friendly?.message || 'That move was refused.')
    } finally {
      setBusy(false)
    }
  }

  async function remove(batch) {
    setBusy(true)
    try {
      await traceBatches.remove(batch.id)
      toast.success(`Lot ${batch.public_code} deleted.`)
      setConfirm(null)
      list.reload()
      summary.reload()
    } catch (error) {
      toast.error(error?.friendly?.message || 'The lot could not be deleted.')
    } finally {
      setBusy(false)
    }
  }

  const columns = [
    {
      key: 'lot',
      header: 'Lot',
      render: (batch) => (
        <>
          <span className="block font-semibold text-forest-900">{batch.crop_name}</span>
          <span className="block font-mono text-xs text-forest-500">{batch.public_code}</span>
          {batch.variety && <span className="block text-xs text-forest-500">{batch.variety}</span>}
        </>
      ),
    },
    { key: 'farm', header: 'Farm', render: (batch) => batch.farm_name || '—' },
    { key: 'harvest_date', header: 'Harvested', render: (batch) => batch.harvest_date || '—' },
    {
      key: 'quantity',
      header: 'Quantity',
      align: 'right',
      render: (batch) => (
        <>
          <span className="block">{batch.quantity_quintal ?? '—'} q</span>
          <span className="block text-xs text-forest-500">{batch.quantity_band}</span>
        </>
      ),
    },
    { key: 'grade', header: 'Grade', render: (batch) => batch.grade_display },
    {
      key: 'status',
      header: 'Status',
      render: (batch) => <StatusBadge status={batch.status} label={batch.status_display} />,
    },
    {
      key: 'stages',
      header: 'Stages',
      align: 'right',
      render: (batch) => (
        <span className="inline-flex items-center gap-1.5">
          <Badge tone={batch.event_count ? 'info' : 'neutral'}>{batch.event_count}</Badge>
          {batch.verified_stages > 0 && (
            <Badge tone="success">{`${batch.verified_stages} checked`}</Badge>
          )}
        </span>
      ),
    },
    { key: 'views', header: 'Scans', align: 'right', render: (batch) => batch.scan_count },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Crop traceability"
        description="Keep a verifiable story for each harvested lot, publish a QR code for a buyer, and withdraw it again when you choose."
        actions={
          <Button icon={Plus} onClick={openCreate}>
            Record a lot
          </Button>
        }
      />

      {summary.error ? (
        <ErrorState error={summary.error} onRetry={summary.reload} compact />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {['batches_on_file', 'published_batches', 'draft_batches', 'batch_views'].map((key) => {
            const row = pick(key)
            return (
              <StatCard
                key={key}
                label={row?.label || key}
                value={row?.value ?? 0}
                hint={row?.hint}
                icon={
                  key === 'published_batches'
                    ? QrCode
                    : key === 'batch_views'
                      ? ScanLine
                      : key === 'draft_batches'
                        ? EyeOff
                        : Link2
                }
                tone={key === 'draft_batches' ? 'harvest' : 'forest'}
              />
            )
          })}
        </div>
      )}
      {summary.data?.reason && <p className="text-xs text-forest-500">{summary.data.reason}</p>}

      <Card
        title="Your lots"
        subtitle={summary.data ? `Figures cover ${summary.data.scope}.` : 'Figures cover your own lots only.'}
        action={
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search
                size={15}
                className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-forest-400"
                aria-hidden="true"
              />
              <input
                type="search"
                value={list.search}
                onChange={(event) => list.setSearch(event.target.value)}
                placeholder="Crop, variety or code"
                aria-label="Search lots"
                className="input w-48 pl-8 text-sm"
              />
            </div>
            <Select
              value={list.filters.status ?? ''}
              onChange={(event) => list.setFilter('status', event.target.value)}
              options={STATUS_FILTERS}
              className="w-36 text-sm"
              aria-label="Filter by status"
            />
          </div>
        }
      >
        {list.loading ? (
          <Loading label="Loading your lots…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : list.rows.length === 0 ? (
          <EmptyState
            icon={QrCode}
            title="No traceable lots yet"
            message="Record a harvested lot to get a code. Nothing is public until you publish it."
            action={<Button icon={Plus} onClick={openCreate}>Record a lot</Button>}
          />
        ) : (
          <>
            <Table
              columns={columns}
              rows={list.rows}
              actions={(batch) => (
                <div className="flex flex-wrap justify-end gap-1.5">
                  {batch.can_publish && (
                    <Button variant="secondary" icon={Send} loading={busy} onClick={() => move(batch, 'publish')}>
                      Publish
                    </Button>
                  )}
                  {batch.can_withdraw && (
                    <Button variant="ghost" icon={EyeOff} loading={busy} onClick={() => move(batch, 'withdraw')}>
                      Withdraw
                    </Button>
                  )}
                  <Button variant="ghost" icon={QrCode} onClick={() => setQr(batch)}>
                    QR
                  </Button>
                  <Link
                    to={`/trace/${batch.id}`}
                    className="btn-ghost inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-semibold text-forest-700"
                  >
                    <Link2 size={15} aria-hidden="true" /> Journey ({batch.event_count})
                  </Link>
                  {batch.can_manage && (
                    <>
                      <Button variant="ghost" icon={Pencil} onClick={() => openEdit(batch)}>
                        Edit
                      </Button>
                      <Button variant="ghost" icon={Trash2} onClick={() => setConfirm(batch)}>
                        Delete
                      </Button>
                    </>
                  )}
                </div>
              )}
            />
            <Pagination
              page={list.page}
              next={list.next}
              previous={list.previous}
              count={list.count}
              onPage={list.setPage}
            />
          </>
        )}
      </Card>

      <p className="text-xs text-forest-500">
        Publishing a lot makes its code scannable by anybody. The public page never shows an exact
        weight, a phone number, an email address or a precise location - only the coarse band, the
        story you recorded, and the two lines you switched on above.
      </p>

      {editing && (
        <Modal
          open
          onClose={() => setEditing(null)}
          title={editing.id ? `Edit lot ${editing.public_code}` : 'Record a harvested lot'}
          size="lg"
        >
          <BatchForm
            initial={form}
            farms={farmsRes.data?.results ?? []}
            listings={myOwnListings}
            submitting={busy}
            errors={errors}
            onSubmit={save}
            onCancel={() => setEditing(null)}
          />
        </Modal>
      )}

      {qr && <QrPanel batch={qr} onClose={() => setQr(null)} />}

      <ConfirmDialog
        open={Boolean(confirm)}
        title="Delete this lot?"
        message={
          confirm
            ? `Lot ${confirm.public_code} and its ${confirm.event_count} journey stage(s) are removed. A printed code stops resolving.`
            : ''
        }
        loading={busy}
        onConfirm={() => remove(confirm)}
        onCancel={() => setConfirm(null)}
      />
    </div>
  )
}
