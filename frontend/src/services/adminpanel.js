import { api, buildQuery } from './api'

/**
 * Administrator control room. The server answers 403 for anyone outside the Admin
 * workspace and 403 again for an administrator whose remit does not cover the action,
 * so every write here carries the reason the trail needs.
 *
 * `options()` and `me()` exist so the React screens read their dropdowns and their
 * permissions from Django instead of typing them out - the only way the two stay in step.
 */
export const adminpanel = {
  me: () => api.get('/admin/me/').then((r) => r.data),
  options: () => api.get('/admin/options/').then((r) => r.data),

  users: (params) => api.get(`/admin/users/?${buildQuery(params)}`).then((r) => r.data),
  user: (id) => api.get(`/admin/users/${id}/`).then((r) => r.data),
  setUserState: (id, payload) => api.post(`/admin/users/${id}/state/`, payload).then((r) => r.data),
  grantWorkspace: (id, payload) =>
    api.post(`/admin/users/${id}/roles/grant/`, payload).then((r) => r.data),
  revokeWorkspace: (id, payload) =>
    api.post(`/admin/users/${id}/roles/revoke/`, payload).then((r) => r.data),

  tiers: () => api.get('/admin/tiers/').then((r) => r.data),
  assignTier: (id, payload) => api.post(`/admin/users/${id}/tier/`, payload).then((r) => r.data),

  verifications: (params) =>
    api.get(`/admin/verifications/pending/?${buildQuery(params)}`).then((r) => r.data),
  decide: (grantId, payload) =>
    api.post(`/admin/verifications/${grantId}/decide/`, payload).then((r) => r.data),
  decisionHistory: (params) =>
    api.get(`/admin/verifications/history/?${buildQuery(params)}`).then((r) => r.data),

  marketplaceSummary: () => api.get('/admin/marketplace/summary/').then((r) => r.data),
  listings: (params) =>
    api.get(`/admin/marketplace/listings/?${buildQuery(params)}`).then((r) => r.data),
  listingAction: (id, payload) =>
    api.post(`/admin/marketplace/listings/${id}/`, payload).then((r) => r.data),
  orders: (params) => api.get(`/admin/marketplace/orders/?${buildQuery(params)}`).then((r) => r.data),
  cancelOrder: (id, payload) =>
    api.post(`/admin/marketplace/orders/${id}/cancel/`, payload).then((r) => r.data),
  bookings: (params) =>
    api.get(`/admin/marketplace/bookings/?${buildQuery(params)}`).then((r) => r.data),
  cancelBooking: (id, payload) =>
    api.post(`/admin/marketplace/bookings/${id}/cancel/`, payload).then((r) => r.data),
  disputes: (params) =>
    api.get(`/admin/marketplace/disputes/?${buildQuery(params)}`).then((r) => r.data),

  analytics: (months) =>
    api.get(`/admin/analytics/overview/?${buildQuery({ months })}`).then((r) => r.data),
  /** Authenticated download: the token travels in the Authorization header, so we fetch a blob. */
  async exportReport({ report, fileFormat = 'csv', months } = {}) {
    const { data } = await api.get(
      `/admin/analytics/export/?${buildQuery({ report, file_format: fileFormat, months })}`,
      { responseType: 'blob' },
    )
    return data
  },

  aiHealth: (days) => api.get(`/admin/ai/health/?${buildQuery({ days })}`).then((r) => r.data),
  aiAlerts: (days) => api.get(`/admin/ai/alerts/?${buildQuery({ days })}`).then((r) => r.data),
}

export default adminpanel
