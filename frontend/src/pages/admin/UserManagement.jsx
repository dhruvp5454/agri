import { useMemo, useState } from 'react'
import {
  Ban,
  KeyRound,
  RotateCcw,
  ShieldCheck,
  UserCheck,
  UserCog,
  Users,
} from 'lucide-react'
import { adminpanel } from '../../services'
import { useApi } from '../../hooks/useApi'
import { useList } from '../../hooks/useList'
import { useAdminAccess } from '../../hooks/useAdmin'
import { useToast } from '../../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  Checkbox,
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
  Tabs,
  TextInput,
} from '../../components/ui'
import ReasonDialog from './ReasonDialog'
import { dateTime, errorMessage, relativeTime } from '../../utils/format'

const STATE_LABEL = { active: 'Active', suspended: 'Suspended', deactivated: 'Deactivated' }

const VERIFIED_FILTERS = [
  { value: '', label: 'Any verification state' },
  { value: 'pending', label: 'Has a grant awaiting a decision' },
  { value: 'expired', label: 'Has a lapsed credential' },
  { value: 'never_reviewed', label: 'Never reviewed' },
]

const JOINED_WINDOWS = [
  { value: '', label: 'Joined any time' },
  { value: '7', label: 'Joined in the last 7 days' },
  { value: '30', label: 'Joined in the last 30 days' },
  { value: '90', label: 'Joined in the last 90 days' },
]

function languageLabel(options, code) {
  const hit = (options?.languages || []).find((l) => l.value === code)
  return hit ? hit.label : code || '—'
}

function WorkspaceBadges({ roles }) {
  if (!roles?.length) return <span className="text-sm text-forest-300">No workspace</span>
  return (
    <div className="flex flex-wrap gap-1.5">
      {roles.map((grant) => (
        <Badge
          key={grant.id}
          tone={grant.expired ? 'danger' : grant.is_approved ? 'success' : 'warning'}
        >
          {grant.role_label.replace(/_/g, ' ')}
          {grant.expired ? ' · lapsed' : grant.is_approved ? '' : ' · pending'}
        </Badge>
      ))}
    </div>
  )
}

function GrantWorkspaceForm({ options, account, onDone }) {
  const toast = useToast()
  const [role, setRole] = useState('')
  const [note, setNote] = useState('')
  const [approved, setApproved] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const held = new Set((account.grants || []).map((g) => g.role))
  const choices = (options?.workspaces || []).filter((w) => !held.has(w.value))

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await adminpanel.grantWorkspace(account.id, { role, note, approved })
      toast.success(`Granted ${role} to ${account.username}.`)
      onDone()
    } catch (err) {
      setError({ message: errorMessage(err), errors: err.friendly?.errors || {} })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-xl border border-forest-100 p-3">
      <p className="text-sm font-semibold text-forest-800">Give this account a workspace</p>
      {error ? <FormErrors errors={error} /> : null}
      <Field
        label="Workspace"
        htmlFor={`grant-${account.id}`}
        required
        hint="The Administrator workspace is refused unless you hold the Super Admin remit."
      >
        <Select
          id={`grant-${account.id}`}
          value={role}
          onChange={(e) => setRole(e.target.value)}
          options={choices}
          placeholder="Choose a workspace…"
          error={error?.errors?.role}
        />
      </Field>
      <Field label="Note" htmlFor={`note-${account.id}`} hint="Why this workspace fits the account.">
        <TextInput
          id={`note-${account.id}`}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Village field officer, appointed 2026-10…"
        />
      </Field>
      <Checkbox
        id={`approve-${account.id}`}
        label="Mark it approved now (uncheck to leave it in the verification queue)"
        checked={approved}
        onChange={(e) => setApproved(e.target.checked)}
      />
      <div className="flex justify-end">
        <Button type="submit" icon={UserCheck} loading={busy} disabled={!role}>
          Grant workspace
        </Button>
      </div>
    </form>
  )
}

