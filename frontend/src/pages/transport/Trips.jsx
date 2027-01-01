import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRightLeft,
  Ban,
  CalendarCheck,
  CheckCircle2,
  Hourglass,
  Navigation,
  PackageCheck,
  Truck,
  XCircle,
} from 'lucide-react'
import { transportRequests, vehicles } from '../../services'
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
  StatusBadge,
  Table,
  Tabs,
} from '../../components/ui'
import { dateOnly, errorMessage, money, num } from '../../utils/format'

const TRIP_STATUSES = [
  { value: 'requested', label: 'Requested' },
  { value: 'accepted', label: 'Accepted' },
  { value: 'in_transit', label: 'In transit' },
  { value: 'delivered', label: 'Delivered' },
  { value: 'cancelled', label: 'Cancelled' },
  { value: 'rejected', label: 'Rejected' },
]

const TABS = [
  { value: 'fleet', label: 'Requests on my vehicles' },
  { value: 'raised', label: 'Trips I raised' },
]

const ACTION_LABELS = {
  accept: 'Trip accepted — the requester has been notified.',
  reject: 'Trip request rejected.',
  start: 'Trip is on the road (in transit).',
  deliver: 'Trip marked delivered.',
  cancel: 'Trip cancelled.',
}

function RouteCell({ trip }) {
  return (
    <div className="min-w-0">
      <p className="truncate text-sm font-medium text-forest-800">{trip.pickup_location}</p>
      <p className="flex items-center gap-1 text-xs text-forest-500">
        <ArrowRightLeft size={12} aria-hidden="true" />
        <span className="truncate">{trip.drop_location}</span>
      </p>
      {trip.distance_km ? <p className="text-xs text-forest-500">{num(trip.distance_km)} km stated</p> : null}
    </div>
  )
}

function DatesCell({ trip }) {
  return (
    <div>
      <p>{dateOnly(trip.pickup_date)}</p>
      <p className="text-xs text-forest-500">
        {trip.delivery_by ? `deliver by ${dateOnly(trip.delivery_by)}` : 'no delivery date given'}
      </p>
    </div>
  )
}

