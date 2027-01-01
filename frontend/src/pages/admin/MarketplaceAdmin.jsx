import { useState } from 'react'
import { Ban, Coins, Package, RotateCcw, Scale, ShoppingCart, Wrench } from 'lucide-react'
import { adminpanel } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useList } from '../../hooks/useList'
import { useAdminAccess } from '../../hooks/useAdmin'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ErrorState,
  Loading,
  PageHeader,
  Pagination,
  Select,
  StatCard,
  StatusBadge,
  Table,
  Tabs,
  TextInput,
} from '../../components/ui'
import ReasonDialog from './ReasonDialog'
import { dateOnly, dateTime, money, num, relativeTime } from '../../utils/format'

function ListingsTab({ options, onChanged }) {
  const toast = useToast()
  const list = useList((p) => adminpanel.listings(p), { pageSize: 25 })
  const [dialog, setDialog] = useState(null)

  async function act(reason) {
    const result = await adminpanel.listingAction(dialog.row.id, { action: dialog.action, reason })
    toast.success(result.listing.note || 'Recorded.')
    setDialog(null)
    list.reload()
    onChanged()
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <TextInput
          aria-label="Search listings"
          placeholder="Crop, seller or place…"
          value={list.search}
          onChange={(e) => list.setSearch(e.target.value)}
        />
        <Select
          aria-label="Filter listings by state on the market"
          value={list.filters.status ?? ''}
          onChange={(e) => list.setFilter('status', e.target.value)}
          placeholder="Any listing state"
          options={[{ value: '', label: 'Any listing state' }, ...(options?.listing_statuses || [])]}
        />
        <TextInput
          aria-label="Filter listings by seller account"
          placeholder="Seller account…"
          value={list.filters.seller ?? ''}
          onChange={(e) => list.setFilter('seller', e.target.value)}
        />
        <TextInput
          aria-label="Filter listings by state region"
          placeholder="State…"
          value={list.filters.state ?? ''}
          onChange={(e) => list.setFilter('state', e.target.value)}
        />
      </div>

      {list.loading ? (
        <Loading label="Reading the marketplace…" rows={5} />
      ) : list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : (
        <Table
          columns={[
            {
              key: 'crop_name',
              header: 'Listing',
              render: (row) => (
                <div>
                  <p className="font-semibold">
                    {row.crop_name}
                    {row.variety ? ` · ${row.variety}` : ''}
                  </p>
                  <p className="text-xs text-forest-400">
                    {row.location || 'no place'} {row.state ? `· ${row.state}` : ''} · listed{' '}
                    {relativeTime(row.created_at)}
                  </p>
                </div>
              ),
            },
            { key: 'seller_username', header: 'Seller' },
            {
              key: 'quantity',
              header: 'Offer',
              align: 'right',
              render: (row) => (
                <div>
                  <p className="font-semibold">
                    {num(row.quantity)} {row.unit} @ {money(row.price_per_unit)}
                  </p>
                  <p className="text-xs text-forest-400">
                    {row.harvest_date ? `harvest ${dateOnly(row.harvest_date)}` : 'no harvest date'}
                  </p>
                </div>
              ),
            },
            {
              key: 'order_count',
              header: 'Orders taken',
              align: 'right',
              render: (row) => (
                <div>
                  <p className="font-semibold">{row.order_count}</p>
                  <p className="text-xs text-forest-400">{money(row.order_value || 0)}</p>
                </div>
              ),
            },
            { key: 'status', header: 'State', render: (row) => <StatusBadge status={row.status} /> },
          ]}
          rows={list.rows}
          emptyMessage="No listing matches these filters."
          actions={(row) =>
            row.status === 'removed' ? (
              <Button
                variant="secondary"
                icon={RotateCcw}
                onClick={() =>
                  setDialog({
                    row,
                    action: 'restore',
                    title: `Put “${row.crop_name}” back on the market`,
                    tone: 'primary',
                    hint: 'The seller record is untouched, so restoring simply makes it visible again. Sold-out listings stay closed.',
                  })
                }
              >
                Restore
              </Button>
            ) : (
              <Button
                variant="danger"
                icon={Ban}
                onClick={() =>
                  setDialog({
                    row,
                    action: 'remove',
                    title: `Remove “${row.crop_name}” by ${row.seller_username}`,
                    tone: 'danger',
                    hint: 'The listing disappears from the market. Nothing is deleted - the seller’s record, its orders and its history all stay, and the seller is notified with your reason.',
                  })
                }
              >
                Remove
              </Button>
            )
          }
        />
      )}
      <Pagination
        page={list.page}
        next={list.next}
        previous={list.previous}
        onPage={list.setPage}
        count={list.count}
      />

      {dialog ? (
        <ReasonDialog
          open
          title={dialog.title}
          hint={dialog.hint}
          tone={dialog.tone}
          confirmLabel={dialog.action === 'remove' ? 'Remove listing' : 'Restore listing'}
          onCancel={() => setDialog(null)}
          onSubmit={act}
        />
      ) : null}
    </div>
  )
}