function AccountModal({ accountId, options, can, onClose, onChanged }) {
  const toast = useToast()
  const detail = useApi(() => adminpanel.user(accountId), [accountId])
  const account = detail.data?.account
  const [dialog, setDialog] = useState(null)

  const states = (options?.account_states || []).map((s) => ({
    value: s.value,
    label: s.label,
  }))
  const heldStates = new Set((account?.grants || []).map((g) => g.role))
  const tierChoices = (options?.admin_tiers || []).map((t) => ({ value: t.value, label: t.label }))
  const heldTiers = new Set(account?.admin_tiers || [])

  async function run(action) {
    const result = await action()
    toast.success(result?.meaning || 'Recorded in the trail.')
    setDialog(null)
    detail.reload()
    onChanged()
  }

  return (
    <Modal open title={`${account?.username || 'Account'} — full record`} onClose={onClose} size="lg">
      {detail.error ? <ErrorState error={detail.error} onRetry={detail.reload} /> : null}
      {detail.loading || !account ? (
        <Loading label="Reading the account…" rows={4} />
      ) : (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">Identity</p>
              <p className="mt-1 text-sm font-semibold text-forest-900">
                {account.full_name || account.username}
              </p>
              <p className="text-sm text-forest-600">{account.email}</p>
              <p className="text-sm text-forest-600">
                {account.phone || 'No phone'} · {account.location || 'no village'} ·{' '}
                {account.state || 'no state'}
              </p>
              <p className="text-sm text-forest-600">
                Language {languageLabel(options, account.preferred_language)} · profile{' '}
                {account.profile_completion}% complete
              </p>
            </div>
            <div className="space-y-1.5 text-sm">
              <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
                Access
              </p>
              <p>
                State{' '}
                <StatusBadge status={account.account_state} label={STATE_LABEL[account.account_state]} />
              </p>
              {account.account_state_reason ? (
                <p className="text-xs text-forest-500">
                  “{account.account_state_reason}” — {relativeTime(account.account_state_changed_at)}
                </p>
              ) : null}
              <p>Joined {dateTime(account.date_joined)}</p>
              <p>{account.last_login ? `Last seen ${relativeTime(account.last_login)}` : 'Never signed in'}</p>
              {account.is_superuser ? <Badge tone="warning">Django superuser</Badge> : null}
              {account.admin_tiers?.length ? (
                <p className="text-xs text-forest-500">
                  Remits: {account.admin_tiers.map((t) => t.replace(/_/g, ' ')).join(', ')}
                </p>
              ) : null}
            </div>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
              Workspaces on this account
            </p>
            <Table
              columns={[
                {
                  key: 'role',
                  header: 'Workspace',
                  render: (row) => (
                    <div>
                      <p className="font-semibold">{row.role_label.replace(/_/g, ' ')}</p>
                      <p className="text-xs text-forest-400">
                        {row.note ? row.note : row.granted_by ? `Granted by ${row.granted_by}` : 'No note'}
                      </p>
                    </div>
                  ),
                },
                {
                  key: 'status',
                  header: 'Verification',
                  render: (row) => (
                    <Badge tone={row.expired ? 'danger' : row.is_approved ? 'success' : 'warning'}>
                      {row.expired ? 'credential lapsed' : row.is_approved ? 'approved' : 'awaiting decision'}
                    </Badge>
                  ),
                },
                {
                  key: 'verified_at',
                  header: 'Reviewed',
                  render: (row) =>
                    row.verified_at ? dateTime(row.verified_at) : <span className="text-forest-300">never</span>,
                },
                {
                  key: 'expires_at',
                  header: 'Expires',
                  render: (row) =>
                    row.expires_at ? dateTime(row.expires_at) : <span className="text-forest-300">no expiry</span>,
                },
              ]}
              rows={account.grants}
              emptyMessage="This account holds no workspace."
              actions={
                can('can_manage_accounts')
                  ? (row) => (
                      <Button
                        variant="ghost"
                        icon={Ban}
                        onClick={() =>
                          setDialog({
                            kind: 'revoke',
                            role: row.role,
                            title: `Revoke the ${row.role_label} workspace`,
                            hint: `${account.username} loses that dashboard immediately. If it is their only workspace the server refuses, so change the account state instead.`,
                          })
                        }
                      >
                        Revoke
                      </Button>
                    )
                  : undefined
              }
            />
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
              What this account has produced
            </p>
            <p className="mb-2 text-xs text-forest-500">
              Counts only. Messages, photographs and conversations are not reachable from the admin panel.
            </p>
            <div className="flex flex-wrap gap-2">
              {account.activity.map((row) => (
                <span
                  key={row.label}
                  className="rounded-lg border border-forest-100 bg-cream-100/60 px-2.5 py-1 text-xs text-forest-700"
                >
                  <span className="font-semibold">{row.count}</span> {row.label}
                </span>
              ))}
            </div>
          </div>

          {can('can_manage_accounts') ? (
            <div className="space-y-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-forest-400">
                Administrator actions
              </p>
              <div className="flex flex-wrap gap-2">
                {states
                  .filter((s) => s.value !== account.account_state)
                  .map((s) => (
                    <Button
                      key={s.value}
                      variant={s.value === 'active' ? 'secondary' : 'danger'}
                      icon={s.value === 'active' ? RotateCcw : UserCog}
                      onClick={() =>
                        setDialog({
                          kind: 'state',
                          state: s.value,
                          title: `Set this account to ${s.label.toLowerCase()}`,
                          hint:
                            s.value === 'active'
                              ? 'The account can sign in again. Nothing else changes.'
                              : 'Sign-in is blocked. Records the account produced stay on the platform.',
                        })
                      }
                    >
                      {s.value === 'active' ? 'Reinstate' : s.label}
                    </Button>
                  ))}
              </div>
              <GrantWorkspaceForm
                options={options}
                account={account}
                onDone={() => {
                  detail.reload()
                  onChanged()
                }}
              />
              <p className="text-xs text-forest-400">
                Workspaces already held ({[...heldStates].join(', ') || 'none'}) are not offered again.
              </p>
            </div>
          ) : null}

          {can('can_manage_administrators') ? (
            <div className="space-y-3 rounded-xl border border-forest-100 bg-cream-100/40 p-3">
              <p className="text-sm font-semibold text-forest-800">Administrator remit</p>
              <p className="text-xs text-forest-500">
                Only a Super Admin changes remits. This also hands over the Administrator workspace,
                so the person can sign into this panel.
              </p>
              <div className="flex flex-wrap gap-2">
                {tierChoices.map((t) => (
                  <Button
                    key={t.value}
                    variant={heldTiers.has(t.value) ? 'secondary' : 'primary'}
                    icon={KeyRound}
                    disabled={heldTiers.has(t.value)}
                    onClick={() =>
                      setDialog({
                        kind: 'tier',
                        tier: t.value,
                        title: heldTiers.size
                          ? `Replace this remit with ${t.label}`
                          : `Make ${account.username} a ${t.label}`,
                        hint: (options?.admin_tiers || []).find((x) => x.value === t.value)?.remit,
                      })
                    }
                  >
                    {heldTiers.has(t.value) ? `${t.label} (held)` : t.label}
                  </Button>
                ))}
              </div>
            </div>
          ) : null}

          {dialog ? (
            <ReasonDialog
              open
              title={dialog.title}
              hint={dialog.hint}
              confirmLabel={dialog.kind === 'state' && dialog.state === 'active' ? 'Reinstate' : 'Record it'}
              tone={dialog.kind === 'tier' ? 'primary' : 'danger'}
              onCancel={() => setDialog(null)}
              onSubmit={(reason) =>
                run(() => {
                  if (dialog.kind === 'state') {
                    return adminpanel.setUserState(account.id, { state: dialog.state, reason })
                  }
                  if (dialog.kind === 'revoke') {
                    return adminpanel.revokeWorkspace(account.id, { role: dialog.role, reason })
                  }
                  return adminpanel.assignTier(account.id, { tier: dialog.tier, reason })
                })
              }
            />
          ) : null}
        </div>
      )}
    </Modal>
  )
}

