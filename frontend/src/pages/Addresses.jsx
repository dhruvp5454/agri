import { useState } from 'react'
import { MapPin, Pencil, Plus, Star, Trash2 } from 'lucide-react'
import { deliveryAddresses } from '../services'
import { useApi } from '../hooks/useApi'
import { useToast } from '../context/ToastContext'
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
  TextInput,
} from '../components/ui'
import { errorMessage, fieldErrors } from '../utils/format'

const EMPTY = {
  label: 'Home',
  recipient_name: '',
  phone: '',
  line1: '',
  line2: '',
  city: '',
  state: '',
  pincode: '',
  is_default: false,
}

export default function Addresses() {
  const toast = useToast()
  const list = useApi(() => deliveryAddresses.list({ page_size: 100 }), [])
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [removing, setRemoving] = useState(null)

  const rows = list.data?.results ?? []

  function openCreate() {
    setEditing('new')
    setForm(EMPTY)
    setError(null)
  }

  function openEdit(address) {
    setEditing(address)
    setForm({
      label: address.label || '',
      recipient_name: address.recipient_name || '',
      phone: address.phone || '',
      line1: address.line1 || '',
      line2: address.line2 || '',
      city: address.city || '',
      state: address.state || '',
      pincode: address.pincode || '',
      is_default: Boolean(address.is_default),
    })
    setError(null)
  }

  const update = (key) => (event) => setForm((value) => ({ ...value, [key]: event.target.value }))

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      if (editing === 'new') {
        await deliveryAddresses.create(form)
        toast.success('Delivery address saved.')
      } else {
        await deliveryAddresses.update(editing.id, form)
        toast.success('Delivery address updated.')
      }
      setEditing(null)
      list.reload()
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  async function makeDefault(address) {
    try {
      await deliveryAddresses.makeDefault(address.id)
      toast.success(`${address.label || 'Address'} is now the default.`)
      list.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  async function remove() {
    setBusy(true)
    try {
      await deliveryAddresses.remove(removing.id)
      toast.success('Address removed.')
      setRemoving(null)
      list.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  return (
    <div>
      <PageHeader
        title="Delivery Addresses"
        description="Saved drop-off points for marketplace orders. Every address is private to your account."
        breadcrumbs={[{ label: 'Account', to: '/dashboard' }, { label: 'Delivery Addresses' }]}
        actions={
          <Button icon={Plus} onClick={openCreate}>
            Add address
          </Button>
        }
      />

      <Card title="Your addresses" subtitle="The default address is pre-selected when you place an order.">
        {list.loading ? (
          <Loading label="Loading addresses…" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : rows.length === 0 ? (
          <EmptyState
            icon={MapPin}
            title="No delivery addresses yet"
            message="Add the place where buyers and sellers should deliver your produce. You can keep several and switch the default."
            action={<Button icon={Plus} onClick={openCreate}>Add your first address</Button>}
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {rows.map((address) => (
              <div key={address.id} className="rounded-xl border border-forest-100 bg-white p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="flex items-center gap-2 font-semibold text-forest-900">
                      {address.label || 'Address'}
                      {address.is_default && <Badge tone="success">Default</Badge>}
                    </p>
                    <p className="mt-1 text-sm text-forest-700">{address.recipient_name}</p>
                    <p className="text-xs text-forest-500">{address.phone}</p>
                  </div>
                  <MapPin size={18} className="shrink-0 text-forest-400" aria-hidden="true" />
                </div>
                <p className="mt-3 whitespace-pre-line text-sm text-forest-600">{address.full_address}</p>
                <div className="mt-4 flex flex-wrap gap-2 border-t border-forest-100 pt-3">
                  {!address.is_default && (
                    <Button variant="secondary" icon={Star} onClick={() => makeDefault(address)}>
                      Make default
                    </Button>
                  )}
                  <Button variant="ghost" icon={Pencil} onClick={() => openEdit(address)}>
                    Edit
                  </Button>
                  <Button variant="ghost" icon={Trash2} className="text-red-600" onClick={() => setRemoving(address)}>
                    Remove
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal
        open={Boolean(editing)}
        title={editing === 'new' ? 'Add delivery address' : 'Edit delivery address'}
        onClose={() => setEditing(null)}
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
            <Button type="submit" form="address-form" loading={busy}>
              {editing === 'new' ? 'Save address' : 'Save changes'}
            </Button>
          </>
        }
      >
        <form id="address-form" className="grid gap-4 sm:grid-cols-2" onSubmit={save} noValidate>
          <FormErrors errors={errors} />
          <Field label="Label" htmlFor="addr-label" error={errors.label} hint="Home, farm gate, warehouse…">
            <TextInput id="addr-label" value={form.label} onChange={update('label')} error={errors.label} />
          </Field>
          <Field label="Recipient name" htmlFor="addr-recipient" error={errors.recipient_name} required>
            <TextInput id="addr-recipient" value={form.recipient_name} onChange={update('recipient_name')} error={errors.recipient_name} required />
          </Field>
          <Field label="Phone" htmlFor="addr-phone" error={errors.phone} hint="7-15 digits; used by the delivery contact only." required>
            <TextInput id="addr-phone" value={form.phone} onChange={update('phone')} error={errors.phone} inputMode="tel" required />
          </Field>
          <Field label="PIN code" htmlFor="addr-pincode" error={errors.pincode}>
            <TextInput id="addr-pincode" value={form.pincode} onChange={update('pincode')} error={errors.pincode} inputMode="numeric" maxLength={6} />
          </Field>
          <Field label="Address line 1" htmlFor="addr-line1" error={errors.line1} className="sm:col-span-2" required>
            <TextInput id="addr-line1" value={form.line1} onChange={update('line1')} error={errors.line1} required />
          </Field>
          <Field label="Address line 2" htmlFor="addr-line2" error={errors.line2} className="sm:col-span-2">
            <TextInput id="addr-line2" value={form.line2} onChange={update('line2')} error={errors.line2} />
          </Field>
          <Field label="City / village" htmlFor="addr-city" error={errors.city} required>
            <TextInput id="addr-city" value={form.city} onChange={update('city')} error={errors.city} required />
          </Field>
          <Field label="State" htmlFor="addr-state" error={errors.state} required>
            <TextInput id="addr-state" value={form.state} onChange={update('state')} error={errors.state} required />
          </Field>
          <label className="flex items-center gap-2 text-sm text-forest-700 sm:col-span-2">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-forest-300 text-forest-700"
              checked={form.is_default}
              onChange={(event) => setForm((value) => ({ ...value, is_default: event.target.checked }))}
            />
            Use this as my default delivery address
          </label>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(removing)}
        title="Remove this address?"
        message={removing ? `${removing.label || 'This address'} will no longer be offered at checkout. Orders already placed keep their recorded snapshot.` : ''}
        confirmLabel="Remove address"
        loading={busy}
        onConfirm={remove}
        onCancel={() => setRemoving(null)}
      />
    </div>
  )
}
