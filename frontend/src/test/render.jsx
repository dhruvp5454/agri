/**
 * Test render helper: the real AuthProvider and LanguageProvider wrapped around a
 * mocked auth service.
 *
 * The providers stay real on purpose. `AuthProvider` decides `isAuthenticated`,
 * `workspaces` and `activeWorkspace` from the roles the server returns, and
 * `LanguageProvider` decides what `t()` does with a phrase - both are behaviour the app
 * depends on, so faking them would let a test pass while the real gate stays broken.
 * Only the network layer (`services/auth`) is replaced, so no test can reach the Django
 * server or need it running.
 *
 * Note: Testing Library's returned `rerender` renders the new element without the
 * providers, so a test that needs a second state renders twice instead of rerendering.
 */
import { vi } from 'vitest'
import { createElement } from 'react'
import { render, act } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AuthProvider } from '../context/AuthContext'
import { LanguageProvider } from '../i18n/LanguageContext'
import * as authService from '../services/auth'
import { tokenStore } from '../services/api'

vi.mock('../services/auth', async () => {
  const actual = await vi.importActual('../services/auth')
  const mocks = {}
  for (const name of Object.keys(actual)) mocks[name] = vi.fn()
  return mocks
})

/** The five roles a person can be granted; the privileged ones are never in a fixture. */
const ROLE_UNIVERSE = ['farmer', 'buyer', 'equipment', 'transporter', 'warehouse']

/** A granted single-workspace account, in the shape `fetchMe`/`login` return. */
export function account({ workspace = 'farmer', approved = [workspace], language = 'en' } = {}) {
  return {
    username: 'ravi_keshav',
    email: 'ravi@example.test',
    workspace,
    // The server answers with every role the person holds a grant for, approved or not,
    // and the active workspace is listed first.
    roles: ROLE_UNIVERSE.filter((role) => role === workspace || approved.includes(role)).map((role) => ({
      role,
      is_approved: approved.includes(role),
    })),
    profile: { first_name: 'Ravi', last_name: 'Keshav', preferred_language: language },
  }
}

/**
 * Point every auth call at one account; pass null for a signed-out visitor. Called at
 * render time, so a test that wants a specific answer - a rejected sign-in, a different
 * workspace - sets it on `authService` *after* rendering, not before.
 */
export function mockAccount(user) {
  const answer = (value) => () => Promise.resolve(value)
  authService.fetchMe.mockImplementation(user ? answer(user) : () => Promise.reject(new Error('No session')))
  authService.login.mockImplementation(answer({ user: user ?? account() }))
  authService.register.mockImplementation(answer({ user: user ?? account() }))
  authService.logout.mockImplementation(answer({}))
  authService.switchWorkspace.mockImplementation(answer({ user }))
  authService.updateProfile.mockImplementation(answer({}))
  authService.fetchProfile.mockImplementation(answer(user?.profile ?? {}))
  authService.changePassword.mockImplementation(answer({}))
  authService.requestPasswordReset.mockImplementation(answer({ detail: 'If the address exists, a link has been sent.' }))
  authService.confirmPasswordReset.mockImplementation(answer({}))
  authService.fetchDeletionRequest.mockImplementation(answer(null))
  authService.requestAccountDeletion.mockImplementation(answer({}))
  authService.withdrawAccountDeletion.mockImplementation(answer({}))
  return authService
}

export function renderWithProviders(ui, { user = null, route = '/', fetchMe } = {}) {
  mockAccount(user)
  // A caller that wants to watch the session still loading - or failing - replaces the
  // answer before the provider mounts, because `loadUser` asks on the first effect.
  if (fetchMe) authService.fetchMe.mockImplementation(fetchMe)
  // AuthProvider only tries to load a session when a token is present, exactly as in
  // the browser after a refresh.
  if (user) tokenStore.set({ access: 'TEST-ACCESS', refresh: 'TEST-REFRESH' })
  else tokenStore.clear()
  return {
    ...render(
      createElement(
        MemoryRouter,
        { initialEntries: [route] },
        createElement(AuthProvider, null, createElement(LanguageProvider, null, ui)),
      ),
    ),
    auth: authService,
  }
}

/** Remembered interface language, the way a returning farmer's browser would have it. */
export function storedLanguage(code) {
  window.localStorage.setItem('agrisathi.ui-language', code)
}

/**
 * Render, then let the session load finish. `AuthProvider` asks for `/me` on mount, so a
 * test that renders a signed-in screen and asserts immediately would be reading the
 * loading skeleton - and React would complain about the update landing outside `act`.
 */
export async function renderSettled(ui, options = {}) {
  let view
  await act(async () => {
    view = renderWithProviders(ui, options)
  })
  return view
}
