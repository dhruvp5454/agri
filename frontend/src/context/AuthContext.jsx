import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { tokenStore } from '../services/api'
import * as authService from '../services/auth'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [status, setStatus] = useState(tokenStore.access ? 'loading' : 'anonymous')

  const loadUser = useCallback(async () => {
    if (!tokenStore.access) {
      setUser(null)
      setStatus('anonymous')
      return null
    }
    setStatus('loading')
    try {
      const me = await authService.fetchMe()
      setUser(me)
      setStatus('authenticated')
      return me
    } catch {
      tokenStore.clear()
      setUser(null)
      setStatus('anonymous')
      return null
    }
  }, [])

  useEffect(() => {
    loadUser()
    const onSignedOut = () => {
      setUser(null)
      setStatus('anonymous')
    }
    window.addEventListener('agrisathi:signed-out', onSignedOut)
    return () => window.removeEventListener('agrisathi:signed-out', onSignedOut)
  }, [loadUser])

  const signIn = useCallback(
    async (credentials) => {
      const data = await authService.login(credentials)
      const me = data.user || (await authService.fetchMe())
      setUser(me)
      setStatus('authenticated')
      return me
    },
    [],
  )

  const signUp = useCallback(async (payload) => authService.register(payload), [])

  const signOut = useCallback(async () => {
    await authService.logout()
    setUser(null)
    setStatus('anonymous')
  }, [])

  const refreshProfile = useCallback(async () => {
    const me = await authService.fetchMe()
    setUser(me)
    return me
  }, [])

  const switchWorkspace = useCallback(async (role) => {
    const data = await authService.switchWorkspace(role)
    setUser(data.user)
    return data
  }, [])

  const value = useMemo(() => {
    const grants = user?.roles ?? []
    const workspaces = grants.filter((grant) => grant.is_approved).map((grant) => grant.role)
    return {
      user,
      profile: user?.profile ?? null,
      status,
      isAuthenticated: status === 'authenticated',
      isBusy: status === 'loading',
      roles: grants,
      workspaces,
      activeWorkspace: user?.workspace ?? 'farmer',
      hasWorkspace: (role) => workspaces.includes(role),
      signIn,
      signUp,
      signOut,
      refreshProfile,
      switchWorkspace,
    }
  }, [user, status, signIn, signUp, signOut, refreshProfile, switchWorkspace])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
