import { api, buildQuery, unwrapList } from './api'

/**
 * AI Farm Copilot client.
 *
 * Every call hits a real /api/v1/copilot/ endpoint and returns the server's own answer —
 * nothing here invents a brief, a count or an AI claim.
 *
 *   GET    /copilot/brief/?farm=&date=        live prioritised daily brief (no write)
 *   GET    /copilot/checklist/?farm=          real due tasks + today's irrigation + high alerts
 *   GET    /copilot/sources/?farm=            allowed sources + this farmer's row counts
 *   GET    /copilot/briefs/                    saved snapshots (own rows, newest first)
 *   POST   /copilot/briefs/                    save today's brief as a snapshot
 *   DELETE /copilot/briefs/{id}/              delete one own snapshot
 *
 * `brief.mode` is the provenance marker: "rules" = assembled by the deterministic rules with
 * no AI; "ai" = an optional narrative was attached through the assistant provider. When it is
 * "rules" the server also sends `reason` ("no assistant API key configured"). The page shows
 * that verbatim and never implies an AI answer ran.
 */
export const copilot = {
  brief: (params = {}) =>
    api.get(`/copilot/brief/?${buildQuery(params)}`).then((r) => r.data),
  checklist: (params = {}) =>
    api.get(`/copilot/checklist/?${buildQuery(params)}`).then((r) => r.data),
  sources: (params = {}) =>
    api.get(`/copilot/sources/?${buildQuery(params)}`).then((r) => r.data),
  briefs: (params = {}) =>
    api.get(`/copilot/briefs/?${buildQuery(params)}`).then((r) => unwrapList(r.data)),
  saveBrief: (payload = {}) => api.post('/copilot/briefs/', payload).then((r) => r.data),
  removeBrief: (id) => api.delete(`/copilot/briefs/${id}/`).then(() => true),

  /** The farmer's own farms, for the brief's farm selector (real /farms/ rows). */
  farms: () => api.get(`/farms/?${buildQuery({ page_size: 100 })}`).then((r) => unwrapList(r.data)),
}
