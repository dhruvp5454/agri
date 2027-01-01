import { api, buildQuery, toFormData, unwrapList } from './api'

/**
 * Generic REST resource used by most AgriSathi modules.
 * Keeps page code short and guarantees consistent query/payload handling.
 */
export function createResource(path, { formData = false } = {}) {
  const base = () => `/${path}`.replace(/\/+/g, '/')
  return {
    path: base(),
    async list(params = {}) {
      const { data } = await api.get(`${base()}/?${buildQuery(params)}`)
      return unwrapList(data)
    },
    async get(id) {
      const { data } = await api.get(`${base()}/${id}/`)
      return data
    },
    async create(payload) {
      const { data } = formData
        ? await api.post(`${base()}/`, toFormData(payload))
        : await api.post(`${base()}/`, payload)
      return data
    },
    async update(id, payload) {
      const { data } = formData
        ? await api.patch(`${base()}/${id}/`, toFormData(payload))
        : await api.patch(`${base()}/${id}/`, payload)
      return data
    },
    async remove(id) {
      await api.delete(`${base()}/${id}/`)
      return true
    },
    async action(id, name, payload = {}) {
      const { data } = await api.post(`${base()}/${id}/${name}/`, payload)
      return data
    },
  }
}