function AccountsTab({ options, can }) {
  const list = useList((p) => adminpanel.users(p), { pageSize: 25 })
  const [openAccount, setOpenAccount] = useState(null)

  const workspaceOptions = [{ value: '', label: 'Any workspace' }, ...(options?.workspaces || [])]
  const stateOptions = [{ value: '', label: 'Any account state' }, ...(options?.account_states || [])]
  const languageOptions = [{ value: '', label: 'Any language' }, ...(options?.languages || [])]

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <TextInput
          aria-label="Search accounts"
          placeholder="Name, account, phone or village…"
          value={list.search}
          onChange={(e) => list.setSearch(e.target.value)}
        />
        <Select
          aria-label="Filter by workspace"
          value={list.filters.role ?? ''}
          onChange={(e) => list.setFilter('role', e.target.value)}
          options={workspaceOptions}
        />
        <Select
          aria-label="Filter by account state"
          value={list.filters.state ?? ''}
          onChange={(e) => list.setFilter('state', e.target.value)}
          options={stateOptions}
        />
        <Select
          aria-label="Filter by verification state"
          value={list.filters.verified ?? ''}
          onChange={(e) => list.setFilter('verified', e.target.value)}
          options={VERIFIED_FILTERS}
        />
        <Select
          aria-label="Filter by language"
          value={list.filters.language ?? ''}
          onChange={(e) => list.setFilter('language', e.target.value)}
          options={languageOptions}
        />
        <Select
          aria-label="Filter by joining date"
          value={list.filters.days ?? ''}
          onChange={(e) => list.setFilter('days', e.target.value)}
          options={JOINED_WINDOWS}
        />
      </div>

      {list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : list.loading ? (
        <Loading label="Reading accounts…" rows={6} />
      ) : (
        <Table
          columns={[
            {
              key: 'username',
              header: 'Account',
              render: (row) => (
                <div>
                  <p className="font-semibold">{row.username}</p>
                  <p className="text-xs text-forest-400">{row.full_name || row.email}</p>
                </div>
              ),
            },
            { key: 'roles', header: 'Workspaces', render: (row) => <WorkspaceBadges roles={row.roles} /> },
            {
              key: 'region',
              header: 'Where',
              render: (row) => (
                <div>
                  <p>{row.location || '—'}</p>
                  <p className="text-xs text-forest-400">{row.region || 'no state recorded'}</p>
                </div>
              ),
            },
            {
              key: 'account_state',
              header: 'State',
              render: (row) => (
                <StatusBadge status={row.account_state} label={STATE_LABEL[row.account_state]} />
              ),
            },
            {
              key: 'date_joined',
              header: 'Joined',
              render: (row) => (
                <div>
                  <p>{dateTime(row.date_joined)}</p>
                  <p className="text-xs text-forest-400">
                    {row.last_login ? `seen ${relativeTime(row.last_login)}` : 'never signed in'}
                  </p>
                </div>
              ),
            },
          ]}
          rows={list.rows}
          actions={(row) => (
            <Button variant="ghost" icon={Users} onClick={() => setOpenAccount(row.id)}>
              Open
            </Button>
          )}
        />
      )}
      <Pagination
        page={list.page}
        next={list.next}
        previous={list.previous}
        onPage={list.setPage}
        count={list.count}
      />

      {openAccount ? (
        <AccountModal
          accountId={openAccount}
          options={options}
          can={can}
          onClose={() => setOpenAccount(null)}
          onChanged={list.reload}
        />
      ) : null}
    </div>
  )
}

