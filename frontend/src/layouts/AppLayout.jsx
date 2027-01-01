import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Bell,
  Check,
  ChevronDown,
  Home,
  Loader2,
  LogOut,
  Menu,
  Moon,
  Search,
  Sprout,
  Sun,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { navSectionsFor, WORKSPACE_ICONS, WORKSPACES, WORKSPACE_ORDER, workspaceFor } from './nav'
import { themeFor } from './theme'
import { notifications } from '../services'
import offline from '../services/offline'
import { OfflineNotice } from '../pages/offline/SyncCenter'
import { djangoAdminUrl } from '../services/api'
import { useToast } from '../context/ToastContext'
import { useLanguage } from '../i18n/LanguageContext'
import LanguageMenu from '../i18n/LanguageMenu'

function Brand({ workspacePath }) {
  return (
    <Link to={workspacePath} className="app-brand">
      <span className="app-brand-mark">
        <Sprout size={19} aria-hidden="true" />
      </span>
      <span className="min-w-0">
        <span className="app-brand-name">AgriSathi</span>
        <span className="app-brand-tag">Growing smarter, together</span>
      </span>
    </Link>
  )
}

/**
 * Dashboard pull-down in the header. Only workspaces Django approved for this account
 * are listed; the API still re-checks the grant on POST, so hiding is convenience, never
 * the permission boundary.
 */
function WorkspaceMenu({ current, roles, onPick, busy }) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef(null)
  const location = useLocation()
  const { t } = useLanguage()
  const active = workspaceFor(current)
  const theme = themeFor(current)
  const ActiveIcon = WORKSPACE_ICONS[current] || Sprout
  const held = roles.filter((role) => WORKSPACES[role])
  const currentName = t(active.label)

  useEffect(() => setOpen(false), [location.pathname])

  useEffect(() => {
    if (!open) return undefined
    const closeOnOutside = (event) => {
      if (!rootRef.current?.contains(event.target)) setOpen(false)
    }
    const closeOnEscape = (event) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('pointerdown', closeOnOutside)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOnOutside)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [open])

  return (
    <div className="workspace-switcher" ref={rootRef}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label={`${t('Dashboard')}: ${currentName}. ${t('Switch dashboard')}`}
        title={t('Switch dashboard')}
        className="workspace-trigger max-sm:max-w-[10.5rem]"
      >
        <span className={`workspace-trigger-icon ${theme.iconWrap}`}>
          <ActiveIcon size={15} aria-hidden="true" />
        </span>
        <span className="workspace-trigger-copy">
          <span className="workspace-trigger-overline">{t('Dashboard')}</span>
          <span className="workspace-trigger-name">{currentName}</span>
        </span>
        {busy ? (
          <Loader2 size={15} className="workspace-trigger-chevron animate-spin" aria-hidden="true" />
        ) : (
          <ChevronDown size={15} className="workspace-trigger-chevron" aria-hidden="true" />
        )}
      </button>

      {open && (
        <div
          role="menu"
          aria-label={t('Switch dashboard')}
          className="workspace-menu"
        >
          <div className="workspace-menu-head">
            <p>{t('Switch dashboard')}</p>
            <span>{held.length} {held.length === 1 ? 'workspace' : 'workspaces'}</span>
          </div>
          <div className="workspace-menu-list">
            {held.map((role) => {
              const workspace = WORKSPACES[role]
              const Icon = WORKSPACE_ICONS[role] || Sprout
              const isCurrent = role === current
              return (
                <button
                  key={role}
                  type="button"
                  role="menuitemradio"
                  aria-checked={isCurrent}
                  disabled={busy}
                  onClick={() => {
                    setOpen(false)
                    if (!isCurrent) onPick(role)
                  }}
                  className={`workspace-menu-item ${isCurrent ? 'is-current' : ''}`}
                >
                  <span className={`workspace-menu-icon ${themeFor(role).iconWrap}`}>
                    <Icon size={15} aria-hidden="true" />
                  </span>
                  <span className="workspace-menu-copy">
                    <span className="workspace-menu-name">{t(workspace.label)}</span>
                    <span className="workspace-menu-note">{t(workspace.tagline)}</span>
                  </span>
                  {isCurrent && (
                    <span className="workspace-menu-check" aria-hidden="true">
                      <Check size={11} strokeWidth={3} />
                    </span>
                  )}
                </button>
              )
            })}
          </div>
          <p className="workspace-menu-foot">
            Only dashboards approved for this account appear here.
          </p>
        </div>
      )}
    </div>
  )
}

