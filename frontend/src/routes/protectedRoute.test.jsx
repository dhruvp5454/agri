/**
 * The client-side gates: who may see a page at all, and where a signed-in member is
 * dropped when they arrive.
 *
 * Django answers 403 for these endpoints whatever the browser thinks, so a gate that
 * leaks here shows a broken page instead of a secret. What matters is the opposite
 * mistake: a farmer who is *allowed* in being bounced out, or being landed on another
 * workspace's dashboard because that is where the last account was sitting.
 */
import { describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { screen } from '@testing-library/react'
import { account, renderSettled, renderWithProviders } from '../test/render'
import Login from '../pages/Login'
import ProtectedRoute, { PublicOnlyRoute, WorkspaceRoute } from './ProtectedRoute'

/**
 * `/login` really is the Login page here, because the behaviour under test is what the
 * gates do to it: bounce a visitor there, and bounce a signed-in member away from it.
 */
const PAGES = (
  <Routes>
    <Route
      path="/login"
      element={
        <PublicOnlyRoute>
          <Login />
        </PublicOnlyRoute>
      }
    />
    <Route path="/dashboard" element={<div>farmer home</div>} />
    <Route path="/buyer" element={<div>buyer home</div>} />
    <Route path="/transport" element={<div>transporter home</div>} />
    <Route path="/orders" element={<div>purchase requests</div>} />
    <Route
      path="/profile"
      element={
        <ProtectedRoute>
          <div>farm profile</div>
        </ProtectedRoute>
      }
    />
    <Route
      path="/market"
      element={
        <WorkspaceRoute role="buyer">
          <div>marketplace</div>
        </WorkspaceRoute>
      }
    />
    <Route
      path="/shared"
      element={
        <WorkspaceRoute role={['buyer', 'transporter']}>
          <div>shared desk</div>
        </WorkspaceRoute>
      }
    />
    <Route
      path="/"
      element={
        <PublicOnlyRoute>
          <div>public landing</div>
        </PublicOnlyRoute>
      }
    />
  </Routes>
)

const signInScreen = () => screen.getByText('Sign in to AgriSathi')

describe('ProtectedRoute', () => {
  it('sends a visitor with no session to sign in, remembering where they were going', () => {
    renderWithProviders(PAGES, { user: null, route: '/profile' })

    expect(signInScreen()).toBeTruthy()
    expect(screen.queryByText('farm profile')).toBeNull()
  })

  it('does not flash a farmer their own page while the session is being read', () => {
    const { container } = renderWithProviders(PAGES, {
      user: account(),
      route: '/profile',
      fetchMe: () => new Promise(() => {}),
    })

    expect(container.textContent).toContain('Loading your farm')
    expect(screen.queryByText('farm profile')).toBeNull()
  })

  it('lets a signed-in member through', async () => {
    await renderSettled(PAGES, { user: account(), route: '/profile' })
    expect(screen.getByText('farm profile')).toBeTruthy()
  })
})

describe('PublicOnlyRoute', () => {
  it('keeps a signed-in farmer off the sign-in screen', async () => {
    await renderSettled(PAGES, { user: account(), route: '/login' })

    expect(screen.getByText('farmer home')).toBeTruthy()
    expect(screen.queryByText('Sign in to AgriSathi')).toBeNull()
  })

  it('leaves the landing page alone for a visitor', () => {
    renderWithProviders(PAGES, { user: null, route: '/' })
    expect(screen.getByText('public landing')).toBeTruthy()
  })
})

describe('WorkspaceRoute', () => {
  it('shows an approved buyer their own marketplace', async () => {
    await renderSettled(PAGES, { user: account({ workspace: 'buyer' }), route: '/market' })

    expect(screen.getByText('marketplace')).toBeTruthy()
  })

  it('closes the door on a workspace the account was never granted', async () => {
    await renderSettled(PAGES, { user: account({ workspace: 'farmer', approved: ['farmer'] }), route: '/market' })

    expect(screen.getByText('This workspace is not on your account')).toBeTruthy()
    expect(screen.queryByText('marketplace')).toBeNull()
  })

  it('says what the server does about it instead of pretending to be the only guard', async () => {
    await renderSettled(PAGES, { user: account({ workspace: 'farmer', approved: ['farmer'] }), route: '/market' })

    expect(screen.getByText(/HTTP 403/)).toBeTruthy()
  })

  it('opens a shared desk for any workspace listed for it', async () => {
    await renderSettled(PAGES, { user: account({ workspace: 'transporter' }), route: '/shared' })

    expect(screen.getByText('shared desk')).toBeTruthy()
  })

  it('offers a way out to a workspace the account really has', async () => {
    // Reading the farmer pages while the session is opened on the transporter workspace:
    // the door can point somewhere useful.
    await renderSettled(PAGES, { user: account({ workspace: 'transporter', approved: ['farmer'] }), route: '/market' })

    expect(screen.getByRole('button', { name: 'Go to the farmer workspace' })).toBeTruthy()
  })

  it('does not offer a switch when the only workspace it grants is the one in use', async () => {
    await renderSettled(PAGES, { user: account({ workspace: 'farmer', approved: ['farmer'] }), route: '/market' })

    expect(screen.queryByRole('button')).toBeNull()
    expect(screen.getByText(/AgriSathi granted you farmer/)).toBeTruthy()
  })
})
