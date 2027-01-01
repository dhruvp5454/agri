import { api, buildQuery } from './api'

/**
 * Smart Farm Digital Twin client.
 *
 * The twin is a read model: these three calls return shapes the backend derived from the
 * farmer's own rows at that moment, and the page draws exactly what they say. Tile geometry,
 * growth stage, cost and health flags all come from the server - the client never computes a
 * size, never guesses a stage and never draws a boundary the backend did not derive from a
 * recorded area.
 *
 *   GET /twin/                 every farm this account owns, with plot counts
 *   GET /twin/farm/?farm=      the derived twin: tiles, weather, soil, irrigation, tasks, history
 *   GET /twin/plot/?farm=&crop= one tile opened: its records plus its planner actions
 */
export const twin = {
  farms: () => api.get('/twin/').then((r) => r.data),
  farm: (params = {}) => api.get(`/twin/farm/?${buildQuery(params)}`).then((r) => r.data),
  plot: (params = {}) => api.get(`/twin/plot/?${buildQuery(params)}`).then((r) => r.data),
}
