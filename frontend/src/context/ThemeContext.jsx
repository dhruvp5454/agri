import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useAuth } from './AuthContext'
import { updateProfile } from '../services/auth'

const STORAGE_KEY = 'agrisathi_theme'
const ThemeContext = createContext(null)

const CHOICES = ['system', 'light', 'dark']

function systemTheme() {
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

/** Paint the class and native form controls, and report the colour actually shown. */
function applyTheme(preference) {
  const resolved = preference === 'system' ? systemTheme() : preference
  const root = document.documentElement
  root.classList.toggle('dark', resolved === 'dark')
  root.dataset.theme = resolved
  root.style.colorScheme = resolved
  return resolved
}

function readStored() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    return CHOICES.includes(stored) ? stored : 'system'
  } catch {
    return 'system'
  }
}

export function ThemeProvider({ children }) {
  const { user, status, isAuthenticated } = useAuth()
  const [theme, setThemeState] = useState(readStored)
  const [resolved, setResolved] = useState(() =>
    document.documentElement.classList.contains('dark') ? 'dark' : 'light',
  )
  const [syncState, setSyncState] = useState('idle')

  // The account preference follows the person to a new browser; the local choice covers
  // the time before /auth/me/ answers (and the signed-out pages).
  const accountTheme = user?.profile?.theme_preference
  useEffect(() => {
    if (status !== 'authenticated' || !CHOICES.includes(accountTheme)) return
    setThemeState((current) => {
      if (current === accountTheme) return current
      try {
        localStorage.setItem(STORAGE_KEY, accountTheme)
      } catch {
        /* private mode - the in-memory choice still works */
      }
      return accountTheme
    })
    setSyncState('saved')
  }, [status, accountTheme])

  useEffect(() => {
    setResolved(applyTheme(theme))
    const media = window.matchMedia?.('(prefers-color-scheme: dark)')
    const onChange = () => {
      if (theme === 'system') setResolved(applyTheme('system'))
    }
    media?.addEventListener?.('change', onChange)
    return () => media?.removeEventListener?.('change', onChange)
  }, [theme])

  const setTheme = useCallback(
    async (next) => {
      if (!CHOICES.includes(next)) return
      setThemeState(next)
      try {
        localStorage.setItem(STORAGE_KEY, next)
      } catch {
        /* the page still switches; only persistence is lost */
      }
      if (!isAuthenticated) {
        setSyncState('local')
        return
      }
      setSyncState('saving')
      try {
        await updateProfile({ theme_preference: next })
        setSyncState('saved')
      } catch {
        setSyncState('local')
      }
    },
    [isAuthenticated],
  )

  const toggleTheme = useCallback(() => {
    setTheme(resolved === 'dark' ? 'light' : 'dark')
  }, [resolved, setTheme])

  const value = useMemo(
    () => ({ theme, resolvedTheme: resolved, setTheme, toggleTheme, syncState, choices: CHOICES }),
    [theme, resolved, setTheme, toggleTheme, syncState],
  )

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider')
  return ctx
}
