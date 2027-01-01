import { describe, expect, it } from 'vitest'
import {
  WORKSPACES,
  WORKSPACE_ORDER,
  navItemsFor,
  titleForPath,
  workspaceFor,
  workspaceOwningPath,
} from './nav'

describe('workspace registry', () => {
  it('lists every workspace the sidebar can switch to', () => {
    expect(WORKSPACE_ORDER).toHaveLength(10)
    for (const role of WORKSPACE_ORDER) {
      expect(WORKSPACES[role], `no workspace definition for ${role}`).toBeTruthy()
      expect(WORKSPACES[role].role).toBe(role)
      expect(WORKSPACES[role].label).toBeTruthy()
      expect(WORKSPACES[role].dashboardPath).toMatch(/^\//)
    }
  })

  it('gives each workspace its own dashboard route', () => {
    // Two workspaces sharing a route would make the login redirect land on the wrong desk.
    const paths = WORKSPACE_ORDER.map((role) => WORKSPACES[role].dashboardPath)
    expect(new Set(paths).size).toBe(paths.length)
  })

  it('falls back to the farmer workspace for a role the server does not know', () => {
    expect(workspaceFor('not_a_role').role).toBe('farmer')
    expect(navItemsFor('not_a_role')).toEqual(navItemsFor('farmer'))
  })
})

describe('workspaceOwningPath', () => {
  it('names the workspace that owns each dashboard route', () => {
    for (const role of WORKSPACE_ORDER) {
      expect(workspaceOwningPath(WORKSPACES[role].dashboardPath)).toBe(role)
    }
  })

  it('returns null for an ordinary page so the caller keeps the saved destination', () => {
    expect(workspaceOwningPath('/farms')).toBeNull()
    expect(workspaceOwningPath('')).toBeNull()
  })
})

describe('titleForPath', () => {
  it('prefers the longest matching route over the dashboard prefix', () => {
    // "/transport" is the transporter dashboard and "/transport/market" is a different page:
    // a plain prefix search would title the market page as the dashboard.
    expect(titleForPath('/transport/market', 'transporter')).toBe('All Vehicles')
    expect(titleForPath('/transport/market', 'transporter')).not.toBe('Transport Dashboard')
    expect(titleForPath('/transport', 'transporter')).toBe('Transport Dashboard')
  })

  it('titles a shared page from the workspace that is asking', () => {
    const buyer = titleForPath('/orders', 'buyer')
    const farmer = titleForPath('/orders', 'farmer')
    expect(buyer).toBeTruthy()
    expect(farmer).toBeTruthy()
  })

  it('names an unrouted page AgriSathi instead of leaving the header blank', () => {
    expect(titleForPath('/no-such-page', 'farmer')).toBe('AgriSathi')
  })

  it('resolves a nested route below a listed page', () => {
    expect(titleForPath('/community/12/thread', 'farmer')).toBe(titleForPath('/community', 'farmer'))
  })
})