function RemitsTab({ options, reloadLists }) {
  const [search, setSearch] = useState('')
  const [dialog, setDialog] = useState(null)
  const toast = useToast()
  const tiers = useApi(() => adminpanel.tiers(), [])
  const candidates = useApi(
    () => adminpanel.users({ role: 'admin', page_size: 100, search: search || undefined }),
    [search],
  )

  const rows = useMemo(
    () =>
      (options?.admin_tiers || []).map((tier) => ({
        key: tier.value,
        label: tier.label,
        remit: tier.remit,
        holders: tiers.data?.holders?.[tier.value] || [],
      })),
    [options, tiers.data],
  )

  async function assign(reason) {
    if (!dialog.tier) throw new Error('Choose a remit first.')
    await adminpanel.assignTier(dialog.account.id, { tier: dialog.tier.value, reason })
    toast.success(`${dialog.account.username} is now a ${dialog.tier.label}.`)
    setDialog(null)
    tiers.reload()
    candidates.reload()
    reloadLists()
  }

  if (tiers.error) return <ErrorState error={tiers.error} onRetry={tiers.reload} />

  return (
    <div className="space-y-4">
      <Table
        columns={[
          {
            key: 'label',
            header: 'Remit',
            render: (row) => (
              <div>
                <p className="font-semibold">{row.label}</p>
                <p className="text-xs text-forest-400">{row.remit}</p>
              </div>
            ),
          },
          {
            key: 'holders',
            header: 'Who holds it',
            render: (row) =>
              row.holders.length ? (
                <div className="flex flex-wrap gap-1.5">
                  {row.holders.map((holder) => (
                    <Badge key={holder.id} tone={holder.expires_at ? 'warning' : 'success'}>
                      {holder.username}
                      {holder.expires_at ? ' · expires' : holder.verified_at ? '' : ' · unreviewed'}
                    </Badge>
                  ))}
                </div>
              ) : (
                <span className="text-sm text-forest-300">Nobody yet</span>
              ),
          },
        ]}
        rows={rows}
        emptyMessage="Django offers no administrator remits."
      />

      <Card
        title="Hand out a remit"
        subtitle="Pick an account below, then say why. Only a Super Admin can reach this table."
      >
        <TextInput
          aria-label="Search administrator accounts"
          placeholder="Search accounts holding the Administrator workspace…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        {candidates.loading ? (
          <Loading label="Reading administrator accounts…" rows={2} />
        ) : (
          <div className="mt-3">
            <Table
              columns={[
                {
                  key: 'username',
                  header: 'Account',
                  render: (row) => (
                    <div>
                      <p className="font-semibold">{row.username}</p>
                      <p className="text-xs text-forest-400">{row.email}</p>
                    </div>
                  ),
                },
                {
                  key: 'roles',
                  header: 'Remits held',
                  render: (row) => <WorkspaceBadges roles={row.roles} />,
                },
              ]}
              rows={candidates.data?.results || []}
              emptyMessage="No administrator accounts match this search."
              actions={(row) => (
                <Button
                  variant="ghost"
                  icon={ShieldCheck}
                  onClick={() => setDialog({ account: row, tier: null })}
                >
                  Assign remit
                </Button>
              )}
            />
          </div>
        )}
      </Card>

      {dialog ? (
        <ReasonDialog
          open
          title={`Set ${dialog.account.username}'s remit`}
          hint="The remit replaces whatever AgriSathi remit this account held. Their other group memberships are left alone."
          confirmLabel="Assign remit"
          tone="primary"
          onCancel={() => setDialog(null)}
          onSubmit={assign}
        >
          <Field label="Remit" htmlFor="remit-choice" required>
            <Select
              id="remit-choice"
              value={dialog.tier?.value || ''}
              onChange={(e) => {
                const tier = (options?.admin_tiers || []).find((t) => t.value === e.target.value)
                setDialog((prev) => ({ ...prev, tier }))
              }}
              options={[
                { value: '', label: 'Choose a remit…' },
                ...(options?.admin_tiers || []).map((t) => ({ value: t.value, label: `${t.label} — ${t.remit}` })),
              ]}
            />
          </Field>
        </ReasonDialog>
      ) : null}
    </div>
  )
}