function OrdersTab({ options, onChanged }) {
  const toast = useToast()
  const list = useList((p) => adminpanel.orders(p), { pageSize: 25 })
  const [dialog, setDialog] = useState(null)

  async function cancel(reason) {
    const result = await adminpanel.cancelOrder(dialog.row.id, { reason })
    toast.success(result.order.payment_note || 'Order cancelled.')
    setDialog(null)
    list.reload()
    onChanged()
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <TextInput
          aria-label="Search orders"
          placeholder="Crop, buyer or seller…"
          value={list.search}
          onChange={(e) => list.setSearch(e.target.value)}
        />
        <Select
          aria-label="Filter orders by state"
          value={list.filters.status ?? ''}
          onChange={(e) => list.setFilter('status', e.target.value)}
          placeholder="Any order state"
          options={[{ value: '', label: 'Any order state' }, ...(options?.order_statuses || [])]}
        />
        <TextInput
          aria-label="Filter orders by buyer"
          placeholder="Buyer account…"
          value={list.filters.buyer ?? ''}
          onChange={(e) => list.setFilter('buyer', e.target.value)}
        />
        <TextInput
          aria-label="Filter orders by seller"
          placeholder="Seller account…"
          value={list.filters.seller ?? ''}
          onChange={(e) => list.setFilter('seller', e.target.value)}
        />
      </div>

      {list.loading ? (
        <Loading label="Reading orders…" rows={5} />
      ) : list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : (
        <Table
          columns={[
            {
              key: 'id',
              header: 'Order',
              render: (row) => (
                <div>
                  <p className="font-semibold">#{row.id} · {row.crop_name}</p>
                  <p className="text-xs text-forest-400">placed {relativeTime(row.created_at)}</p>
                </div>
              ),
            },
            {
              key: 'buyer_username',
              header: 'Between',
              render: (row) => (
                <div>
                  <p>{row.buyer_username}</p>
                  <p className="text-xs text-forest-400">→ {row.seller_username}</p>
                </div>
              ),
            },
            {
              key: 'total',
              header: 'Deal',
              align: 'right',
              render: (row) => (
                <div>
                  <p className="font-semibold">{money(row.total)}</p>
                  <p className="text-xs text-forest-400">
                    {num(row.quantity)} {row.unit} @ {money(row.agreed_unit_price)}
                  </p>
                </div>
              ),
            },
            { key: 'status', header: 'State', render: (row) => <StatusBadge status={row.status} /> },
          ]}
          rows={list.rows}
          emptyMessage="No order matches these filters."
          actions={(row) =>
            ['completed', 'cancelled', 'rejected'].includes(row.status) ? (
              <span className="text-xs text-forest-300">closed</span>
            ) : (
              <Button
                variant="danger"
                icon={Ban}
                onClick={() =>
                  setDialog({
                    row,
                    title: `Cancel order #${row.id} between ${row.buyer_username} and ${row.seller_username}`,
                    hint: 'Both parties are notified with your reason, and the transition is written to the order trail. AgriSathi holds no payment rail, so no money moves and no refund is issued here.',
                  })
                }
              >
                Cancel
              </Button>
            )
          }
        />
      )}
      <Pagination
        page={list.page}
        next={list.next}
        previous={list.previous}
        onPage={list.setPage}
        count={list.count}
      />

      {dialog ? (
        <ReasonDialog
          open
          title={dialog.title}
          hint={dialog.hint}
          confirmLabel="Cancel order"
          onCancel={() => setDialog(null)}
          onSubmit={cancel}
        />
      ) : null}
    </div>
  )
}

