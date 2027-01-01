import { api } from './api'
import { createResource } from './resource'

/**
 * Planning workspace endpoints (wave 3, app `planning`).
 * The orchestrator re-exports this module from services/index.js.
 */
export const planningPlans = createResource('planning/plans')
export const planningHarvestEntries = createResource('planning/harvest-entries')
export const planningRiskFlags = createResource('planning/risk-flags')

export const planning = {
  overview: () => api.get('/planning/overview/').then((r) => r.data),
  compute: (id) => api.post(`/planning/plans/${id}/compute/`, {}).then((r) => r.data),
  refreshRisks: (id) => api.post(`/planning/plans/${id}/refresh-risks/`, {}).then((r) => r.data),
  compare: (id) => api.get(`/planning/plans/${id}/compare/`).then((r) => r.data),
  activate: (id) => api.post(`/planning/plans/${id}/activate/`, {}).then((r) => r.data),
  close: (id) => api.post(`/planning/plans/${id}/close/`, {}).then((r) => r.data),
  acknowledgeFlag: (id) => api.post(`/planning/risk-flags/${id}/acknowledge/`, {}).then((r) => r.data),
  resolveFlag: (id, note = '') =>
    api.post(`/planning/risk-flags/${id}/resolve/`, { note }).then((r) => r.data),
}
