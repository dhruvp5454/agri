import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Ban,
  BadgeCheck,
  BookmarkCheck,
  Boxes,
  CheckCircle2,
  Lock,
  Plus,
  TrendingUp,
  Undo2,
  XCircle,
} from 'lucide-react'
import { bulkPurchases, bulkSales, societies } from '../../services'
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
  LinkButton,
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
import { dateOnly, errorMessage, fieldErrors, money, num, toDateInputValue } from '../../utils/format'

// Choices copied verbatim from cooperatives/models.py so the labels match the server.
const INPUT_TYPE_OPTIONS = [
  { value: 'seed', label: 'Seed' },
  { value: 'fertilizer', label: 'Fertilizer' },
  { value: 'pesticide', label: 'Pesticide / crop protection' },
  { value: 'fuel', label: 'Fuel' },
  { value: 'drip', label: 'Drip / micro-irrigation' },
  { value: 'other', label: 'Other input' },
]
const PURCHASE_STATUSES = [
  { value: 'open', label: 'Open for quotes' },
  { value: 'quoted', label: 'Supplier quotes received' },
  { value: 'closed', label: 'Closed' },
  { value: 'cancelled', label: 'Cancelled' },
]
const SALE_STATUSES = [
  { value: 'open', label: 'Open' },
  { value: 'reserved', label: 'Reserved with a buyer' },
  { value: 'sold', label: 'Sold' },
  { value: 'closed', label: 'Closed without a buyer' },
]

const EMPTY_PURCHASE = { cooperative: '', title: '', input_type: 'seed', quantity: '', unit: '', needed_by: '', budget: '', notes: '' }
const EMPTY_SALE = { cooperative: '', crop_name: '', quantity_tonnes: '', price_per_quintal: '', available_from: '', location: '' }

function useSocietyOptions(user) {
  const res = useApi(() => societies.list({ page_size: 100 }), [])
  const managed = useMemo(
    () => (res.data?.results ?? []).filter((s) => user && s.manager_username === user.username),
    [res.data, user],
  )
  return { managed, options: managed.map((s) => ({ value: s.id, label: s.name })) }
}