function BookingsTab({ options, onChanged }) {
  const toast = useToast()
  const list = useList((p) => adminpanel.bookings(p), { pageSize: 25 })
  const [dialog, setDialog] = useState(null)

  async function cancel(reason) {
    await adminpanel.cancelBooking(dialog.row.id, { reason })
    toast.success('Booking cancelled; both parties were notified with your reason.')
    setDialog(null)
    list.reload()
    onChanged()
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <TextInput
          aria-label="Search bookings"
          placeholder="Machine or renter…"
          value={list.search}
          onChange={(e) => list.setSearch(e.target.value)}
        />
        <Select
          aria-label="Filter bookings by state"
          value={list.filters.status ?? ''}
          onChange={(e) => list.setFilter('status', e.target.value)}
          placeholder="Any booking state"
          options={[{ value: '', label: 'Any booking state' }, ...(options?.booking_statuses || [])]}
        />
        <TextInput
          aria-label="Filter bookings by equipment owner"
          placeholder="Provider account…"
          value={list.filters.owner ?? ''}
          onChange={(e) => list.setFilter('owner', e.target.value)}
        />
      </div>

      {list.loading ? (
        <Loading label="Reading bookings…" rows={5} />
      ) : list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : (
        <Table
          columns={[
            {
              key: 'equipment_name',
              header: 'Machine',
              render: (row) => (
                <div>
                  <p className="font-semibold">{row.equipment_name}</p>
                  <p className="text-xs text-forest-400">owned by {row.equipment_owner}</p>
                </div>
              ),
            },
            { key: 'renter_username', header: 'Renter' },
            {
              key: 'start_date',
              header: 'Window',
              render: (row) => (
                <div>
                  <p>
                    {dateOnly(row.start_date)} → {dateOnly(row.end_date)}
                  </p>
                  <p className="text-xs text-forest-400">{row.days} days</p>
                </div>
              ),
            },
            {
              key: 'quoted_total',
              header: 'Quoted',
              align: 'right',
              render: (row) => money(row.quoted_total),
            },
            { key: 'status', header: 'State', render: (row) => <StatusBadge status={row.status} /> },
          ]}
          rows={list.rows}
          emptyMessage="No booking matches these filters."
          actions={(row) =>
            ['completed', 'cancelled', 'rejected'].includes(row.status) ? (
              <span className="text-xs text-forest-300">closed</span>
            ) : (
              <Button
                variant="danger"
                icon={Ban}
                onClick={() =>
                  setDialog({
                    row,
                    title: `Cancel booking #${row.id} of “${row.equipment_name}”`,
                    hint: 'The provider and the renter are both told, with your reason. No payment is taken or returned by AgriSathi.',
                  })
                }
              >
                Cancel
              </Button>
            )
          }
        />
      )}
      <Pagination
        page={list.page}
        next={list.next}
        previous={list.previous}
        onPage={list.setPage}
        count={list.count}
      />

      {dialog ? (
        <ReasonDialog
          open
          title={dialog.title}
          hint={dialog.hint}
          confirmLabel="Cancel booking"
          onCancel={() => setDialog(null)}
          onSubmit={cancel}
        />
      ) : null}
    </div>
  )
}

function DisputesTab() {
  const list = useList((p) => adminpanel.disputes(p), { pageSize: 25 })
  return (
    <div className="space-y-4">
      <p className="text-sm text-forest-600">
        AgriSathi keeps no separate dispute table: a complaint about a trade is a support ticket in
        the order or booking category. This is that queue, read live - the complaint text stays in
        the ticket page and is not copied here.
      </p>
      {list.loading ? (
        <Loading label="Reading complaints…" rows={4} />
      ) : list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : (
        <Table
          columns={[
            {
              key: 'code',
              header: 'Ticket',
              render: (row) => (
                <div>
                  <p className="font-semibold">{row.code}</p>
                  <p className="text-xs text-forest-400">{row.title}</p>
                </div>
              ),
            },
            { key: 'category', header: 'About', render: (row) => <Badge tone="info">{row.category}</Badge> },
            {
              key: 'priority',
              header: 'Priority',
              render: (row) => (
                <Badge tone={row.priority === 'urgent' ? 'danger' : row.priority === 'high' ? 'warning' : 'neutral'}>
                  {row.priority}
                </Badge>
              ),
            },
            { key: 'status', header: 'State', render: (row) => <StatusBadge status={row.status} /> },
            {
              key: 'requester_username',
              header: 'Raised by',
              render: (row) => (
                <div>
                  <p>{row.requester_username}</p>
                  <p className="text-xs text-forest-400">
                    {row.assignee_username ? `with ${row.assignee_username}` : 'unassigned'}
                  </p>
                </div>
              ),
            },
            {
              key: 'reference',
              header: 'Trade reference',
              render: (row) => row.reference || <span className="text-forest-300">none quoted</span>,
            },
            { key: 'created_at', header: 'Opened', render: (row) => dateTime(row.created_at) },
          ]}
          rows={list.rows}
          emptyMessage="No trade complaint is open."
        />
      )}
      <Pagination
        page={list.page}
        next={list.next}
        previous={list.previous}
        onPage={list.setPage}
        count={list.count}
      />
    </div>
  )
}

