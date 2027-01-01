import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Ban,
  CalendarDays,
  CheckCircle2,
  CircleDollarSign,
  ClipboardList,
  Hourglass,
  PackageCheck,
  Store,
  Warehouse,
  XCircle,
} from 'lucide-react'
import { storageBookings } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  LinkButton,
  Loading,
  PageHeader,
  Select,
  StatCard,
  Table,
  Tabs,
} from '../../components/ui'
import { dateOnly, errorMessage, money, num } from '../../utils/format'

/** StorageBooking.Status — the values `?status=` accepts. */
const STATUSES = [
  { value: 'requested', label: 'Requested' },
  { value: 'approved', label: 'Approved' },
  { value: 'stored', label: 'Stored' },
  { value: 'released', label: 'Released' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'cancelled', label: 'Cancelled' },
]

const TABS = [
  { value: 'sites', label: 'Deposits at my sites' },
  { value: 'mine', label: 'My deposits' },
]

/** Legal moves per row, exactly as warehouse/services.py TRANSITIONS + its permission checks allow. */
const OPERATOR_ACTIONS = { requested: ['approve', 'reject'], approved: ['check_in'], stored: ['release'] }
const DEPOSITOR_ACTIONS = { requested: ['cancel'], approved: ['cancel'] }

const RUN_LABELS = {
  approve: 'Deposit approved — the space is now held and other requests are measured against it.',
  reject: 'Deposit request rejected. The depositor has been notified.',
  check_in: 'Load checked in as stored. The depositor has been notified.',
  cancel: 'Deposit cancelled. The site owner has been notified.',
}

const BADGE_TONES = {
  requested: 'warning',
  approved: 'info',
  stored: 'success',
  released: 'neutral',
  rejected: 'danger',
  cancelled: 'danger',
}

function BookingStatus({ booking }) {
  return <Badge tone={BADGE_TONES[booking.status] || 'neutral'}>{booking.status_display || booking.status}</Badge>
}

function confirmCopy(booking, action) {
  const at = `${booking.quantity_tonnes} t of ${booking.commodity}`
  if (action === 'reject') {
    return {
      title: `Reject ${booking.depositor_username}'s request?`,
      message: `${at} at ${booking.facility_name}. The depositor is notified and the request is closed for good.`,
      label: 'Reject request',
    }
  }
  if (action === 'cancel') {
    return {
      title: `Cancel your deposit of ${booking.commodity}?`,
      message: `${at} at ${booking.facility_name}. The site owner is notified and the space is freed. Once a load has been checked in as stored, only the operator can close it.`,
      label: 'Cancel deposit',
    }
  }
  return {
    title: `Release ${booking.commodity}?`,
    message: `${at} at ${booking.facility_name}. The server stamps today as the release date and writes the storage days and charges from the deposit date and the site rate. This closes the deposit.`,
    label: 'Release load',
  }
}