export default function TransportTrips() {
  const toast = useToast()
  const { user, hasWorkspace } = useAuth()
  const [tab, setTab] = useState('fleet')
  const [statusFilter, setStatusFilter] = useState('')
  const [vehicleFilter, setVehicleFilter] = useState('')
  const [busyKey, setBusyKey] = useState(null)
  const [confirm, setConfirm] = useState(null)
  const [actionError, setActionError] = useState(null)

  const isTransporter = hasWorkspace('transporter')
  const canRaiseTrip = hasWorkspace('farmer') || hasWorkspace('buyer') || isTransporter
  // The endpoint only ever returns rows the caller is a party to (plus everything, to a
  // platform administrator), so nobody outside these workspaces has a side to act on.
  const holdsASide = isTransporter || canRaiseTrip

  const listRes = useApi(
    () =>
      transportRequests.list({
        page_size: 100,
        status: statusFilter || undefined,
        vehicle: vehicleFilter || undefined,
      }),
    [statusFilter, vehicleFilter],
    { skip: !holdsASide },
  )

  const myVehiclesRes = useApi(() => vehicles.list({ mine: '1', page_size: 100 }), [], {
    skip: !isTransporter,
  })

  const rows = listRes.data?.results ?? []
  const onMyVehicles = useMemo(
    () => rows.filter((t) => user && t.owner_username === user.username),
    [rows, user],
  )
  const iRaised = useMemo(
    () => rows.filter((t) => user && t.requester_username === user.username),
    [rows, user],
  )
  const visibleRows = tab === 'fleet' ? onMyVehicles : iRaised

  const stats = useMemo(
    () => ({
      total: visibleRows.length,
      waiting: visibleRows.filter((t) => t.status === 'requested').length,
      running: visibleRows.filter((t) => t.status === 'accepted' || t.status === 'in_transit').length,
      delivered: visibleRows.filter((t) => t.status === 'delivered').length,
    }),
    [visibleRows],
  )

  async function perform(trip, action) {
    setBusyKey(`${trip.id}:${action}`)
    setActionError(null)
    try {
      await transportRequests[action](trip.id)
      toast.success(ACTION_LABELS[action])
      listRes.reload()
      return true
    } catch (err) {
      const friendly = err.friendly || { message: errorMessage(err, `Could not ${action} the trip.`) }
      setActionError({ id: trip.id, trip, error: friendly })
      toast.error(friendly.message)
      return false
    } finally {
      setBusyKey(null)
    }
  }

  function askConfirm(trip, action) {
    setConfirm({
      trip,
      action,
      title: action === 'reject' ? `Reject the request for ${trip.vehicle_name}?` : `Cancel this trip?`,
      message:
        action === 'reject'
          ? `${trip.requester_username} will be told you cannot carry ${trip.cargo}. This cannot be undone.`
          : `${trip.owner_username} will be told you no longer need the load carried. A trip already on the road cannot be cancelled.`,
    })
  }

  async function runConfirmed() {
    if (await perform(confirm.trip, confirm.action)) setConfirm(null)
  }

  if (!holdsASide) {
    return (
      <div>
        <PageHeader
          title="Transport Trips"
          description="Trip requests on the vehicles you own, and the trips you have booked on somebody else’s vehicle."
          breadcrumbs={[
            { label: 'Home', to: '/dashboard' },
            ...(isTransporter ? [{ label: 'Transport', to: '/transport' }] : []),
            { label: 'Trips' },
          ]}
        />
        <Card title="No side of a transport trip is yours">
          <EmptyState
            icon={Truck}
            title="Your account is neither a vehicle owner nor a trip requester"
            message="This screen lists the trips where you are the vehicle owner (transporter workspace) or the one who raised the request (farmer, buyer or transporter). Your account holds none of those, so there is nothing to accept, send off or cancel. The transport market is browsable by anyone signed in."
            action={
              <span className="flex flex-wrap justify-center gap-2">
                <LinkButton to="/transport/market" variant="secondary" icon={Truck}>
                  Transport market
                </LinkButton>
                <LinkButton to="/help" variant="ghost">
                  Ask support
                </LinkButton>
              </span>
            }
          />
        </Card>
      </div>
    )
  }

  return (
    <div>
      <PageHeader
        title="Transport Trips"
        description="Both sides of the transport workflow. The vehicle owner accepts, sends off and delivers; only the requester can cancel, and only while the load has not left."
        breadcrumbs={[
          { label: 'Home', to: '/dashboard' },
          ...(isTransporter ? [{ label: 'Transport', to: '/transport' }] : []),
          { label: 'Trips' },
        ]}
        actions={
          <span className="flex flex-wrap gap-2">
            <LinkButton to="/transport/market" variant="secondary" icon={Truck}>
              Transport market
            </LinkButton>
            {isTransporter ? (
              <LinkButton to="/transport/fleet" variant="ghost">
                My fleet
              </LinkButton>
            ) : null}
          </span>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label={tab === 'fleet' ? 'Requests on my vehicles' : 'Trips I raised'}
          value={listRes.loading ? '…' : stats.total}
          icon={CalendarCheck}
        />
        <StatCard label="Awaiting a decision" value={listRes.loading ? '…' : stats.waiting} icon={Hourglass} tone="harvest" />
        <StatCard label="Accepted or on the road" value={listRes.loading ? '…' : stats.running} icon={Navigation} />
        <StatCard label="Delivered" value={listRes.loading ? '…' : stats.delivered} icon={PackageCheck} tone="earth" />
      </div>

      <Card title="Trip records">
        <Tabs
          tabs={TABS}
          active={tab}
          onChange={(next) => {
            setTab(next)
            if (next === 'raised') setVehicleFilter('')
          }}
        />

        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Status" htmlFor="tp-status" hint="The only text filter the trips endpoint takes.">
            <Select
              id="tp-status"
              value={statusFilter}
              placeholder="All statuses"
              options={TRIP_STATUSES}
              onChange={(e) => setStatusFilter(e.target.value)}
            />
          </Field>
          {tab === 'fleet' && isTransporter ? (
            <Field label="Vehicle" htmlFor="tp-vehicle" hint="Narrowed server-side to one of your own vehicles.">
              <Select
                id="tp-vehicle"
                value={vehicleFilter}
                placeholder="Any of my vehicles"
                options={(myVehiclesRes.data?.results ?? []).map((v) => ({
                  value: String(v.id),
                  label: `${v.name} — ${v.registration_no}`,
                }))}
                onChange={(e) => setVehicleFilter(e.target.value)}
              />
            </Field>
          ) : null}
        </div>

        {actionError ? (
          <div className="mb-4">
            <ErrorState compact error={actionError.error} onRetry={() => setActionError(null)} />
            <p className="mt-1 text-xs text-forest-500">
              Trip #{actionError.id}: {actionError.trip.cargo} on {actionError.trip.vehicle_registration},{' '}
              {dateOnly(actionError.trip.pickup_date)} — the server still reports it as{' '}
              {actionError.trip.status_display}. The status machine lives in Django, so a move it refuses
              stays refused however the row is displayed here.{' '}
              <button type="button" className="link" onClick={listRes.reload}>
                Reload trips
              </button>
            </p>
          </div>
        ) : null}

        {listRes.loading ? (
          <Loading label="Loading trips…" />
        ) : listRes.error ? (
          <ErrorState error={listRes.error} onRetry={listRes.reload} />
        ) : visibleRows.length === 0 ? (
          <EmptyState
            icon={CalendarCheck}
            title={tab === 'fleet' ? 'No trip request on your vehicles' : 'You have not raised a trip'}
            message={
              tab === 'fleet'
                ? 'When someone books a trip on one of your vehicles it appears here for you to accept or reject.'
                : 'Find a vehicle on the transport market and send a trip request; the owner then confirms it.'
            }
            action={
              tab === 'fleet' ? (
                <Link to="/transport/market" className="link">
                  Open the transport market
                </Link>
              ) : (
                <LinkButton to="/transport/market" variant="secondary" icon={Truck}>
                  Book a vehicle
                </LinkButton>
              )
            }
          />
        ) : (
          <Table
            columns={[
              {
                key: 'cargo',
                header: 'Cargo',
                render: (t) => (
                  <div className="min-w-0">
                    <p className="font-semibold text-forest-900">{t.cargo}</p>
                    <p className="text-xs text-forest-500">
                      {tab === 'fleet'
                        ? `${t.requester_username} wants it carried`
                        : `Vehicle of ${t.owner_username}`}
                    </p>
                    {t.message ? (
                      <p className="mt-0.5 line-clamp-2 max-w-xs text-xs text-forest-500">{t.message}</p>
                    ) : null}
                  </div>
                ),
              },
              {
                key: 'vehicle_registration',
                header: 'Vehicle',
                render: (t) => (
                  <div>
                    <p className="text-sm">{t.vehicle_name}</p>
                    <p className="text-xs text-forest-500">{t.vehicle_registration}</p>
                  </div>
                ),
              },
              { key: 'route', header: 'Route', render: (t) => <RouteCell trip={t} /> },
              { key: 'dates', header: 'Dates', render: (t) => <DatesCell trip={t} /> },
              { key: 'quantity_tonnes', header: 'Load', align: 'right', render: (t) => `${num(t.quantity_tonnes)} t` },
              {
                key: 'quoted_cost',
                header: 'Quoted cost',
                align: 'right',
                render: (t) => (
                  <div>
                    <p>{money(t.quoted_cost)}</p>
                    <p className="text-xs text-forest-500">snapshot on the trip</p>
                  </div>
                ),
              },
              { key: 'status', header: 'Status', render: (t) => <StatusBadge status={t.status} /> },
              { key: 'created_at', header: 'Raised', render: (t) => dateOnly(t.created_at) },
            ]}
            rows={visibleRows}
            actions={(t) => {
              const busy = (action) => busyKey === `${t.id}:${action}`
              const waitingForOthers = Boolean(busyKey)
              const ownerSide = tab === 'fleet' && user && t.owner_username === user.username
              const requesterSide = tab === 'raised' && user && t.requester_username === user.username
              const controls = []
              if (ownerSide && t.status === 'requested') {
                controls.push(
                  <Button key="accept" variant="secondary" icon={CheckCircle2} loading={busy('accept')} disabled={waitingForOthers} onClick={() => perform(t, 'accept')}>
                    Accept
                  </Button>,
                  <Button key="reject" variant="danger" icon={XCircle} loading={busy('reject')} disabled={waitingForOthers} onClick={() => askConfirm(t, 'reject')}>
                    Reject
                  </Button>,
                )
              }
              if (ownerSide && t.status === 'accepted') {
                controls.push(
                  <Button key="start" icon={Navigation} loading={busy('start')} disabled={waitingForOthers} onClick={() => perform(t, 'start')}>
                    Send off
                  </Button>,
                )
              }
              if (ownerSide && t.status === 'in_transit') {
                controls.push(
                  <Button key="deliver" icon={PackageCheck} loading={busy('deliver')} disabled={waitingForOthers} onClick={() => perform(t, 'deliver')}>
                    Mark delivered
                  </Button>,
                )
              }
              if (requesterSide && (t.status === 'requested' || t.status === 'accepted')) {
                controls.push(
                  <Button key="cancel" variant="danger" icon={Ban} loading={busy('cancel')} disabled={waitingForOthers} onClick={() => askConfirm(t, 'cancel')}>
                    Cancel
                  </Button>,
                )
              }
              if (controls.length) return <span className="inline-flex flex-wrap justify-end gap-1.5">{controls}</span>
              if (requesterSide && t.status === 'in_transit') {
                return <Badge tone="info">On the road — cancelling is closed</Badge>
              }
              return <Badge>—</Badge>
            }}
          />
        )}

        <p className="mt-4 text-xs leading-relaxed text-forest-500">
          The buttons above mirror the only moves Django allows: requested → accepted or rejected by the
          vehicle owner, or cancelled by the requester; accepted → on the road by the owner, or cancelled
          by the requester; in transit → delivered by the owner. Delivered, cancelled and rejected are
          final. Nothing here is money: the quoted cost is the tariff snapshot taken when the request was
          created, and the two parties settle directly.
        </p>
      </Card>

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.title}
        message={confirm?.message}
        confirmLabel={confirm?.action === 'reject' ? 'Reject request' : 'Cancel trip'}
        loading={Boolean(confirm) && busyKey === `${confirm.trip.id}:${confirm.action}`}
        onConfirm={runConfirmed}
        onCancel={() => setConfirm(null)}
      />
    </div>
  )
}
