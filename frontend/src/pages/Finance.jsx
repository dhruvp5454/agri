import { useEffect, useMemo, useState } from 'react'
import { ArrowDownLeft, ArrowUpRight, Plus, Scale, Trash2, Wallet, Edit3 } from 'lucide-react'
import { analytics, crops, farms, transactions } from '../services'
import { useApi, useDebounced } from '../hooks/useApi'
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
  Table,
  TextArea,
  TextInput,
} from '../components/ui'
import { EXPENSE_CATEGORIES, INCOME_CATEGORIES, TRANSACTION_TYPES } from '../utils/constants'
import { dateOnly, errorMessage, fieldErrors, money, toDateInputValue } from '../utils/format'

const CATEGORY_LABELS = [...INCOME_CATEGORIES, ...EXPENSE_CATEGORIES].reduce(
  (acc, opt) => ({ ...acc, [opt.value]: opt.label }),
  {},
)

function categoriesForType(type) {
  if (type === 'income') return INCOME_CATEGORIES
  if (type === 'expense') return EXPENSE_CATEGORIES
  return [...INCOME_CATEGORIES, ...EXPENSE_CATEGORIES]
}

function CategoryBadge({ type, category }) {
  return <Badge tone={type === 'income' ? 'success' : 'danger'}>{CATEGORY_LABELS[category] || category}</Badge>
}

const EMPTY_FORM = {
  type: 'expense',
  category: 'seed',
  amount: '',
  date: '',
  farm: '',
  crop: '',
  description: '',
}