function ThemeToggle() {
  const { resolvedTheme, toggleTheme } = useTheme()
  const goingDark = resolvedTheme !== 'dark'
  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={goingDark ? 'Switch to dark theme' : 'Switch to light theme'}
      title={goingDark ? 'Switch to dark theme' : 'Switch to light theme'}
      className="icon-btn"
    >
      {goingDark ? <Moon size={17} aria-hidden="true" /> : <Sun size={17} aria-hidden="true" />}
    </button>
  )
}

function SidebarContent({ role, onNavigate }) {
  const { t } = useLanguage()
  return (
    <nav aria-label={`${workspaceFor(role).label} navigation`} className="app-nav">
      {navSectionsFor(role).map((section) => (
        <div key={section.group} className="nav-group">
          <p className="nav-group-label">{t(section.group)}</p>
          <ul className="space-y-0.5">
            {section.items.map(({ to, label, icon: Icon, external }) => (
              <li key={to}>
                {external ? (
                  <a
                    href={djangoAdminUrl(to)}
                    target="_blank"
                    rel="noreferrer"
                    onClick={onNavigate}
                    className="side-link"
                  >
                    <span className="side-link-icon">
                      <Icon size={15} aria-hidden="true" className="shrink-0" />
                    </span>
                    <span className="truncate">{t(label)}</span>
                  </a>
                ) : (
                  <NavLink
                    to={to}
                    onClick={onNavigate}
                    className={({ isActive }) => `side-link ${isActive ? 'is-active' : ''}`}
                  >
                    <span className="side-link-icon">
                      <Icon size={15} aria-hidden="true" className="shrink-0" />
                    </span>
                    <span className="truncate">{t(label)}</span>
                  </NavLink>
                )}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  )
}

function WorkspaceIdentity({ workspace, theme }) {
  const { t } = useLanguage()
  return (
    <div className="sidebar-context">
      <p className="sidebar-context-label">
        <span className={`sidebar-context-dot ${theme.accentBg}`} aria-hidden="true" />
        {t(workspace.label)}
      </p>
      <p className="sidebar-context-note">{t(workspace.tagline)}</p>
    </div>
  )
}

export default function AppLayout() {
  const { user, signOut, activeWorkspace, workspaces, switchWorkspace } = useAuth()
  const { t } = useLanguage()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [switching, setSwitching] = useState(false)
  const [unread, setUnread] = useState(0)
  const [queued, setQueued] = useState(() => offline.pendingCount())
  const [connected, setConnected] = useState(() => offline.isOnline())
  const location = useLocation()
  const navigate = useNavigate()
  const toast = useToast()

  const workspace = workspaceFor(activeWorkspace)
  const theme = themeFor(workspace.role)

  const refreshUnread = useCallback(async () => {
    try {
      const data = await notifications.unreadCount()
      setUnread(data?.count ?? 0)
    } catch {
      setUnread(0)
    }
  }, [])

  useEffect(() => {
    refreshUnread()
    const id = setInterval(refreshUnread, 60000)
    return () => clearInterval(id)
  }, [refreshUnread, location.key])

  // The queue lives in this browser, so the header pill reads it locally; the connection
  // flag comes from the browser's own online/offline events.
  useEffect(() => {
    const refresh = () => setQueued(offline.pendingCount())
    refresh()
    setConnected(offline.isOnline())
    const unsubscribe = offline.subscribeConnection((value) => {
      setConnected(value)
      refresh()
    })
    const id = setInterval(refresh, 15000)
    return () => {
      unsubscribe()
      clearInterval(id)
    }
  }, [location.key])

  useEffect(() => setMobileOpen(false), [location.pathname])

  async function handleSignOut() {
    await signOut()
  }

  async function handleSwitch(role) {
    if (role === activeWorkspace) return
    setSwitching(true)
    try {
      const data = await switchWorkspace(role)
      toast.success(data.message || `Switched to the ${role} workspace.`)
      navigate(WORKSPACES[role].dashboardPath)
    } catch (error) {
      toast.error(error?.message || 'Could not switch workspace.')
    } finally {
      setSwitching(false)
    }
  }

  const grantedRoles = useMemo(() => {
    const available = WORKSPACE_ORDER.filter((role) => workspaces.includes(role))
    if (!available.includes(workspace.role)) available.unshift(workspace.role)
    return available
  }, [workspaces, workspace.role])

  const displayName = user?.profile?.full_name || user?.first_name || user?.username || 'Member'
  const initials = displayName
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase() || 'A'

  const switcher = (
    <WorkspaceMenu
      current={activeWorkspace}
      busy={switching}
      onPick={handleSwitch}
      roles={grantedRoles}
    />
  )

  return (
    <div className="min-h-full lg:flex">
      <aside className="app-sidebar hidden w-[17.5rem] shrink-0 flex-col lg:sticky lg:top-0 lg:flex lg:h-screen">
        <span className={`h-[3px] shrink-0 bg-gradient-to-r ${theme.rail}`} aria-hidden="true" />
        <div className="px-4 pb-3 pt-5">
          <Brand workspacePath={workspace.dashboardPath} />
        </div>
        <div className="px-4 pb-2">
          <WorkspaceIdentity workspace={workspace} theme={theme} />
        </div>
        <SidebarContent role={workspace.role} />
        <div className="sidebar-footer">
          <div className="sidebar-profile">
            <span className="sidebar-avatar" aria-hidden="true">{initials}</span>
            <span className="min-w-0 flex-1">
              <span className="sidebar-user-name">{displayName}</span>
              <span className="sidebar-user-mail">{user?.email}</span>
            </span>
          </div>
          <button
            type="button"
            onClick={handleSignOut}
            className="mt-3 flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-[12px] font-semibold text-[#f0b4ac] transition hover:bg-white/[0.06] hover:text-white"
          >
            <LogOut size={14} aria-hidden="true" /> {t('Sign out')}
          </button>
        </div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-forest-950/65 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <div
            className="app-sidebar absolute inset-y-0 left-0 flex w-[18.5rem] max-w-[88vw] flex-col shadow-pop"
            role="dialog"
            aria-modal="true"
            aria-label="Navigation menu"
          >
            <span className={`h-[3px] shrink-0 bg-gradient-to-r ${theme.rail}`} aria-hidden="true" />
            <div className="flex items-center justify-between gap-3 px-4 py-4">
              <Brand workspacePath={workspace.dashboardPath} />
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close menu"
                className="grid h-8 w-8 place-items-center rounded-lg text-white/60 transition hover:bg-white/10 hover:text-white"
              >
                <X size={18} />
              </button>
            </div>
            <div className="px-4 pb-1">
              <WorkspaceIdentity workspace={workspace} theme={theme} />
            </div>
            <SidebarContent role={workspace.role} onNavigate={() => setMobileOpen(false)} />
            <div className="sidebar-footer">
              <div className="mb-3 flex items-center justify-between gap-3">
                <span className="text-[10px] font-bold uppercase tracking-[0.15em] text-white/40">
                  {t('Language')}
                </span>
                <LanguageMenu id="ui-language-mobile" />
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="truncate text-xs font-medium text-white/60">{displayName}</span>
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-xs font-semibold text-[#f0b4ac] transition hover:bg-white/[0.06] hover:text-white"
                >
                  <LogOut size={14} aria-hidden="true" /> {t('Sign out')}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="app-header">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation menu"
            className="icon-btn lg:hidden"
          >
            <Menu size={18} />
          </button>
          {switcher}
          <Link
            to="/"
            className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-forest-200 bg-white px-3 py-1.5 text-xs font-semibold text-forest-800 shadow-2xs transition hover:border-emerald-500 hover:bg-forest-50 dark:border-forest-700 dark:bg-forest-900 dark:text-forest-100"
            title="Open Public Home Portal"
          >
            <Home size={13} className="text-emerald-600" aria-hidden="true" />
            <span>Home Portal</span>
          </Link>
          <div className="flex-1" />
          <div className="hidden md:block">
            <LanguageMenu />
          </div>
          <ThemeToggle />
          <OfflineNotice
            pending={queued}
            online={connected}
            onClick={() => navigate('/offline')}
          />
          <Link
            to="/notifications"
            className="icon-btn"
            aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`}
          >
            <Bell size={17} />
            {unread > 0 && (
              <span className="absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-harvest-500 px-1 text-[10px] font-bold text-white">
                {unread > 99 ? '99+' : unread}
              </span>
            )}
          </Link>
        </header>

        <main id="main" className="page-canvas flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <div className="mx-auto w-full max-w-[1600px]">
            <Outlet />
          </div>
        </main>

        <footer className="app-footer">
          <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-2">
            <span>AgriSathi · Growing smarter, together.</span>
            <span>Advisory information only — confirm inputs, prices and scheme eligibility with your local KVK or agriculture department.</span>
          </div>
        </footer>
      </div>
    </div>
  )
}

export function SearchBox({ value, onChange, placeholder = 'Search…', className = '' }) {
  return (
    <div className={`relative ${className}`}>
      <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-forest-400" aria-hidden="true" />
      <input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className="input pl-9"
      />
    </div>
  )
}
