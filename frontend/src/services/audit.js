import { api, buildQuery } from './api'

/**
 * Security & activity trail (admin workspace only - the server refuses everyone else).
 * `actions()` exists so the filter lists are read from Django instead of being typed out
 * in React, which is the only way the two stay in step.
 */
export const audit = {
  async events(params = {}) {
    const { data } = await api.get(`/audit/events/?${buildQuery(params)}`)
    return data
  },
  async summary(days = 30) {
    const { data } = await api.get(`/audit/summary/?${buildQuery({ days })}`)
    return data
  },
  async actions() {
    const { data } = await api.get('/audit/actions/')
    return data
  },
  async adminLog(params = {}) {
    const { data } = await api.get(`/audit/admin-log/?${buildQuery(params)}`)
    return data
  },
}