function TransactionFormModal({ open, txn, farmOptions, cropOptions, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!open) return
    setError(null)
    setForm(
      txn
        ? {
            type: txn.type ?? 'expense',
            category: txn.category ?? '',
            amount: txn.amount != null ? String(txn.amount) : '',
            date: toDateInputValue(txn.date),
            farm: txn.farm != null ? String(txn.farm) : '',
            crop: txn.crop != null ? String(txn.crop) : '',
            description: txn.description ?? '',
          }
        : { ...EMPTY_FORM, date: toDateInputValue(new Date()) },
    )
  }, [open, txn])

  const update = (key) => (event) => {
    const value = event.target.value
    setForm((f) => {
      if (key === 'type') {
        const allowed = categoriesForType(value).map((c) => c.value)
        return { ...f, type: value, category: allowed.includes(f.category) ? f.category : '', crop: f.crop }
      }
      if (key === 'farm') return { ...f, farm: value, crop: '' }
      return { ...f, [key]: value }
    })
  }

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const payload = {
        type: form.type,
        category: form.category,
        amount: form.amount,
        date: form.date,
      }
      if (form.description) payload.description = form.description
      if (form.farm) payload.farm = Number(form.farm)
      if (form.crop) payload.crop = Number(form.crop)
      if (txn) await transactions.update(txn.id, payload)
      else await transactions.create(payload)
      toast.success(txn ? 'Transaction updated.' : 'Transaction recorded.')
      onSaved()
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)
  const visibleCrops = form.farm ? cropOptions.filter((c) => String(c.farm) === form.farm) : cropOptions

  return (
    <Modal open={open} onClose={onClose} title={txn ? 'Edit transaction' : 'Record a transaction'} size="lg">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Type" htmlFor="type" error={errors.type} required>
          <Select id="type" value={form.type} onChange={update('type')} options={TRANSACTION_TYPES} />
        </Field>
        <Field label="Category" htmlFor="category" error={errors.category} required>
          <Select
            id="category"
            value={form.category}
            onChange={update('category')}
            error={errors.category}
            placeholder="Select category"
            options={categoriesForType(form.type)}
          />
        </Field>
        <Field label="Amount" htmlFor="amount" error={errors.amount} required hint="Strictly positive — the direction comes from the type.">
          <TextInput
            id="amount"
            type="number"
            min="0.01"
            step="0.01"
            inputMode="decimal"
            value={form.amount}
            onChange={update('amount')}
            error={errors.amount}
            required
          />
        </Field>
        <Field label="Date" htmlFor="date" error={errors.date} required>
          <TextInput id="date" type="date" value={form.date} onChange={update('date')} error={errors.date} required />
        </Field>
        <Field label="Farm" htmlFor="farm" error={errors.farm} hint="Optional — link this entry to a farm.">
          <Select
            id="farm"
            value={form.farm}
            onChange={update('farm')}
            placeholder="No farm"
            options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
          />
        </Field>
        <Field label="Crop" htmlFor="crop" error={errors.crop} hint="Optional — must belong to the selected farm.">
          <Select
            id="crop"
            value={form.crop}
            onChange={update('crop')}
            placeholder="No crop"
            options={visibleCrops.map((c) => ({ value: String(c.id), label: c.variety ? `${c.crop_name} (${c.variety})` : c.crop_name }))}
          />
        </Field>
        <Field label="Description" htmlFor="description" error={errors.description} className="sm:col-span-2">
          <TextArea id="description" rows={3} value={form.description} onChange={update('description')} placeholder="e.g. Sold 12q paddy at Narayan mandi" />
        </Field>
        <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy}>{txn ? 'Save changes' : 'Record entry'}</Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Finance() {
  const toast = useToast()
  const [query, setQuery] = useState('')
  const debouncedQuery = useDebounced(query, 350)
  const [typeFilter, setTypeFilter] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [farmFilter, setFarmFilter] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [modal, setModal] = useState({ open: false, txn: null })
  const [deleting, setDeleting] = useState(null)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const farmsRes = useApi(() => farms.list({ page_size: 100 }), [])
  const cropsRes = useApi(() => crops.list({ page_size: 100 }), [])

  const params = useMemo(
    () => ({
      search: debouncedQuery || undefined,
      type: typeFilter || undefined,
      category: categoryFilter || undefined,
      farm: farmFilter || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      page_size: 100,
    }),
    [debouncedQuery, typeFilter, categoryFilter, farmFilter, dateFrom, dateTo],
  )

  const listRes = useApi(() => transactions.list(params), [params])
  // Analytics summary is a dedicated server-side aggregate over the ledger.
  // It scopes to farm + date range (the API does not accept type/category/search),
  // so the totals strip is labelled accordingly and never pretends to match text filters.
  const summaryRes = useApi(
    () => analytics.summary({ farm: farmFilter || undefined, date_from: dateFrom || undefined, date_to: dateTo || undefined }),
    [farmFilter, dateFrom, dateTo],
  )

  const rows = listRes.data?.results ?? []
  const farmOptions = farmsRes.data?.results ?? []
  const cropOptions = cropsRes.data?.results ?? []

  const pageTotals = useMemo(() => {
    return rows.reduce(
      (acc, t) => {
        const value = Number(t.amount || 0)
        if (t.type === 'income') acc.income += value
        else acc.expense += value
        return acc
      },
      { income: 0, expense: 0 },
    )
  }, [rows])

  const hasPeriodFilter = Boolean(farmFilter || dateFrom || dateTo)

  function resetFilters() {
    setQuery('')
    setTypeFilter('')
    setCategoryFilter('')
    setFarmFilter('')
    setDateFrom('')
    setDateTo('')
  }

  async function confirmDelete() {
    setDeleteBusy(true)
    try {
      await transactions.remove(deleting.id)
      toast.success('Transaction deleted.')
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
        title="Farm Finance"
        description="One cash ledger for every farm. Record income and expenses here — profit & loss and reports read only these rows."
        breadcrumbs={[{ label: 'Farm', to: '/dashboard' }, { label: 'Farm Finance' }]}
        actions={<Button icon={Plus} onClick={() => setModal({ open: true, txn: null })}>Record entry</Button>}
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          label="Total income"
          value={summaryRes.loading ? '…' : money(summaryRes.data?.income_total)}
          icon={ArrowUpRight}
          tone="forest"
          hint={hasPeriodFilter ? 'Selected farm & period' : 'All-time ledger'}
        />
        <StatCard
          label="Total expense"
          value={summaryRes.loading ? '…' : money(summaryRes.data?.expense_total)}
          icon={ArrowDownLeft}
          tone="danger"
          hint={hasPeriodFilter ? 'Selected farm & period' : 'All-time ledger'}
        />
        <StatCard
          label="Net (income − expense)"
          value={summaryRes.loading ? '…' : money(summaryRes.data?.net_profit)}
          icon={Scale}
          tone={Number(summaryRes.data?.net_profit || 0) < 0 ? 'danger' : 'harvest'}
          hint={summaryRes.data ? `${summaryRes.data.transaction_count} transactions` : undefined}
        />
      </div>

      <p className="-mt-3 mb-6 text-xs text-forest-500">
        Totals come from the analytics summary and cover the selected farm and date range only — the type,
        category and text filters below narrow the table but are not applied to these totals.
      </p>

      <Card
        title="Ledger"
        action={<SearchBox value={query} onChange={setQuery} placeholder="Search description…" className="w-56" />}
      >
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Type">
            <Select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} placeholder="All types" options={TRANSACTION_TYPES} />
          </Field>
          <Field label="Category">
            <Select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              placeholder="All categories"
              options={categoriesForType(typeFilter)}
            />
          </Field>
          <Field label="Farm">
            <Select
              value={farmFilter}
              onChange={(e) => setFarmFilter(e.target.value)}
              placeholder="All farms"
              options={farmOptions.map((f) => ({ value: String(f.id), label: f.name }))}
            />
          </Field>
          <Field label="From date">
            <TextInput type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </Field>
          <Field label="To date">
            <TextInput type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </Field>
          <div className="flex items-end">
            <Button variant="secondary" onClick={resetFilters}>Clear filters</Button>
          </div>
        </div>

        {rows.length > 0 && (
          <div className="mb-4 flex flex-wrap items-center gap-x-6 gap-y-1 rounded-xl2 bg-cream-50 px-4 py-3 text-sm">
            <span className="font-semibold text-forest-700">This page ({rows.length} entries)</span>
            <span className="text-forest-600">Income: <span className="font-semibold text-forest-700">{money(pageTotals.income)}</span></span>
            <span className="text-forest-600">Expense: <span className="font-semibold text-red-700">{money(pageTotals.expense)}</span></span>
            <span className="text-forest-600">Net: <span className="font-semibold">{money(pageTotals.income - pageTotals.expense)}</span></span>
          </div>
        )}

        {listRes.loading ? (
          <Loading label="Loading your ledger…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={Wallet}
            title="No transactions yet"
            message="Record your first income or expense to start tracking farm profit and loss."
            action={<Button icon={Plus} onClick={() => setModal({ open: true, txn: null })}>Record entry</Button>}
          />
        ) : (
          <Table
            columns={[
              { key: 'date', header: 'Date', render: (t) => dateOnly(t.date) },
              {
                key: 'description',
                header: 'Description',
                render: (t) => (
                  <div className="min-w-0">
                    <p className="truncate font-medium text-forest-800">{t.description || '—'}</p>
                    <p className="mt-0.5 text-xs text-forest-500">
                      {t.farm_name || 'Unassigned'}
                      {t.crop_label ? ` · ${t.crop_label}` : ''}
                    </p>
                  </div>
                ),
              },
              { key: 'category', header: 'Category', render: (t) => <CategoryBadge type={t.type} category={t.category} /> },
              { key: 'type', header: 'Type', render: (t) => <span className="capitalize text-sm text-forest-600">{t.type}</span> },
              {
                key: 'amount',
                header: 'Amount',
                align: 'right',
                render: (t) => (
                  <span className={`font-semibold tabular-nums ${t.type === 'income' ? 'text-forest-700' : 'text-red-700'}`}>
                    {t.type === 'income' ? '+' : '−'}{money(t.amount)}
                  </span>
                ),
              },
            ]}
            rows={rows}
            actions={(t) => (
              <span className="inline-flex gap-1">
                <button type="button" onClick={() => setModal({ open: true, txn: t })} aria-label="Edit transaction" className="rounded-lg p-2 text-forest-500 hover:bg-forest-50 hover:text-forest-700">
                  <Edit3 size={16} />
                </button>
                <button type="button" onClick={() => setDeleting(t)} aria-label="Delete transaction" className="rounded-lg p-2 text-red-500 hover:bg-red-50">
                  <Trash2 size={16} />
                </button>
              </span>
            )}
          />
        )}
      </Card>

      <TransactionFormModal
        open={modal.open}
        txn={modal.txn}
        farmOptions={farmOptions}
        cropOptions={cropOptions}
        onClose={() => setModal({ open: false, txn: null })}
        onSaved={() => {
          setModal({ open: false, txn: null })
          listRes.reload()
          summaryRes.reload()
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        title="Delete this transaction?"
        message="This ledger entry will be removed permanently and will no longer count toward your profit & loss or reports. This cannot be undone."
        loading={deleteBusy}
        onConfirm={confirmDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  )
}
