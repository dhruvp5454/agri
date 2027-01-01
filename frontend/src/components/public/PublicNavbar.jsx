import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  ChevronDown,
  Globe,
  LayoutDashboard,
  LogOut,
  Sprout,
  User,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { useLanguage } from '../../i18n/LanguageContext'
import { navItemsFor, WORKSPACES } from '../../layouts/nav'

export default function PublicNavbar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isAuthenticated, user, activeWorkspace, signOut } = useAuth()
  const { language, choose } = useLanguage()
  const [accountOpen, setAccountOpen] = useState(false)
  const menuRef = useRef(null)
  const currentPath = location.pathname

  const workspaceMeta = WORKSPACES[activeWorkspace] || WORKSPACES.farmer
  const homePath = workspaceMeta.dashboardPath || '/dashboard'
  const displayName = user
    ? (user.first_name || user.username || 'Account')
    : 'My Account'

  useEffect(() => {
    setAccountOpen(false)
  }, [currentPath])

  useEffect(() => {
    if (!accountOpen) return undefined
    const handleOutside = (e) => {
      if (!menuRef.current?.contains(e.target)) setAccountOpen(false)
    }
    const handleKey = (e) => {
      if (e.key === 'Escape') setAccountOpen(false)
    }
    document.addEventListener('pointerdown', handleOutside)
    document.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('pointerdown', handleOutside)
      document.removeEventListener('keydown', handleKey)
    }
  }, [accountOpen])

  const navLinks = [
    { to: '/', label: 'Home' },
    { to: '/about', label: 'About' },
    { to: '/services', label: 'Services' },
    { to: '/contact', label: 'Contact' },
  ]

  const isLinkActive = (to) => {
    if (to === '/' && currentPath === '/') return true
    if (to !== '/' && currentPath.startsWith(to)) return true
    return false
  }

  const allRoleLinks = navItemsFor(activeWorkspace).filter((item) => !item.external)
  const preferredFarmerPaths = ['/twin', '/farms', '/crops', '/tasks', '/orders', '/profile']
  const workspaceLinks =
    activeWorkspace === 'farmer'
      ? preferredFarmerPaths
          .map((path) => allRoleLinks.find((item) => item.to === path))
          .filter(Boolean)
      : allRoleLinks.filter((item) => item.to !== homePath).slice(0, 6)

  const handleSignOut = async () => {
    setAccountOpen(false)
    await signOut()
    navigate('/')
  }

  return (
    <header className="sticky top-0 z-50 border-b border-forest-100 bg-white/95 backdrop-blur-md dark:border-forest-800 dark:bg-forest-950/95">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        {/* Brand Logo */}
        <Link to="/" className="flex items-center gap-2 group">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-forest-700 text-white shadow-xs group-hover:bg-forest-800 transition">
            <Sprout size={20} />
          </span>
          <span className="font-display text-xl font-extrabold tracking-tight text-forest-900 dark:text-white">
            Agri<span className="text-emerald-600">Sathi</span>
          </span>
        </Link>

        {/* Center Nav Pills */}
        <nav className="hidden md:flex items-center gap-1.5 rounded-full border border-forest-200/80 bg-forest-50/70 p-1 dark:border-forest-800 dark:bg-forest-900/60 shadow-2xs">
          {navLinks.map((link) => {
            const active = isLinkActive(link.to)
            const allRoleLinks = navItemsFor(activeWorkspace).filter((item) => !item.external)
  const preferredFarmerPaths = ['/twin', '/farms', '/crops', '/tasks', '/orders', '/profile']
  const workspaceLinks =
    activeWorkspace === 'farmer'
      ? preferredFarmerPaths
          .map((path) => allRoleLinks.find((item) => item.to === path))
          .filter(Boolean)
      : allRoleLinks.filter((item) => item.to !== homePath).slice(0, 6)

  const handleSignOut = async () => {
    setAccountOpen(false)
    await signOut()
    navigate('/')
  }

  return (
              <Link
                key={link.to}
                to={link.to}
                className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-all ${
                  active
                    ? 'bg-forest-700 text-white shadow-xs dark:bg-emerald-600'
                    : 'text-forest-700 hover:text-forest-900 hover:bg-forest-100/60 dark:text-forest-300 dark:hover:text-white dark:hover:bg-forest-800'
                }`}
              >
                {link.label}
              </Link>
            )
          })}
        </nav>

        {/* Right Actions: Language & Login */}
        <div className="flex items-center gap-2.5">
          {/* Gujarati / English pill */}
          <button
            type="button"
            onClick={() => choose(language === 'gu' ? 'en' : 'gu')}
            className="inline-flex items-center gap-1.5 rounded-full border border-forest-200 bg-white px-3 py-1.5 text-xs font-semibold text-forest-700 shadow-2xs hover:bg-forest-50 dark:border-forest-700 dark:bg-forest-900 dark:text-forest-200 transition active:scale-95"
            title="Switch Language (Gujarati / English)"
          >
            <Globe size={13} className="text-emerald-600" />
            <span>{language === 'gu' ? 'ગુજરાતી' : 'ગુજ / EN'}</span>
          </button>

          {isAuthenticated ? (
            <div className="relative" ref={menuRef}>
              <button
                type="button"
                onClick={() => setAccountOpen((prev) => !prev)}
                aria-expanded={accountOpen}
                aria-haspopup="menu"
                className="inline-flex items-center gap-1.5 rounded-full bg-forest-700 px-3.5 py-1.5 text-xs font-bold text-white shadow-xs hover:bg-forest-800 dark:bg-emerald-600 dark:hover:bg-emerald-500 transition"
              >
                <User size={13} aria-hidden="true" />
                <span>My Account</span>
                <span className="hidden sm:inline font-normal text-emerald-200">· {displayName}</span>
                <ChevronDown size={13} className={`transition-transform ${accountOpen ? 'rotate-180' : ''}`} />
              </button>

              {accountOpen && (
                <div
                  role="menu"
                  aria-label="My Account menu"
                  className="absolute right-0 mt-2 w-64 origin-top-right rounded-2xl border border-forest-200 bg-white p-2 shadow-xl dark:border-forest-700 dark:bg-forest-900 z-50"
                >
                  <div className="border-b border-forest-100 px-3 py-2.5 dark:border-forest-800">
                    <p className="text-xs font-extrabold text-forest-900 dark:text-white truncate">
                      {user?.first_name ? `${user.first_name} ${user.last_name || ''}`.trim() : user?.username}
                    </p>
                    <p className="text-[11px] text-emerald-700 dark:text-emerald-400 font-semibold">
                      {workspaceMeta.label} Workspace
                    </p>
                  </div>

                  <div className="py-1.5 space-y-0.5">
                    <Link
                      to={homePath}
                      role="menuitem"
                      onClick={() => setAccountOpen(false)}
                      className="flex items-center gap-2.5 rounded-xl bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-100 dark:bg-emerald-950/60 dark:text-emerald-300"
                    >
                      <LayoutDashboard size={14} />
                      <span>Open Full Dashboard</span>
                    </Link>

                    {workspaceLinks.map(({ to, label, icon: Icon }) => (
                      <Link
                        key={to}
                        to={to}
                        role="menuitem"
                        onClick={() => setAccountOpen(false)}
                        className="flex items-center gap-2.5 rounded-xl px-3 py-1.5 text-xs font-medium text-forest-700 hover:bg-forest-50 hover:text-forest-900 dark:text-forest-200 dark:hover:bg-forest-800"
                      >
                        <Icon size={14} className="text-emerald-600 shrink-0" />
                        <span className="truncate">{label}</span>
                      </Link>
                    ))}
                  </div>

                  <div className="border-t border-forest-100 pt-1.5 dark:border-forest-800">
                    <button
                      type="button"
                      role="menuitem"
                      onClick={handleSignOut}
                      className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40"
                    >
                      <LogOut size={14} />
                      <span>Sign out</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 rounded-full bg-forest-700 px-4 py-1.5 text-xs font-bold text-white shadow-xs hover:bg-forest-800 dark:bg-emerald-600 dark:hover:bg-emerald-500 transition"
            >
              Login / Register
            </Link>
          )}
        </div>
      </div>

      {/* Mobile Nav row */}
      <div className="flex md:hidden border-t border-forest-100 px-4 py-2 justify-around bg-forest-50/50 dark:border-forest-800 dark:bg-forest-900">
        {navLinks.map((link) => {
          const active = isLinkActive(link.to)
          const allRoleLinks = navItemsFor(activeWorkspace).filter((item) => !item.external)
  const preferredFarmerPaths = ['/twin', '/farms', '/crops', '/tasks', '/orders', '/profile']
  const workspaceLinks =
    activeWorkspace === 'farmer'
      ? preferredFarmerPaths
          .map((path) => allRoleLinks.find((item) => item.to === path))
          .filter(Boolean)
      : allRoleLinks.filter((item) => item.to !== homePath).slice(0, 6)

  const handleSignOut = async () => {
    setAccountOpen(false)
    await signOut()
    navigate('/')
  }

  return (
            <Link
              key={link.to}
              to={link.to}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                active
                  ? 'bg-forest-700 text-white'
                  : 'text-forest-700 dark:text-forest-300'
              }`}
            >
              {link.label}
            </Link>
          )
        })}
      </div>
    </header>
  )
}