export default function MarketplaceAdmin() {
  const [tab, setTab] = useState('listings')
  const { options, me, can } = useAdminAccess()
  const summary = useApi(() => adminpanel.marketplaceSummary(), [])

  if (me.loading) return <Loading label="Checking your administrator remits…" rows={4} />
  if (me.error) return <ErrorState error={me.error} onRetry={me.reload} />

  if (!can('can_moderate_catalogue')) {
    return (
      <div className="page-canvas -m-5 space-y-4 p-5 sm:-m-6 sm:p-6">
        <PageHeader
          title="Marketplace management"
          description="Review listings, orders, bookings and complaints."
          breadcrumbs={[{ label: 'Admin' }, { label: 'Marketplace' }]}
        />
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          Moderating the market needs the Operations or Super Admin remit. Your remit covers{' '}
          {(me.data?.remit?.tiers || []).map((t) => t.remit).join('; ') || 'nothing here'}, so these
          actions stay closed - the server refuses them with HTTP 403 either way.
        </div>
      </div>
    )
  }

  const s = summary.data || {}

  return (
    <div className="page-canvas -m-5 space-y-5 p-5 sm:-m-6 sm:space-y-6 sm:p-6">
      <PageHeader
        title="Marketplace management"
        description="What is being sold, which deals are open, which rentals are running and what people are complaining about - with the two actions that keep the market honest: remove a listing and cancel a deal."
        breadcrumbs={[{ label: 'Admin' }, { label: 'Marketplace' }]}
      />

      {summary.error ? <ErrorState error={summary.error} onRetry={summary.reload} compact /> : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Listings live"
          value={`${s.listings_live ?? '—'} of ${s.listings_total ?? '—'}`}
          hint={`${s.listings_removed ?? 0} removed by an administrator`}
          icon={Package}
        />
        <StatCard
          label="Open orders"
          value={s.orders_open ?? '—'}
          hint={`${s.orders_total ?? 0} orders ever · ${money(s.orders_open_value || 0)} quoted`}
          icon={ShoppingCart}
        />
        <StatCard
          label="Open bookings"
          value={s.bookings_open ?? '—'}
          hint={`${s.bookings_total ?? 0} rentals requested`}
          icon={Wrench}
        />
        <StatCard
          label="Record kept"
          value="Nothing deleted"
          hint="Removal hides a listing; the seller’s record and orders stay"
          icon={Scale}
        />
      </div>

      <Card
        title="The market"
        subtitle="Contact details and buyer messages are not shown here - an administrator arbitrates on the record, not the conversation."
      >
        <Tabs
          tabs={[
            { value: 'listings', label: 'Listings' },
            { value: 'orders', label: 'Orders' },
            { value: 'bookings', label: 'Bookings' },
            { value: 'disputes', label: 'Complaints' },
          ]}
          active={tab}
          onChange={setTab}
        />
        {options.error ? <ErrorState error={options.error} onRetry={options.reload} compact /> : null}
        {tab === 'listings' ? (
          <ListingsTab options={options.data} onChanged={summary.reload} />
        ) : tab === 'orders' ? (
          <OrdersTab options={options.data} onChanged={summary.reload} />
        ) : tab === 'bookings' ? (
          <BookingsTab options={options.data} onChanged={summary.reload} />
        ) : (
          <DisputesTab />
        )}
      </Card>

      <div className="flex items-start gap-2 rounded-xl border border-forest-100 bg-cream-100/60 p-4 text-sm text-forest-600">
        <Coins size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
        <p>
          AgriSathi records deals; it does not run a payment gateway. Cancelling an order or a
          booking ends the record and notifies both parties, and any money already exchanged
          between them is settled between them, not by this panel.
        </p>
      </div>
    </div>
  )
}