export default function UserManagement() {
  const [tab, setTab] = useState('accounts')
  const { options, remit, can, me } = useAdminAccess()
  const opts = options.data

  if (me.loading) return <Loading label="Checking your administrator remits…" rows={4} />
  if (me.error) return <ErrorState error={me.error} onRetry={me.reload} />

  const heldRemits = remit.tiers || []

  return (
    <div className="page-canvas -m-5 space-y-5 p-5 sm:-m-6 sm:space-y-6 sm:p-6">
      <PageHeader
        title="Users & roles"
        description="Search every registered account, see which workspaces it holds and whether they were verified, and change its state — always with a reason that lands in the audit trail."
        breadcrumbs={[{ label: 'Admin' }, { label: 'Users & roles' }]}
      />

      {options.error ? <ErrorState error={options.error} onRetry={options.reload} compact /> : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Your remits"
          value={heldRemits.length}
          hint={
            heldRemits.length
              ? heldRemits.map((t) => t.label).join(', ')
              : 'This account holds no AgriSathi admin remit'
          }
          icon={ShieldCheck}
        />
        <StatCard
          label="Account search"
          value={can('can_manage_accounts') ? 'Open' : 'Closed'}
          hint="Names and contact details need the Operations remit"
          icon={Users}
        />
        <StatCard
          label="Workspace grants"
          value={can('can_manage_accounts') ? 'Allowed' : 'Not allowed'}
          hint="Administrator grants need Super Admin"
          icon={UserCog}
        />
        <StatCard
          label="Remit changes"
          value={can('can_manage_administrators') ? 'Allowed' : 'Super Admin only'}
          hint="The most privileged write in the panel"
          icon={KeyRound}
        />
      </div>

      {!can('can_manage_accounts') ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          Your remit does not cover accounts, so the table stays closed. The server answers HTTP 403
          for it whatever the page shows — monitoring screens remain available to you.
        </div>
      ) : (
        <Card
          title="The register"
          subtitle={`${opts ? opts.workspaces.length : '…'} workspaces AgriSathi offers · filters read from Django`}
        >
          <Tabs
            tabs={[
              { value: 'accounts', label: 'Accounts' },
              ...(can('can_manage_administrators')
                ? [{ value: 'remits', label: 'Administrator remits' }]
                : []),
            ]}
            active={tab}
            onChange={setTab}
          />
          {tab === 'accounts' ? (
            options.loading ? (
              <Loading label="Loading the filter lists from the server…" rows={2} />
            ) : (
              <AccountsTab options={opts} can={can} />
            )
          ) : (
            <RemitsTab options={opts} reloadLists={() => me.reload()} />
          )}
        </Card>
      )}
    </div>
  )
}