function PurchaseFormModal({ open, onClose, onSaved, options }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_PURCHASE)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const today = toDateInputValue(new Date())

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm({ ...EMPTY_PURCHASE, cooperative: options[0] ? String(options[0].value) : '' })
  }, [open, options])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const quantity = Number(form.quantity)
    const budget = form.budget === '' ? null : Number(form.budget)
    const client = {}
    if (!form.cooperative) client.cooperative = 'Choose the society this ask is for.'
    if (!form.title.trim()) client.title = 'Give the ask a title.'
    if (!form.quantity || Number.isNaN(quantity) || quantity <= 0) client.quantity = 'Quantity must be greater than 0.'
    if (!form.unit.trim()) client.unit = 'Unit is required — bag, kg, litre, set…'
    if (form.needed_by && form.needed_by < today) client.needed_by = 'Choose today or a future date.'
    if (budget !== null && (Number.isNaN(budget) || budget < 0.01)) client.budget = 'Enter a budget above 0, or leave it blank.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        cooperative: Number(form.cooperative),
        title: form.title.trim(),
        input_type: form.input_type,
        quantity,
        unit: form.unit.trim(),
      }
      if (form.needed_by) payload.needed_by = form.needed_by
      if (budget !== null) payload.budget = budget
      if (form.notes) payload.notes = form.notes
      await bulkPurchases.create(payload)
      toast.success('Bulk input ask opened for quotes.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Raise a bulk input ask" size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Society" htmlFor="bp-coop" error={errors.cooperative} required className="sm:col-span-2" hint="You can only raise an ask for a society you manage.">
          <Select id="bp-coop" value={form.cooperative} options={options} placeholder="Choose your society…" onChange={update('cooperative')} error={errors.cooperative} />
        </Field>
        <Field label="Title" htmlFor="bp-title" error={errors.title} required className="sm:col-span-2">
          <TextInput id="bp-title" value={form.title} onChange={update('title')} error={errors.title} required />
        </Field>
        <Field label="Input type" htmlFor="bp-type" error={errors.input_type} required>
          <Select id="bp-type" value={form.input_type} options={INPUT_TYPE_OPTIONS} onChange={update('input_type')} error={errors.input_type} />
        </Field>
        <Field label="Needed by" htmlFor="bp-needed" error={errors.needed_by} hint="Optional. Today or later.">
          <TextInput id="bp-needed" type="date" min={today} value={form.needed_by} onChange={update('needed_by')} error={errors.needed_by} />
        </Field>
        <Field label="Quantity" htmlFor="bp-qty" error={errors.quantity} required hint="AgriSathi does not convert between units.">
          <TextInput id="bp-qty" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.quantity} onChange={update('quantity')} error={errors.quantity} required />
        </Field>
        <Field label="Unit" htmlFor="bp-unit" error={errors.unit} required hint="The unit this society works in — bag, kg, litre, set.">
          <TextInput id="bp-unit" value={form.unit} onChange={update('unit')} error={errors.unit} required />
        </Field>
        <Field label="Budget ceiling (₹)" htmlFor="bp-budget" error={errors.budget} hint="The society’s own ceiling, if set. No payment runs through AgriSathi.">
          <TextInput id="bp-budget" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.budget} onChange={update('budget')} error={errors.budget} />
        </Field>
        <Field label="Notes" htmlFor="bp-notes" error={errors.notes} className="sm:col-span-2">
          <TextArea id="bp-notes" rows={2} value={form.notes} onChange={update('notes')} placeholder="Brands, delivery point, split across members…" />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            Open ask
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function SaleFormModal({ open, onClose, onSaved, options }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_SALE)
  const [error, setError] = useState(null)
  const [clientErrors, setClientErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setClientErrors({})
    setForm({ ...EMPTY_SALE, cooperative: options[0] ? String(options[0].value) : '' })
  }, [open, options])

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))
  const errors = { ...clientErrors, ...fieldErrors(error) }

  async function submit(event) {
    event.preventDefault()
    const tonnes = Number(form.quantity_tonnes)
    const price = Number(form.price_per_quintal)
    const client = {}
    if (!form.cooperative) client.cooperative = 'Choose the society making the offer.'
    if (!form.crop_name.trim()) client.crop_name = 'Name the commodity as the society calls it.'
    if (!form.quantity_tonnes || Number.isNaN(tonnes) || tonnes <= 0) client.quantity_tonnes = 'Tonnes must be greater than 0.'
    if (!form.price_per_quintal || Number.isNaN(price) || price <= 0) client.price_per_quintal = 'Price per quintal must be greater than 0.'
    setClientErrors(client)
    if (Object.keys(client).length > 0) return

    setBusy(true)
    setError(null)
    try {
      const payload = {
        cooperative: Number(form.cooperative),
        crop_name: form.crop_name.trim(),
        quantity_tonnes: tonnes,
        price_per_quintal: price,
      }
      if (form.available_from) payload.available_from = form.available_from
      if (form.location.trim()) payload.location = form.location.trim()
      await bulkSales.create(payload)
      toast.success('Bulk offer published to buyers.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Put up a bulk offer" size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Society" htmlFor="bs-coop" error={errors.cooperative} required className="sm:col-span-2" hint="You can only offer produce for a society you manage.">
          <Select id="bs-coop" value={form.cooperative} options={options} placeholder="Choose your society…" onChange={update('cooperative')} error={errors.cooperative} />
        </Field>
        <Field label="Commodity" htmlFor="bs-crop" error={errors.crop_name} required hint="Free text — a graded or mixed lot is fine.">
          <TextInput id="bs-crop" value={form.crop_name} onChange={update('crop_name')} error={errors.crop_name} required />
        </Field>
        <Field label="Available from" htmlFor="bs-from" error={errors.available_from} hint="Optional.">
          <TextInput id="bs-from" type="date" value={form.available_from} onChange={update('available_from')} />
        </Field>
        <Field label="Quantity (tonnes)" htmlFor="bs-tonnes" error={errors.quantity_tonnes} required>
          <TextInput id="bs-tonnes" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.quantity_tonnes} onChange={update('quantity_tonnes')} error={errors.quantity_tonnes} required />
        </Field>
        <Field label="Price per quintal (₹)" htmlFor="bs-price" error={errors.price_per_quintal} required hint="Stored as quoted. AgriSathi shows no total value — that would need a tonne↔quintal conversion the society did not agree to.">
          <TextInput id="bs-price" type="number" min="0.01" step="0.01" inputMode="decimal" value={form.price_per_quintal} onChange={update('price_per_quintal')} error={errors.price_per_quintal} required />
        </Field>
        <Field label="Pickup location" htmlFor="bs-loc" error={errors.location} className="sm:col-span-2" hint="As the manager writes it.">
          <TextInput id="bs-loc" value={form.location} onChange={update('location')} />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            Publish offer
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function CooperativeBulk() {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const theme = themeFor('cooperative')
  const canManage = hasWorkspace('cooperative')
  const { managed, options: societyOptions } = useSocietyOptions(user)
  const managedIds = useMemo(() => new Set(managed.map((s) => s.id)), [managed])
  const canCreate = canManage && managed.length > 0

  const [tab, setTab] = useState('purchases')
  const [busyKey, setBusyKey] = useState(null)
  const [actionError, setActionError] = useState(null)
  const [confirm, setConfirm] = useState(null) // { title, message, confirmLabel, run }
  const [purchaseModal, setPurchaseModal] = useState(false)
  const [saleModal, setSaleModal] = useState(false)

  const buyList = useList(
    ({ page, page_size, ...f }) =>
      bulkPurchases.list({
        page,
        page_size,
        status: f.status || undefined,
        input_type: f.input_type || undefined,
        ordering: f.ordering || '-created_at',
      }),
    { pageSize: 12, initialFilters: { ordering: '-created_at' } },
  )
  const sellList = useList(
    ({ page, page_size, search, ...f }) =>
      bulkSales.list({
        page,
        page_size,
        crop: search || undefined,
        state: f.state || undefined,
        status: f.status || undefined,
        ordering: f.ordering || '-created_at',
      }),
    { pageSize: 12, initialFilters: { ordering: '-created_at' } },
  )

  // A 400 transition-guard error arrives as {"status": "…"} (or purchase/sale) rather than a
  // detail string; prefer it, and let a 403 read honestly through errorMessage.
  function actionMessage(err) {
    const fe = fieldErrors(err)
    const first = (k) => (Array.isArray(fe[k]) ? fe[k][0] : fe[k])
    return first('status') || first('purchase') || first('sale') || errorMessage(err)
  }

  async function firePurchase(purchase, action) {
    setBusyKey(`p:${purchase.id}:${action}`)
    setActionError(null)
    try {
      if (action === 'closed') await bulkPurchases.close(purchase.id)
      else await bulkPurchases.mark(purchase.id, action)
      toast.success(
        action === 'quoted' ? 'Marked as quoted.' : action === 'cancelled' ? 'Ask cancelled.' : 'Ask closed.',
      )
      buyList.reload()
    } catch (err) {
      const message = actionMessage(err)
      setActionError({ message })
      toast.error(message)
    } finally {
      setBusyKey(null)
    }
  }

  async function fireSale(sale, status) {
    setBusyKey(`s:${sale.id}:${status}`)
    setActionError(null)
    try {
      await bulkSales.mark(sale.id, status)
      toast.success(
        status === 'reserved' ? 'Offer marked reserved.' : status === 'sold' ? 'Offer marked sold.' : status === 'closed' ? 'Offer closed.' : 'Offer released to open.',
      )
      sellList.reload()
    } catch (err) {
      const message = actionMessage(err)
      setActionError({ message })
      toast.error(message)
    } finally {
      setBusyKey(null)
    }
  }

  function confirmPurchase(purchase, action) {
    setConfirm({
      title: action === 'cancelled' ? `Cancel “${purchase.title}”?` : `Close “${purchase.title}”?`,
      message: action === 'cancelled'
        ? 'The ask stops taking quotes. A cancelled ask cannot be reopened.'
        : 'Marks the ask finished. A closed ask cannot be reopened.',
      confirmLabel: action === 'cancelled' ? 'Cancel ask' : 'Close ask',
      run: () => firePurchase(purchase, action),
    })
  }

  function confirmSale(sale, status) {
    setConfirm({
      title: status === 'sold' ? `Mark “${sale.crop_name}” sold?` : `Close “${sale.crop_name}”?`,
      message: status === 'sold'
        ? 'Records the offer as taken by a buyer. This cannot be undone — AgriSathi takes no payment here.'
        : 'Marks the offer closed without a buyer. This cannot be undone.',
      confirmLabel: status === 'sold' ? 'Mark sold' : 'Close offer',
      run: () => fireSale(sale, status),
    })
  }

  function runConfirmed() {
    setConfirm(null)
    confirm.run()
  }

  const ORDER_OPTIONS = [
    { value: '-created_at', label: 'Newest first' },
    { value: 'created_at', label: 'Oldest first' },
  ]
  const SALE_ORDER_OPTIONS = [
    ...ORDER_OPTIONS,
    { value: '-price_per_quintal', label: 'Price per quintal: high to low' },
    { value: 'price_per_quintal', label: 'Price per quintal: low to high' },
    { value: '-available_from', label: 'Available soonest' },
  ]

  return (
    <div>
      <PageHeader
        title="Bulk Purchases & Sales"
        description="Aggregate input asks and bulk produce offers, on a society’s own terms. AgriSathi records these claims; suppliers and buyers are contacted and paid off-platform."
        breadcrumbs={[{ label: 'Cooperative', to: '/cooperative' }, { label: 'Bulk Trade' }]}
      />

      <Tabs
        tabs={[
          { value: 'purchases', label: 'Bulk input asks' },
          { value: 'sales', label: 'Bulk sales' },
        ]}
        active={tab}
        onChange={setTab}
      />

      {actionError ? (
        <div className="mb-4">
          <ErrorState compact error={actionError} onRetry={() => setActionError(null)} />
          <p className="mt-1 text-xs text-forest-500">
            Django answers 403 when you are not the manager of that society, and 400 when a status move is
            illegal — a button here never runs code the server would reject.
          </p>
        </div>
      ) : null}

      {tab === 'purchases' ? (
        <Card
          title="Bulk input asks"
          subtitle="Visible to each society’s manager and its approved members"
          action={
            canCreate ? (
              <Button icon={Plus} onClick={() => setPurchaseModal(true)}>
                New ask
              </Button>
            ) : null
          }
        >
          {!canManage ? (
            <p className={`mb-4 rounded-lg border px-3 py-2 text-xs ${theme.chip}`}>
              You can view asks for societies you belong to. Only a society’s manager raises or moves an ask — Django enforces that, not this screen.
            </p>
          ) : null}
          {canManage && managed.length === 0 ? (
            <p className="mb-4 rounded-lg border border-forest-100 bg-cream-50 px-3 py-2 text-sm text-forest-600">
              You manage no society yet.{' '}
              <Link to="/cooperative/societies" className="link">Create a society</Link> to raise input asks for it.
            </p>
          ) : null}

          <div className="mb-4 grid gap-3 sm:grid-cols-3">
            <Field label="Status" htmlFor="bp-f-status">
              <Select id="bp-f-status" value={buyList.filters.status || ''} onChange={(e) => buyList.setFilter('status', e.target.value)} placeholder="All statuses" options={PURCHASE_STATUSES} />
            </Field>
            <Field label="Input type" htmlFor="bp-f-type">
              <Select id="bp-f-type" value={buyList.filters.input_type || ''} onChange={(e) => buyList.setFilter('input_type', e.target.value)} placeholder="All inputs" options={INPUT_TYPE_OPTIONS} />
            </Field>
            <Field label="Sort by" htmlFor="bp-f-order">
              <Select id="bp-f-order" value={buyList.filters.ordering || '-created_at'} onChange={(e) => buyList.setFilter('ordering', e.target.value)} options={ORDER_OPTIONS} />
            </Field>
          </div>

          {buyList.loading ? (
            <Loading label="Loading input asks…" />
          ) : buyList.error ? (
            <ErrorState error={buyList.error} onRetry={buyList.reload} />
          ) : buyList.rows.length === 0 ? (
            <EmptyState
              icon={Boxes}
              title="No input asks"
              message="No open or closed asks are visible to you. A society’s manager raises them here."
              action={canCreate ? <Button icon={Plus} onClick={() => setPurchaseModal(true)}>Raise your first ask</Button> : null}
            />
          ) : (
            <>
              <Table
                columns={[
                  {
                    key: 'title',
                    header: 'Ask',
                    render: (p) => (
                      <div>
                        <p className="font-semibold text-forest-900">{p.title}</p>
                        <p className="text-xs text-forest-500">
                          {INPUT_TYPE_OPTIONS.find((o) => o.value === p.input_type)?.label ?? p.input_type} · {p.cooperative_name}
                        </p>
                      </div>
                    ),
                  },
                  // Quantity is shown in the society's own unit — never converted.
                  { key: 'quantity', header: 'Quantity', align: 'right', render: (p) => `${num(p.quantity)} ${p.unit}` },
                  { key: 'needed_by', header: 'Needed by', render: (p) => dateOnly(p.needed_by) },
                  { key: 'budget', header: 'Budget', align: 'right', render: (p) => (p.budget ? money(p.budget) : '—') },
                  { key: 'status', header: 'Status', render: (p) => <StatusBadge status={p.status} label={p.status_display} /> },
                ]}
                rows={buyList.rows}
                actions={(p) => {
                  if (!managedIds.has(p.cooperative)) return <Badge tone="neutral">Not your society</Badge>
                  const busy = (a) => busyKey === `p:${p.id}:${a}`
                  const controls = []
                  if (p.status === 'open') {
                    controls.push(
                      <Button key="quoted" variant="secondary" icon={BadgeCheck} loading={busy('quoted')} disabled={Boolean(busyKey) && !busy('quoted')} onClick={() => firePurchase(p, 'quoted')}>
                        Mark quoted
                      </Button>,
                    )
                  }
                  if (p.status === 'open' || p.status === 'quoted') {
                    controls.push(
                      <Button key="cancelled" variant="danger" icon={Ban} onClick={() => confirmPurchase(p, 'cancelled')}>
                        Cancel
                      </Button>,
                      <Button key="closed" variant="secondary" icon={Lock} onClick={() => confirmPurchase(p, 'closed')}>
                        Close
                      </Button>,
                    )
                  }
                  return controls.length ? <span className="inline-flex flex-wrap justify-end gap-1.5">{controls}</span> : <Badge tone="neutral">Terminal</Badge>
                }}
              />
              <Pagination page={buyList.page} next={buyList.next} previous={buyList.previous} onPage={buyList.setPage} count={buyList.count} />
            </>
          )}
        </Card>
      ) : (
        <Card
          title="Bulk produce offers"
          subtitle="Buyers see every open and reserved offer; managers see their own in all states"
          action={
            canCreate ? (
              <Button icon={Plus} onClick={() => setSaleModal(true)}>
                New offer
              </Button>
            ) : null
          }
        >
          <div className="mb-3 flex flex-wrap items-center gap-3">
            <SearchBox value={sellList.search} onChange={sellList.setSearch} placeholder="Search commodity…" className="w-64" />
          </div>
          <p className="mb-4 rounded-lg border border-forest-100 bg-cream-50 px-3 py-2 text-xs leading-relaxed text-forest-600">
            <TrendingUp size={12} className="mr-1 inline align-[-2px]" aria-hidden="true" />
            Offers store quantity in <span className="font-semibold">tonnes</span> but price in <span className="font-semibold">rupees per quintal</span>. AgriSathi does
            not publish a total value per offer — that would require a tonne↔quintal conversion the society never agreed to. Do your own maths from the two numbers.
          </p>

          <div className="mb-4 grid gap-3 sm:grid-cols-3">
            <Field label="State (exact)" htmlFor="bs-f-state">
              <TextInput id="bs-f-state" value={sellList.filters.state || ''} onChange={(e) => sellList.setFilter('state', e.target.value)} placeholder="e.g. Gujarat" />
            </Field>
            <Field label="Status" htmlFor="bs-f-status">
              <Select id="bs-f-status" value={sellList.filters.status || ''} onChange={(e) => sellList.setFilter('status', e.target.value)} placeholder="All statuses" options={SALE_STATUSES} />
            </Field>
            <Field label="Sort by" htmlFor="bs-f-order">
              <Select id="bs-f-order" value={sellList.filters.ordering || '-created_at'} onChange={(e) => sellList.setFilter('ordering', e.target.value)} options={SALE_ORDER_OPTIONS} />
            </Field>
          </div>

          {sellList.loading ? (
            <Loading label="Loading offers…" />
          ) : sellList.error ? (
            <ErrorState error={sellList.error} onRetry={sellList.reload} />
          ) : sellList.rows.length === 0 ? (
            <EmptyState
              icon={Boxes}
              title="No offers to browse"
              message={canCreate ? 'No society has put bulk produce on offer with these filters. Publish one to be seen by buyers.' : 'No open or reserved bulk offer matches your search right now.'}
              action={canCreate ? <Button icon={Plus} onClick={() => setSaleModal(true)}>Publish an offer</Button> : null}
            />
          ) : (
            <>
              <Table
                columns={[
                  {
                    key: 'crop_name',
                    header: 'Offer',
                    render: (s) => (
                      <div>
                        <p className="font-semibold text-forest-900">{s.crop_name}</p>
                        <p className="text-xs text-forest-500">
                          {s.cooperative_name} · {s.state}
                          {s.location ? ` · ${s.location}` : ''}
                        </p>
                      </div>
                    ),
                  },
                  { key: 'quantity_tonnes', header: 'Quantity', align: 'right', render: (s) => `${num(s.quantity_tonnes)} t` },
                  {
                    key: 'price_per_quintal',
                    header: 'Price',
                    align: 'right',
                    render: (s) => (
                      <div>
                        <p>{money(s.price_per_quintal)}</p>
                        <p className="text-[11px] text-forest-400">per quintal · no total</p>
                      </div>
                    ),
                  },
                  { key: 'available_from', header: 'Available from', render: (s) => dateOnly(s.available_from) },
                  { key: 'status', header: 'Status', render: (s) => <StatusBadge status={s.status} label={s.status_display} /> },
                ]}
                rows={sellList.rows}
                actions={(s) => {
                  if (!managedIds.has(s.cooperative)) return <Badge tone="neutral">Buyer view</Badge>
                  const busy = (a) => busyKey === `s:${s.id}:${a}`
                  const controls = []
                  if (s.status === 'open') {
                    controls.push(
                      <Button key="reserved" variant="secondary" icon={BookmarkCheck} loading={busy('reserved')} disabled={Boolean(busyKey) && !busy('reserved')} onClick={() => fireSale(s, 'reserved')}>
                        Mark reserved
                      </Button>,
                      <Button key="closed" variant="danger" icon={XCircle} onClick={() => confirmSale(s, 'closed')}>
                        Close
                      </Button>,
                    )
                  }
                  if (s.status === 'reserved') {
                    controls.push(
                      <Button key="sold" icon={CheckCircle2} onClick={() => confirmSale(s, 'sold')}>
                        Mark sold
                      </Button>,
                      <Button key="open" variant="secondary" icon={Undo2} loading={busy('open')} disabled={Boolean(busyKey) && !busy('open')} onClick={() => fireSale(s, 'open')}>
                        Release
                      </Button>,
                    )
                  }
                  return controls.length ? <span className="inline-flex flex-wrap justify-end gap-1.5">{controls}</span> : <Badge tone="neutral">Terminal</Badge>
                }}
              />
              <Pagination page={sellList.page} next={sellList.next} previous={sellList.previous} onPage={sellList.setPage} count={sellList.count} />
            </>
          )}
        </Card>
      )}

      <PurchaseFormModal
        open={purchaseModal}
        options={societyOptions}
        onClose={() => setPurchaseModal(false)}
        onSaved={() => {
          setPurchaseModal(false)
          buyList.reload()
        }}
      />
      <SaleFormModal
        open={saleModal}
        options={societyOptions}
        onClose={() => setSaleModal(false)}
        onSaved={() => {
          setSaleModal(false)
          sellList.reload()
        }}
      />

      {!canManage ? (
        <p className="mt-2 flex items-center gap-2 text-xs text-forest-500">
          <LinkButton to="/cooperative/societies" variant="ghost" icon={Boxes}>
            Browse societies
          </LinkButton>
        </p>
      ) : null}

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.title}
        message={confirm?.message}
        confirmLabel={confirm?.confirmLabel}
        onConfirm={runConfirmed}
        onCancel={() => setConfirm(null)}
      />
    </div>
  )
}
