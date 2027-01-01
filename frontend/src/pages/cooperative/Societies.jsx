import { useEffect, useMemo, useState } from 'react'
import { Building2, Edit3, Plus, Trash2, UserPlus, Users } from 'lucide-react'
import { societies } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useList } from '../../hooks/useList'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { SearchBox } from '../../layouts/AppLayout'
import { themeFor } from '../../layouts/theme'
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
  Pagination,
  Select,
  StatusBadge,
  Table,
  Tabs,
  TextArea,
  TextInput,
} from '../../components/ui'
import { dateOnly, errorMessage, fieldErrors } from '../../utils/format'

const EMPTY_SOCIETY = {
  name: '',
  registration_no: '',
  district: '',
  state: '',
  contact_phone: '',
  about: '',
}

function SocietyFormModal({ open, item, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_SOCIETY)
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
            name: item.name ?? '',
            registration_no: item.registration_no ?? '',
            district: item.district ?? '',
            state: item.state ?? '',
            contact_phone: item.contact_phone ?? '',
            about: item.about ?? '',
          }
        : EMPTY_SOCIETY,
    )
  }, [open, item])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const client = {}
    if (!form.name.trim()) client.name = 'Society name is required.'
    if (!form.district.trim()) client.district = 'District is required.'
    if (!form.state.trim()) client.state = 'State is required.'
    if (form.registration_no.trim().length > 60) client.registration_no = 'Keep it under 60 characters.'
    if (form.contact_phone.trim() && !/^\d{6,15}$/.test(form.contact_phone.trim())) {
      client.contact_phone = 'Enter 6–15 digits.'
    }
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        name: form.name.trim(),
        registration_no: form.registration_no.trim(),
        district: form.district.trim(),
        state: form.state.trim(),
        contact_phone: form.contact_phone.trim(),
        about: form.about,
      }
      if (item) await societies.update(item.id, payload)
      else await societies.create(payload)
      toast.success(item ? 'Society details saved.' : 'Society created — you are its manager.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={item ? `Edit ${item.name}` : 'Create a society'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Society name" htmlFor="soc-name" error={errors.name} required className="sm:col-span-2" hint="Unique across AgriSathi.">
          <TextInput id="soc-name" value={form.name} onChange={update('name')} error={errors.name} required />
        </Field>
        <Field label="Registration number" htmlFor="soc-reg" error={errors.registration_no} hint="As you state it. AgriSathi does not verify it against any registrar.">
          <TextInput id="soc-reg" value={form.registration_no} onChange={update('registration_no')} error={errors.registration_no} />
        </Field>
        <Field label="Contact phone" htmlFor="soc-phone" error={errors.contact_phone} hint="Optional.">
          <TextInput id="soc-phone" value={form.contact_phone} onChange={update('contact_phone')} error={errors.contact_phone} />
        </Field>
        <Field label="District" htmlFor="soc-district" error={errors.district} required>
          <TextInput id="soc-district" value={form.district} onChange={update('district')} error={errors.district} required />
        </Field>
        <Field label="State" htmlFor="soc-state" error={errors.state} required>
          <TextInput id="soc-state" value={form.state} onChange={update('state')} error={errors.state} required />
        </Field>
        <Field label="About" htmlFor="soc-about" error={errors.about} className="sm:col-span-2" hint="What the society grows, buys or sells — in your own words.">
          <TextArea id="soc-about" rows={3} value={form.about} onChange={update('about')} />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            {item ? 'Save changes' : 'Create society'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function JoinModal({ society, onClose, onJoined }) {
  const toast = useToast()
  const [note, setNote] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setNote('')
    setError(null)
  }, [society?.id])

  if (!society) return null
  const errors = fieldErrors(error)
  const cooperativeError = Array.isArray(errors.cooperative) ? errors.cooperative.join(' ') : errors.cooperative

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await societies.join(society.id, note.trim())
      toast.success(`Request to join ${society.name} sent. Its manager will approve or reject it.`)
      onJoined(society.id)
      onClose()
    } catch (err) {
      setError(err)
      const fe = fieldErrors(err)
      const detail = Array.isArray(fe.cooperative) ? fe.cooperative[0] : fe.cooperative
      toast.error(detail || errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open onClose={onClose} title={`Ask to join ${society.name}`} size="md">
      <form className="grid gap-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <div className="rounded-lg bg-cream-50 px-3 py-2 text-sm text-forest-700">
          {society.district}, {society.state} · {society.member_count} approved member{society.member_count === 1 ? '' : 's'} · run by{' '}
          <span className="font-semibold">{society.manager_username}</span>
        </div>
        {cooperativeError ? (
          <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700" role="alert">
            {cooperativeError}
          </p>
        ) : null}
        <Field label="Why do you want to join?" htmlFor="join-note" hint="Optional, up to 200 characters. The manager reads this before deciding.">
          <TextArea id="join-note" rows={3} maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        <p className="text-xs text-forest-500">
          You are sending a request, not joining directly — only the society’s manager (or an
          AgriSathi administrator) decides, and Django enforces that.
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy} icon={UserPlus}>
            Send request
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function RosterModal({ society, onClose }) {
  const res = useApi(
    () => (society ? societies.members(society.id) : Promise.resolve({ results: [], count: 0 })),
    [society?.id],
    { skip: !society },
  )
  if (!society) return null

  return (
    <Modal open onClose={onClose} title={`Approved members — ${society.name}`} size="md">
      {res.loading ? (
        <Loading label="Loading the member list…" />
      ) : res.error ? (
        <ErrorState error={res.error} onRetry={res.reload} />
      ) : (res.data?.results ?? []).length === 0 ? (
        <EmptyState icon={Users} title="No approved members yet" message="Join requests you approve will appear here with the day they were approved." />
      ) : (
        <div>
          <p className="mb-2 text-sm text-forest-600">
            {res.data?.count} approved member{res.data?.count === 1 ? '' : 's'} (only approved memberships are listed here).
          </p>
          <ul className="divide-y divide-forest-50">
            {res.data.results.map((m) => (
              <li key={m.id} className="flex items-center justify-between gap-3 py-2">
                <span className="text-sm font-semibold text-forest-800">{m.farmer_username}</span>
                <span className="text-xs text-forest-500">joined {dateOnly(m.joined_on)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="mt-4 flex justify-end">
        <Button variant="secondary" onClick={onClose}>
          Close
        </Button>
      </div>
    </Modal>
  )
}

export default function Societies() {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const theme = themeFor('cooperative')
  const canManage = hasWorkspace('cooperative')

  const [tab, setTab] = useState('mine')
  const [modal, setModal] = useState({ open: false, item: null })
  const [roster, setRoster] = useState(null)
  const [joinTarget, setJoinTarget] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [justJoined, setJustJoined] = useState(() => new Set())

  // The societies list is public; this page shows it two ways — what the viewer runs
  // versus what they browse — using each row's manager fields, not a hidden flag.
  const mineRes = useApi(() => societies.list({ page_size: 100 }), [])
  const mine = useMemo(
    () => (mineRes.data?.results ?? []).filter((s) => user && s.manager_username === user.username),
    [mineRes.data, user],
  )

  const browse = useList(
    ({ page, page_size, search, ...f }) =>
      societies.list({
        page,
        page_size,
        search: search || undefined,
        state: f.state || undefined,
        district: f.district || undefined,
        ordering: f.ordering || '-created_at',
      }),
    { pageSize: 12, initialFilters: { ordering: '-created_at' } },
  )

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await societies.remove(deleting.id)
      toast.success(`${deleting.name} removed.`)
      setDeleting(null)
      mineRes.reload()
      browse.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setDeleteBusy(false)
    }
  }

  const ORDERING_OPTIONS = [
    { value: '-created_at', label: 'Newest first' },
    { value: 'name', label: 'Name (A–Z)' },
    { value: 'district', label: 'District (A–Z)' },
    { value: 'state', label: 'State (A–Z)' },
  ]

  return (
    <div>
      <PageHeader
        title="Cooperative Societies"
        description="The societies you manage, and a public directory to find any society and ask its manager to join. AgriSathi records a society’s claims and verifies nothing against a registrar."
        breadcrumbs={[{ label: 'Cooperative', to: '/cooperative' }, { label: 'Societies' }]}
        actions={
          canManage ? (
            <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>
              New society
            </Button>
          ) : (
            <Badge tone="neutral">Read-only without the cooperative workspace</Badge>
          )
        }
      />

      <Tabs
        tabs={[
          { value: 'mine', label: 'My societies' },
          { value: 'find', label: 'Find a society' },
        ]}
        active={tab}
        onChange={setTab}
      />

      {tab === 'mine' ? (
        <Card
          title="Societies you run"
          subtitle={canManage ? 'Create and edit these; browse others in the Find a society tab.' : 'You do not hold the cooperative workspace, so you run no society.'}
          action={canManage ? <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>New society</Button> : null}
        >
          {!canManage ? (
            <p className={`mb-4 rounded-lg border px-3 py-2 text-sm ${theme.chip}`}>
              Django blocks writes to a society unless you are its manager — this view is presentation only.
            </p>
          ) : null}
          {mineRes.loading ? (
            <Loading label="Loading your societies…" />
          ) : mineRes.error ? (
            <ErrorState error={mineRes.error} onRetry={mineRes.reload} />
          ) : mine.length === 0 ? (
            <EmptyState
              icon={Building2}
              title="You do not run a society yet"
              message="Create one to raise bulk input asks and offers, and to approve members who ask to join."
              action={canManage ? <Button icon={Plus} onClick={() => setModal({ open: true, item: null })}>Create your first society</Button> : null}
            />
          ) : (
            <Table
              columns={[
                {
                  key: 'name',
                  header: 'Society',
                  render: (s) => (
                    <div>
                      <p className="font-semibold text-forest-900">{s.name}</p>
                      <p className="text-xs text-forest-500">
                        {s.registration_no ? `Reg. ${s.registration_no} (unverified)` : 'No registration number given'}
                      </p>
                    </div>
                  ),
                },
                { key: 'district', header: 'Where', render: (s) => `${s.district}, ${s.state}` },
                { key: 'member_count', header: 'Members', align: 'right', render: (s) => s.member_count },
                { key: 'contact_phone', header: 'Contact', render: (s) => s.contact_phone || '—' },
              ]}
              rows={mine}
              actions={(s) => (
                <span className="inline-flex flex-wrap justify-end gap-1.5">
                  <Button variant="secondary" icon={Users} onClick={() => setRoster(s)}>
                    Members
                  </Button>
                  <Button variant="secondary" icon={Edit3} onClick={() => setModal({ open: true, item: s })}>
                    Edit
                  </Button>
                  <Button variant="danger" icon={Trash2} onClick={() => setDeleting(s)}>
                    Delete
                  </Button>
                </span>
              )}
            />
          )}
        </Card>
      ) : (
        <Card
          title="Society directory"
          action={<SearchBox value={browse.search} onChange={browse.setSearch} placeholder="Search name or about…" className="w-64" />}
        >
          <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <Field label="State (exact)" htmlFor="soc-b-state">
              <TextInput id="soc-b-state" value={browse.filters.state || ''} onChange={(e) => browse.setFilter('state', e.target.value)} placeholder="e.g. Maharashtra" />
            </Field>
            <Field label="District (exact)" htmlFor="soc-b-district">
              <TextInput id="soc-b-district" value={browse.filters.district || ''} onChange={(e) => browse.setFilter('district', e.target.value)} placeholder="e.g. Nashik" />
            </Field>
            <Field label="Sort by" htmlFor="soc-b-order">
              <Select id="soc-b-order" value={browse.filters.ordering || '-created_at'} onChange={(e) => browse.setFilter('ordering', e.target.value)} options={ORDERING_OPTIONS} />
            </Field>
          </div>

          {browse.loading ? (
            <Loading label="Loading societies…" />
          ) : browse.error ? (
            <ErrorState error={browse.error} onRetry={browse.reload} />
          ) : browse.rows.length === 0 ? (
            <EmptyState
              icon={Building2}
              title="No society matches"
              message="Try clearing the filters, or create one yourself from the My societies tab."
              action={canManage ? <Button variant="secondary" onClick={() => setTab('mine')}>Go to My societies</Button> : null}
            />
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {browse.rows.map((s) => {
                  const isMine = user && s.manager_username === user.username
                  const requested = justJoined.has(s.id)
                  return (
                    <div key={s.id} className="card flex flex-col gap-3 p-4">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="flex items-center gap-1.5 font-semibold text-forest-900">
                            <Building2 size={16} className="shrink-0 text-olive-600" aria-hidden="true" />
                            <span className="truncate">{s.name}</span>
                          </p>
                          <p className="mt-0.5 text-xs text-forest-500">
                            {s.district}, {s.state}
                          </p>
                        </div>
                        {isMine ? <StatusBadge status="approved" label="Yours" /> : <Badge tone="neutral">Public</Badge>}
                      </div>
                      <p className="text-sm text-forest-600">
                        {s.member_count} approved member{s.member_count === 1 ? '' : 's'} · run by {s.manager_username}
                      </p>
                      {s.about ? <p className="line-clamp-2 text-sm text-forest-500">{s.about}</p> : null}
                      <div className="mt-auto flex items-center justify-between gap-2 border-t border-forest-100 pt-3">
                        <span className="truncate text-xs text-forest-500">
                          {s.registration_no ? `Reg. ${s.registration_no} · unverified` : 'No reg. no.'}
                        </span>
                        {isMine ? (
                          <Button variant="secondary" onClick={() => setTab('mine')}>
                            Manage
                          </Button>
                        ) : requested ? (
                          <Badge tone="success">Request sent</Badge>
                        ) : (
                          <Button icon={UserPlus} onClick={() => setJoinTarget(s)}>
                            Ask to join
                          </Button>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
              <Pagination page={browse.page} next={browse.next} previous={browse.previous} onPage={browse.setPage} count={browse.count} />
            </>
          )}
        </Card>
      )}

      <SocietyFormModal
        open={modal.open}
        item={modal.item}
        onClose={() => setModal({ open: false, item: null })}
        onSaved={() => {
          setModal({ open: false, item: null })
          mineRes.reload()
          browse.reload()
        }}
      />
      <JoinModal society={joinTarget} onClose={() => setJoinTarget(null)} onJoined={(id) => setJustJoined((prev) => new Set(prev).add(id))} />
      <RosterModal society={roster} onClose={() => setRoster(null)} />

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete ${deleting?.name || 'society'}?`}
        message="Its memberships, bulk asks and offers are removed with it. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