export default function StorageBookings() {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const [tab, setTab] = useState(hasWorkspace('warehouse') ? 'sites' : 'mine')
  const [statusFilter, setStatusFilter] = useState('')
  const [busyKey, setBusyKey] = useState(null)
  const [confirm, setConfirm] = useState(null) // { booking, action, title, message, label }
  const [actionError, setActionError] = useState(null) // { id, error } — the server's own refusal

  // The endpoint only ever returns deposits where the caller is the depositor or the site
  // owner (administrators get every row), plus `?status=` as the one supported filter.
  const listRes = useApi(
    () => storageBookings.list({ page_size: 100, status: statusFilter || undefined }),
    [statusFilter],
  )
  const rows = listRes.data?.results ?? []

  const canOperate = hasWorkspace('warehouse')
  const canDeposit = hasWorkspace('farmer')
  // An administrator may act for the site owner — services.py `_facility_manager` permits it —
  // so the operator tab shows every deposit an admin can see, not only their own sites.
  const isAdmin = hasWorkspace('admin')

  const atMySites = useMemo(
    () => (isAdmin ? rows : rows.filter((b) => user && b.facility_owner_username === user.username)),
    [rows, user, isAdmin],
  )
  const myDeposits = useMemo(() => rows.filter((b) => user && b.depositor_username === user.username), [rows, user])
  const visibleRows = tab === 'sites' ? atMySites : myDeposits

  const stats = useMemo(() => {
    const inside = visibleRows.filter((b) => b.status === 'approved' || b.status === 'stored')
    const released = visibleRows.filter((b) => b.status === 'released')
    return {
      waiting: visibleRows.filter((b) => b.status === 'requested').length,
      insideTonnes: inside.reduce((sum, b) => sum + Number(b.quantity_tonnes || 0), 0),
      releasedCount: released.length,
      releasedCharges: released.reduce((sum, b) => sum + Number(b.charges || 0), 0),
    }
  }, [visibleRows])

  /** The service names the endpoint `check_in` but the client helper is `checkIn`. */
  function callAction(booking, action) {
    return storageBookings[action === 'check_in' ? 'checkIn' : action](booking.id)
  }

  function announce(action, updated) {
    if (action === 'release') {
      toast.success(
        `Load released on ${dateOnly(updated.actual_release_date)} — ${updated.storage_days} day(s), charges ${money(
          updated.charges,
        )} recorded by AgriSathi. Payment is settled directly with the depositor.`,
      )
    } else {
      toast.success(RUN_LABELS[action])
    }
  }

  async function runAction(booking, action) {
    setBusyKey(`${booking.id}:${action}`)
    setActionError(null)
    try {
      const updated = await callAction(booking, action)
      announce(action, updated)
      listRes.reload()
    } catch (err) {
      const friendly = err.friendly || { message: errorMessage(err, `Could not ${action} this deposit.`) }
      setActionError({ id: booking.id, booking, error: friendly })
      toast.error(friendly.message)
    } finally {
      setBusyKey(null)
    }
  }

  function askConfirm(booking, action) {
    const copy = confirmCopy(booking, action)
    setConfirm({ booking, action, ...copy })
  }

  async function runConfirmed() {
    setBusyKey(`${confirm.booking.id}:${confirm.action}`)
    try {
      const updated = await callAction(confirm.booking, confirm.action)
      announce(confirm.action, updated)
      setConfirm(null)
      listRes.reload()
    } catch (err) {
      const friendly = err.friendly || { message: errorMessage(err, 'Status change failed.') }
      setActionError({ id: confirm.booking.id, booking: confirm.booking, error: friendly })
      toast.error(friendly.message)
    } finally {
      setBusyKey(null)
    }
  }

  // Neither workspace: there is no side of the transaction this account is expected to run,
  // but the API still returns any deposit tied to it, so the lists stay visible.
  const noWorkspace = !canOperate && !canDeposit && !isAdmin

  return (
    <div>
      <PageHeader
        title="Storage Deposits"
        description="Two sides of the same deposit: decide, check in and release the loads at your own sites, or track and cancel the ones you placed. Charges are computed by the server when a load is released."
        breadcrumbs={[{ label: 'Home', to: '/dashboard' }, { label: 'Storage Deposits' }]}
        actions={
          <LinkButton to="/storage/market" variant="secondary" icon={Store}>
            Find storage
          </LinkButton>
        }
      />

      {noWorkspace ? (
        <div className="mb-4 rounded-xl border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700">
          <p>
            Your account holds neither the <span className="font-semibold">Warehouse Operator</span> nor the{' '}
            <span className="font-semibold">Farmer</span> workspace, so there is no side of this transaction for
            you to run: the first tab is for deposits at sites you own, the second for deposits you placed.
          </p>
          <p className="mt-1.5 text-xs text-forest-500">
            Any deposit already tied to your account is still listed below — the server lets a site owner decide
            and a depositor cancel regardless of which workspace buttons this page shows, and it refuses a new
            deposit request without the Farmer workspace.{' '}
            <Link to="/storage/market" className="link">
              Browse storage sites
            </Link>{' '}
            or ask for a workspace on{' '}
            <Link to="/profile" className="link">
              your profile
            </Link>
            .
          </p>
        </div>
      ) : null}

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label={tab === 'sites' ? 'Deposits at my sites' : 'Deposits I placed'}
          value={listRes.loading ? '…' : visibleRows.length}
          icon={ClipboardList}
        />
        <StatCard label="Awaiting a decision" value={listRes.loading ? '…' : stats.waiting} icon={Hourglass} tone="harvest" />
        <StatCard
          label="Tonnes occupying space"
          value={listRes.loading ? '…' : num(stats.insideTonnes)}
          icon={Warehouse}
          hint="Approved and stored loads only"
        />
        <StatCard
          label="Charges on released loads"
          value={listRes.loading ? '…' : money(stats.releasedCharges, { compact: true })}
          icon={CircleDollarSign}
          tone="earth"
          hint={`${stats.releasedCount} released · figures written by the server, no payment taken`}
        />
      </div>

      <Card title="Deposit records">
        <Tabs tabs={TABS} active={tab} onChange={setTab} />

        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Status" htmlFor="sb-status-filter">
            <Select
              id="sb-status-filter"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              placeholder="All statuses"
              options={STATUSES}
            />
          </Field>
          {isAdmin && tab === 'sites' ? (
            <p className="self-end text-xs text-forest-500">
              Your account is an AgriSathi administrator, so this tab shows every deposit the API returns and
              lets you decide for the site owner.
            </p>
          ) : null}
          {!canOperate && !isAdmin && tab === 'sites' ? (
            <p className="self-end text-xs text-forest-500">
              You own no storage site, so this tab stays empty. Open the storage market to place a deposit of
              your own under <span className="font-semibold">My deposits</span>.
            </p>
          ) : null}
          {!canDeposit && tab === 'mine' ? (
            <p className="self-end text-xs text-forest-500">
              Placing a deposit needs the Farmer workspace; the server refuses the request without it.
            </p>
          ) : null}
        </div>

        {actionError ? (
          <div className="mb-4">
            <ErrorState compact error={actionError.error} onRetry={() => setActionError(null)} />
            <p className="mt-1 text-xs text-forest-500">
              Deposit #{actionError.id}: {actionError.booking?.quantity_tonnes} t of {actionError.booking?.commodity} at{' '}
              {actionError.booking?.facility_name} (deposit {dateOnly(actionError.booking?.deposit_date)}). Nothing
              changed — the refusal above is the server&apos;s own words. Reload the list to see the status it still
              holds.
            </p>
          </div>
        ) : null}

        {listRes.loading ? (
          <Loading label="Loading deposits…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : visibleRows.length === 0 ? (
          <EmptyState
            icon={PackageCheck}
            title={tab === 'sites' ? 'No deposits at your sites' : 'You have not deposited anything'}
            message={
              tab === 'sites'
                ? 'Requests farmers send to your sites appear here for you to approve, check in and release. Nothing is holding space until you approve it.'
                : 'Find a site with free capacity on the storage market and send a deposit request. The operator decides, then checks the load in.'
            }
            action={
              <LinkButton to="/storage/market" variant="secondary">
                Browse storage sites
              </LinkButton>
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'commodity',
                header: 'Deposit',
                render: (b) => (
                  <div>
                    <p className="font-semibold text-forest-900">{b.commodity}</p>
                    <p className="text-xs text-forest-500">
                      {tab === 'sites' ? `From ${b.depositor_username}` : `At ${b.facility_name}`}
                      {tab === 'sites' ? ` · ${b.facility_name}` : ` · operator ${b.facility_owner_username}`}
                    </p>
                    <p className="text-xs text-forest-400">
                      {b.facility_state ? `${b.facility_state} · ` : ''}requested {dateOnly(b.created_at)}
                    </p>
                  </div>
                ),
              },
              {
                key: 'quantity_tonnes',
                header: 'Tonnes',
                align: 'right',
                render: (b) => `${num(b.quantity_tonnes)} t`,
              },
              { key: 'deposit_date', header: 'Deposit', render: (b) => dateOnly(b.deposit_date) },
              {
                key: 'release',
                header: 'Release',
                render: (b) => (
                  <div>
                    <p>{b.actual_release_date ? `Actual ${dateOnly(b.actual_release_date)}` : `Expected ${dateOnly(b.expected_release_date)}`}</p>
                    {b.actual_release_date && b.expected_release_date ? (
                      <p className="text-xs text-forest-500">expected {dateOnly(b.expected_release_date)}</p>
                    ) : null}
                  </div>
                ),
              },
              {
                key: 'charges',
                header: 'Days / charges',
                align: 'right',
                render: (b) =>
                  b.storage_days == null && b.charges == null ? (
                    <span className="text-sm text-forest-400">Written at release</span>
                  ) : (
                    <div>
                      <p>{b.storage_days == null ? '—' : `${num(b.storage_days, 0)} day(s)`}</p>
                      <p className="text-xs text-forest-500">{b.charges == null ? '—' : money(b.charges)}</p>
                    </div>
                  ),
              },
              { key: 'status', header: 'Status', render: (b) => <BookingStatus booking={b} /> },
              {
                key: 'message',
                header: 'Message',
                render: (b) =>
                  b.message ? (
                    <span className="line-clamp-2 max-w-xs text-sm text-forest-600">{b.message}</span>
                  ) : (
                    <span className="text-sm text-forest-400">—</span>
                  ),
              },
            ]}
            rows={visibleRows}
            actions={(b) => {
              const allowed = tab === 'sites' ? OPERATOR_ACTIONS[b.status] : DEPOSITOR_ACTIONS[b.status]
              if (!allowed?.length) {
                return (
                  <span className="text-xs text-forest-400">
                    {b.status === 'stored' && tab === 'mine'
                      ? 'Checked in — only the operator can release it'
                      : b.status === 'released'
                        ? 'Closed'
                        : '—'}
                  </span>
                )
              }
              const controls = allowed.map((action) => {
                const busy = busyKey === `${b.id}:${action}`
                if (action === 'approve') {
                  return (
                    <Button
                      key={action}
                      variant="secondary"
                      icon={CheckCircle2}
                      loading={busy}
                      disabled={Boolean(busyKey) && !busy}
                      onClick={() => runAction(b, action)}
                    >
                      Approve
                    </Button>
                  )
                }
                if (action === 'check_in') {
                  return (
                    <Button
                      key={action}
                      icon={CalendarDays}
                      loading={busy}
                      disabled={Boolean(busyKey) && !busy}
                      onClick={() => runAction(b, action)}
                    >
                      Check in
                    </Button>
                  )
                }
                return (
                  <Button
                    key={action}
                    variant={action === 'release' ? 'primary' : 'danger'}
                    icon={action === 'release' ? PackageCheck : action === 'reject' ? XCircle : Ban}
                    loading={busy}
                    disabled={Boolean(busyKey) && !busy}
                    onClick={() => askConfirm(b, action)}
                  >
                    {action === 'release' ? 'Release' : action === 'reject' ? 'Reject' : 'Cancel'}
                  </Button>
                )
              })
              return <span className="inline-flex flex-wrap justify-end gap-1.5">{controls}</span>
            }}
          />
        )}
      </Card>

      <p className="mt-4 rounded-xl border border-forest-100 bg-white px-4 py-3 text-xs leading-relaxed text-forest-500 shadow-card">
        Approval re-checks the space in the database, so two requests approved one after the other can fail
        if only one fits — that refusal is the server&apos;s own message, shown above. Storage days and charges
        appear only after release, because AgriSathi computes them then (site rate × tonnes × days from the
        deposit date) and writes them into the record; no weighbridge reading and no payment is involved.
        Buttons mirror the legal transitions, but Django decides who may use them.
      </p>

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.title}
        message={confirm?.message}
        confirmLabel={confirm?.label}
        loading={Boolean(confirm) && busyKey === `${confirm.booking.id}:${confirm.action}`}
        onConfirm={runConfirmed}
        onCancel={() => setConfirm(null)}
      />
    </div>
  )
}
