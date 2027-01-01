import { api, buildQuery, unwrapList } from './api'

/**
 * AI Farm Action Planner client.
 *
 * Every call hits a real /api/v1/planner/ endpoint and renders the server's own answer. The
 * client invents nothing: no cost figure, no confidence band, no weather claim. When the
 * backend sends `cost_min: null` plus `cost_unavailable_reason`, the page shows that reason.
 *
 *   GET   /planner/plan/?farm=&crop=&status=      stored plan + live data gaps (writes nothing)
 *   POST  /planner/generate/ {farm,crop}          re-read the records and persist the plan
 *   GET   /planner/actions/?farm=&crop=&status=   paginated history of your own actions
 *   GET   /planner/actions/{id}/                  one action, fully explained
 *   POST  /planner/actions/{id}/accept/           creates the real calendar task
 *   POST  /planner/actions/{id}/dismiss/          needs a reason
 *   POST  /planner/actions/{id}/schedule/         parks it on a date
 *   POST  /planner/actions/{id}/reopen/           brings a dismissed or expired suggestion back
 *   POST  /planner/actions/{id}/outcome/          records what actually happened
 *   GET   /planner/sources/?farm=                 which tables were read, with row counts
 *   GET   /planner/outcomes/?farm=                acceptance and outcome report over your rows
 *   GET   /planner/options/                       your farms, crops and the picklists
 */
export const planner = {
  plan: (params = {}) => api.get(`/planner/plan/?${buildQuery(params)}`).then((r) => r.data),
  generate: (payload = {}) => api.post('/planner/generate/', payload).then((r) => r.data),
  actions: (params = {}) =>
    api.get(`/planner/actions/?${buildQuery(params)}`).then((r) => unwrapList(r.data)),
  action: (id) => api.get(`/planner/actions/${id}/`).then((r) => r.data),
  accept: (id, payload = {}) =>
    api.post(`/planner/actions/${id}/accept/`, payload).then((r) => r.data),
  dismiss: (id, reason) =>
    api.post(`/planner/actions/${id}/dismiss/`, { reason }).then((r) => r.data),
  schedule: (id, date, note = '') =>
    api.post(`/planner/actions/${id}/schedule/`, { date, note }).then((r) => r.data),
  reopen: (id) => api.post(`/planner/actions/${id}/reopen/`, {}).then((r) => r.data),
  recordOutcome: (id, outcome, note = '') =>
    api.post(`/planner/actions/${id}/outcome/`, { outcome, note }).then((r) => r.data),
  sources: (params = {}) => api.get(`/planner/sources/?${buildQuery(params)}`).then((r) => r.data),
  outcomes: (params = {}) =>
    api.get(`/planner/outcomes/?${buildQuery(params)}`).then((r) => r.data),
  options: () => api.get('/planner/options/').then((r) => r.data),
}
