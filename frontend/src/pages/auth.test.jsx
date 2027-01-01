/**
 * The four screens in front of an account: signing in, registering, and recovering a
 * password.
 *
 * These routes are deliberately not wrapped in `PublicOnlyRoute` - that gate has its own
 * tests in routes/protectedRoute.test.jsx. What is under test here is the page's own
 * promise: what it sends, where it goes once the server says yes, and what it says when
 * the server says no. The most valuable assertions are the two redirects a real farmer
 * complained about: a buyer dropped on the equipment provider dashboard, and a new farmer
 * dumped on a dashboard before their farm details exist.
 */
import { describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { account, renderSettled, renderWithProviders } from '../test/render'
import * as authService from '../services/auth'
import Login from './Login'
import Register from './Register'
import ForgotPassword from './ForgotPassword'

const SCREENS = (
  <Routes>
    <Route path="/" element={<div>public site home</div>} />
    <Route path="/login" element={<Login />} />
    <Route path="/register" element={<Register />} />
    <Route path="/forgot-password" element={<ForgotPassword />} />
    <Route path="/dashboard" element={<div>farmer home</div>} />
    <Route path="/buyer" element={<div>buyer home</div>} />
    <Route path="/transport" element={<div>transporter home</div>} />
    <Route path="/orders" element={<div>purchase requests</div>} />
    <Route path="/profile" element={<div>farm details</div>} />
  </Routes>
)

const type = (id, value) => fireEvent.change(document.getElementById(id), { target: { value } })
const click = (name) => fireEvent.click(screen.getByRole('button', { name }))

const filledRegistration = {
  username: 'ravi_keshav',
  email: 'ravi@example.test',
  first_name: 'Ravi',
  last_name: 'Keshav',
  password: 'spray-2026-plot',
  password_confirm: 'spray-2026-plot',
}

function registerEveryField(values = filledRegistration) {
  for (const [id, value] of Object.entries(values)) type(id, value)
}

describe('signing in', () => {
  it('sends the username and password and returns to the main website home', async () => {
    await renderSettled(SCREENS, { user: null, route: '/login' })

    type('username', 'ravi_keshav')
    type('password', 'spray-2026-plot')
    click('Sign in')

    await waitFor(() => expect(screen.getByText('public site home')).toBeTruthy())
    expect(authService.login).toHaveBeenCalledWith({ username: 'ravi_keshav', password: 'spray-2026-plot' })
  })

  it('goes back to the page the farmer was trying to reach', async () => {
    await renderSettled(SCREENS, { user: null, route: { pathname: '/login', state: { from: '/orders' } } })

    type('username', 'ravi_keshav')
    type('password', 'spray-2026-plot')
    click('Sign in')

    await waitFor(() => expect(screen.getByText('purchase requests')).toBeTruthy())
  })

  it('does not drop a buyer on the transporter dashboard just because someone was there before', async () => {
    await renderSettled(SCREENS, { user: null, route: { pathname: '/login', state: { from: '/transport' } } })
    authService.login.mockResolvedValue({ user: account({ workspace: 'buyer' }) })

    type('username', 'buyer_one')
    type('password', 'quotes-2026')
    click('Sign in')

    await waitFor(() => expect(screen.getByText('buyer home')).toBeTruthy())
    expect(screen.queryByText('transporter home')).toBeNull()
  })

  it('does take a buyer back to their own saved dashboard', async () => {
    await renderSettled(SCREENS, { user: null, route: { pathname: '/login', state: { from: '/buyer' } } })
    authService.login.mockResolvedValue({ user: account({ workspace: 'buyer' }) })

    type('username', 'buyer_one')
    type('password', 'quotes-2026')
    click('Sign in')

    await waitFor(() => expect(screen.getByText('buyer home')).toBeTruthy())
  })

  it('repeats the reason the server gave instead of a bare failure', async () => {
    await renderSettled(SCREENS, { user: null, route: '/login' })
    authService.login.mockRejectedValue(
      Object.assign(new Error('Request failed with status code 400'), {
        friendly: {
          message: 'Please correct the highlighted fields.',
          status: 400,
          errors: { non_field_errors: ['Unable to log in with provided credentials.'] },
        },
      }),
    )

    type('username', 'ravi_keshav')
    type('password', 'wrong-password')
    click('Sign in')

    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('Unable to log in'))
    expect(screen.getByText('Sign in to AgriSathi')).toBeTruthy()
  })

  it('lets the farmer try again instead of freezing the button', async () => {
    await renderSettled(SCREENS, { user: null, route: '/login' })
    authService.login.mockRejectedValueOnce(
      Object.assign(new Error('400'), { friendly: { message: 'nope', errors: { non_field_errors: ['No such account.'] } } }),
    )

    type('username', 'ravi_keshav')
    type('password', 'wrong-password')
    click('Sign in')
    await waitFor(() => expect(screen.getByRole('alert')).toBeTruthy())

    expect(screen.getByRole('button', { name: 'Sign in' }).disabled).toBe(false)
  })

  it('points at the field that was wrong, not only at the form', async () => {
    await renderSettled(SCREENS, { user: null, route: '/login' })
    authService.login.mockRejectedValue(
      Object.assign(new Error('400'), {
        friendly: { message: 'Please correct the highlighted fields.', errors: { username: ['This field is required.'] } },
      }),
    )

    type('password', 'spray-2026-plot')
    click('Sign in')

    await waitFor(() => expect(document.getElementById('username').getAttribute('aria-invalid')).toBe('true'))
    expect(screen.getByText('This field is required.')).toBeTruthy()
  })

  it('offers the way out for a farmer who cannot remember the password', () => {
    renderWithProviders(SCREENS, { user: null, route: '/login' })
    expect(screen.getByRole('link', { name: 'Forgot your password?' }).getAttribute('href')).toBe('/forgot-password')
  })
})

describe('creating an account', () => {
  it('sends what the farmer typed, with the workspace they picked', async () => {
    await renderSettled(SCREENS, { user: null, route: '/register' })
    registerEveryField()

    click('Create account')

    await waitFor(() => expect(authService.register).toHaveBeenCalled())
    expect(authService.register.mock.calls[0][0]).toMatchObject({ ...filledRegistration, role: 'farmer' })
  })

  it('returns a new farmer to the main website home after signup', async () => {
    await renderSettled(SCREENS, { user: null, route: '/register' })
    registerEveryField()
    click('Create account')

    await waitFor(() => expect(screen.getByText('public site home')).toBeTruthy())
  })

  it('returns a new buyer to the main website home after signup', async () => {
    await renderSettled(SCREENS, { user: null, route: '/register' })
    authService.register.mockResolvedValue({ user: account({ workspace: 'buyer' }) })
    authService.login.mockResolvedValue({ user: account({ workspace: 'buyer' }) })
    registerEveryField({ ...filledRegistration, username: 'bhesan_trader', email: 'trader@example.test' })

    fireEvent.click(screen.getByRole('button', { name: /Register as Farmer/ }))
    fireEvent.click(screen.getByRole('option', { name: /Buyer/ }))
    click('Create account')

    await waitFor(() => expect(authService.register).toHaveBeenCalled())
    expect(authService.register.mock.calls[0][0].role).toBe('buyer')
    await waitFor(() => expect(screen.getByText('public site home')).toBeTruthy())
    expect(screen.queryByText('farm details')).toBeNull()
  })

  it('says what a password has to satisfy before the farmer wastes a try', () => {
    renderWithProviders(SCREENS, { user: null, route: '/register' })
    expect(
      screen.getByText('At least 8 characters, not fully numeric, and not a commonly used password.'),
    ).toBeTruthy()
  })

  it('shows the name that is already taken next to the box it belongs to', async () => {
    await renderSettled(SCREENS, { user: null, route: '/register' })
    authService.register.mockRejectedValue(
      Object.assign(new Error('400'), {
        friendly: {
          message: 'Please correct the highlighted fields.',
          errors: { username: ['A user with that username already exists.'] },
        },
      }),
    )
    registerEveryField()
    click('Create account')

    await waitFor(() => expect(screen.getByText('A user with that username already exists.')).toBeTruthy())
    expect(document.getElementById('username').getAttribute('aria-invalid')).toBe('true')
    expect(screen.queryByText('farmer home')).toBeNull()
  })

  it('keeps the five open workspaces selectable and the privileged ones out', () => {
    renderWithProviders(SCREENS, { user: null, route: '/register' })
    fireEvent.click(screen.getByRole('button', { name: /Register as Farmer/ }))

    // Scoped to the role listbox: the language switch's own <option>s answer to the same
    // role, and counting them would make this test pass or fail for the wrong reason.
    const listbox = screen.getByRole('listbox', { name: 'Choose a workspace' })
    expect(within(listbox).getAllByRole('option')).toHaveLength(5)
    expect(within(listbox).getByRole('option', { name: /Warehouse operator/ })).toBeTruthy()
    expect(within(listbox).queryByRole('option', { name: /administrator/ })).toBeNull()
    expect(screen.getByText(/an administrator assigns them after verifying credentials/)).toBeTruthy()
  })

  it('links straight to the sign-in screen for somebody who already registered', () => {
    renderWithProviders(SCREENS, { user: null, route: '/register' })
    expect(screen.getByRole('link', { name: 'Sign in' }).getAttribute('href')).toBe('/login')
  })
})

describe('recovering a password', () => {
  it('sends the link to the address typed, and never says whether it exists', async () => {
    await renderSettled(SCREENS, { user: null, route: '/forgot-password' })
    type('email', 'ravi@example.test')
    click('Send reset link')

    await waitFor(() => expect(screen.getByText('Check your email')).toBeTruthy())
    expect(authService.requestPasswordReset).toHaveBeenCalledWith('ravi@example.test')
    expect(screen.getByText(/response is the same whether or not the address is registered/)).toBeTruthy()
  })

  it('lets the farmer notice a typo without starting the page again', async () => {
    await renderSettled(SCREENS, { user: null, route: '/forgot-password' })
    type('email', 'ravi@example.test')
    click('Send reset link')
    await waitFor(() => expect(screen.getByText('Check your email')).toBeTruthy())

    click('Use another email')

    expect(screen.getByRole('button', { name: 'Send reset link' })).toBeTruthy()
    expect(screen.queryByText('Check your email')).toBeNull()
  })

  it('still looks like the same answer when the server cannot be reached', async () => {
    await renderSettled(SCREENS, { user: null, route: '/forgot-password' })
    authService.requestPasswordReset.mockRejectedValue(
      Object.assign(new Error('Network Error'), {
        friendly: { message: 'Cannot reach the AgriSathi server.', status: 0, kind: 'network', errors: {} },
      }),
    )

    type('email', 'ravi@example.test')
    click('Send reset link')

    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('Cannot reach the AgriSathi server'))
    expect(screen.queryByText('Check your email')).toBeNull()
  })
})
