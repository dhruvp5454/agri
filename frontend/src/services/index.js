import { createResource } from './resource'
import { api, buildQuery, toFormData, unwrapList } from './api'

export { adminpanel } from './adminpanel'
export { audit } from './audit'
export { copilot } from './copilot'
export { insurance, insuranceClaimDocuments, insuranceClaims, insurancePolicies } from './insurance'
export { default as offline } from './offline'
export { planning, planningHarvestEntries, planningPlans, planningRiskFlags } from './planning'
export { trace, traceBatches, traceFarms, traceListings } from './trace'

export const farms = createResource('farms')

export const crops = {
  ...createResource('crops'),
  async upcomingHarvests() {
    const { data } = await api.get('/crops/upcoming_harvests/')
    return unwrapList(data)
  },
  async summary() {
    const { data } = await api.get('/crops/summary/')
    return data
  },
}

export const recommendations = {
  async predict(payload) {
    const { data } = await api.post('/recommendations/predict/', payload)
    return data
  },
  list: (params) => createResource('recommendations').list(params),
}

export const assistant = {
  async chat({ message, conversationId, farmContext }) {
    const { data } = await api.post('/assistant/chat/', {
      message,
      conversation_id: conversationId ?? null,
      farm_context: Boolean(farmContext),
    })
    return data
  },
  async conversations() {
    const { data } = await api.get('/assistant/conversations/')
    return unwrapList(data)
  },
  async messages(conversationId) {
    const { data } = await api.get(`/assistant/conversations/${conversationId}/messages/`)
    return unwrapList(data)
  },
  async removeConversation(conversationId) {
    await api.delete(`/assistant/conversations/${conversationId}/`)
    return true
  },
}

export const disease = {
  async predict(file, cropHint = '') {
    const form = toFormData({ image: file, crop_hint: cropHint })
    const { data } = await api.post('/disease-detection/predict/', form)
    return data
  },
  async history() {
    const { data } = await api.get('/disease-detection/history/')
    return unwrapList(data)
  },
}

export const weather = {
  current: (farmId) => api.get(`/weather/current/?${buildQuery({ farm: farmId })}`).then((r) => r.data),
  forecast: (farmId) => api.get(`/weather/forecast/?${buildQuery({ farm: farmId })}`).then((r) => r.data),
  alerts: (params) => createResource('weather/alerts').list(params),
  markRead: (id) => api.patch(`/weather/alerts/${id}/read/`).then((r) => r.data),
}

export const soilTests = createResource('soil-tests')
export const tasks = {
  ...createResource('tasks'),
  dashboard: () => api.get('/tasks/dashboard/').then((r) => r.data),
}
export const irrigation = {
  schedules: createResource('irrigation/schedules'),
  recommendations: (params) =>
    api.get(`/irrigation/recommendations/?${buildQuery(params)}`).then((r) => r.data),
  complete: (id, payload = {}) =>
    api.post(`/irrigation/schedules/${id}/complete/`, payload).then((r) => r.data),
  devices: createResource('irrigation/devices'),
  readings: createResource('irrigation/readings'),
  rotateDeviceKey: (id) =>
    api.post(`/irrigation/devices/${id}/rotate-key/`).then((r) => r.data),
  deviceReadings: (id) =>
    api.get(`/irrigation/devices/${id}/readings/`).then((r) => r.data),
}

export const marketPrices = {
  list: (params) => createResource('market-prices').list(params),
  latest: (params) =>
    api.get(`/market-prices/latest/?${buildQuery(params)}`).then((r) => r.data),
}

export const listings = createResource('marketplace/listings')
export const orders = {
  ...createResource('orders'),
  accept: (id) => api.post(`/orders/${id}/accept/`).then((r) => r.data),
  reject: (id) => api.post(`/orders/${id}/reject/`).then((r) => r.data),
  complete: (id) => api.post(`/orders/${id}/complete/`).then((r) => r.data),
  cancel: (id) => api.post(`/orders/${id}/cancel/`).then((r) => r.data),
}
export const inquiries = {
  ...createResource('marketplace/inquiries'),
  reply: (id, reply) =>
    api.post(`/marketplace/inquiries/${id}/reply/`, { reply }).then((r) => r.data),
  close: (id) => api.post(`/marketplace/inquiries/${id}/close/`).then((r) => r.data),
}
export const listingReviews = {
  ...createResource('marketplace/reviews'),
  reply: (id, reply) =>
    api.post(`/marketplace/reviews/${id}/reply/`, { reply }).then((r) => r.data),
}
export const deliveryAddresses = {
  ...createResource('delivery-addresses'),
  makeDefault: (id) => api.post(`/delivery-addresses/${id}/make-default/`).then((r) => r.data),
}
export const equipment = {
  ...createResource('equipment'),
  availability: (id, params) =>
    api.get(`/equipment/${id}/availability/?${buildQuery(params)}`).then((r) => r.data),
}
export const bookings = {
  ...createResource('equipment/bookings'),
  approve: (id) => api.post(`/equipment/bookings/${id}/approve/`).then((r) => r.data),
  reject: (id) => api.post(`/equipment/bookings/${id}/reject/`).then((r) => r.data),
  complete: (id) => api.post(`/equipment/bookings/${id}/complete/`).then((r) => r.data),
  cancel: (id) => api.post(`/equipment/bookings/${id}/cancel/`).then((r) => r.data),
}
export const maintenanceRecords = {
  ...createResource('maintenance-records'),
  summary: (params) =>
    api.get(`/maintenance-records/summary/?${buildQuery(params)}`).then((r) => r.data),
}
export const equipmentReviews = {
  ...createResource('equipment-reviews'),
  reply: (id, reply) =>
    api.post(`/equipment-reviews/${id}/reply/`, { reply }).then((r) => r.data),
}

export const transactions = createResource('finance/transactions')

export const vehicles = createResource('transport/vehicles')
export const transportRequests = {
  ...createResource('transport/requests'),
  accept: (id) => api.post(`/transport/requests/${id}/accept/`).then((r) => r.data),
  reject: (id) => api.post(`/transport/requests/${id}/reject/`).then((r) => r.data),
  start: (id) => api.post(`/transport/requests/${id}/start/`).then((r) => r.data),
  deliver: (id) => api.post(`/transport/requests/${id}/deliver/`).then((r) => r.data),
  cancel: (id) => api.post(`/transport/requests/${id}/cancel/`).then((r) => r.data),
}

export const facilities = createResource('storage/facilities')
export const storageBookings = {
  ...createResource('storage/bookings'),
  approve: (id) => api.post(`/storage/bookings/${id}/approve/`).then((r) => r.data),
  reject: (id) => api.post(`/storage/bookings/${id}/reject/`).then((r) => r.data),
  checkIn: (id) => api.post(`/storage/bookings/${id}/check_in/`).then((r) => r.data),
  release: (id) => api.post(`/storage/bookings/${id}/release/`).then((r) => r.data),
  cancel: (id) => api.post(`/storage/bookings/${id}/cancel/`).then((r) => r.data),
}

export const societies = {
  ...createResource('cooperative/societies'),
  join: (id, note) => api.post(`/cooperative/societies/${id}/join/`, { note }).then((r) => r.data),
  members: (id) => createResource(`cooperative/societies/${id}/members`).list(),
}
export const memberships = {
  ...createResource('cooperative/memberships'),
  approve: (id, note) => api.post(`/cooperative/memberships/${id}/approve/`, { note }).then((r) => r.data),
  reject: (id, note) => api.post(`/cooperative/memberships/${id}/reject/`, { note }).then((r) => r.data),
  leave: (id) => api.post(`/cooperative/memberships/${id}/leave/`).then((r) => r.data),
}
export const bulkPurchases = {
  ...createResource('cooperative/bulk-purchases'),
  close: (id) => api.post(`/cooperative/bulk-purchases/${id}/close/`).then((r) => r.data),
  mark: (id, status) => api.post(`/cooperative/bulk-purchases/${id}/mark/`, { status }).then((r) => r.data),
}
export const bulkSales = {
  ...createResource('cooperative/bulk-sales'),
  mark: (id, status) => api.post(`/cooperative/bulk-sales/${id}/mark/`, { status }).then((r) => r.data),
}

export const fieldVisits = {
  ...createResource('field/visits'),
  start: (id) => api.post(`/field/visits/${id}/start/`).then((r) => r.data),
  complete: (id, note) => api.post(`/field/visits/${id}/complete/`, { note }).then((r) => r.data),
  cancel: (id, note) => api.post(`/field/visits/${id}/cancel/`, { note }).then((r) => r.data),
}
export const observations = createResource('field/observations')
export const followUps = {
  ...createResource('field/follow-ups'),
  start: (id) => api.post(`/field/follow-ups/${id}/start/`).then((r) => r.data),
  complete: (id) => api.post(`/field/follow-ups/${id}/complete/`).then((r) => r.data),
  cancel: (id) => api.post(`/field/follow-ups/${id}/cancel/`).then((r) => r.data),
}

export const tickets = {
  ...createResource('support/tickets'),
  messages: (id) => createResource(`support/tickets/${id}/messages`).list(),
  addMessage: (id, payload) =>
    createResource(`support/tickets/${id}/messages`).create(payload),
  assign: (id, payload) => api.post(`/support/tickets/${id}/assign/`, payload).then((r) => r.data),
  respond: (id, payload) => api.post(`/support/tickets/${id}/respond/`, payload).then((r) => r.data),
  resolve: (id, payload) => api.post(`/support/tickets/${id}/resolve/`, payload).then((r) => r.data),
  close: (id, payload) => api.post(`/support/tickets/${id}/close/`, payload).then((r) => r.data),
  reopen: (id) => api.post(`/support/tickets/${id}/reopen/`).then((r) => r.data),
}

export const analytics = {
  summary: (params) => api.get(`/analytics/summary/?${buildQuery(params)}`).then((r) => r.data),
  monthly: (months = 12) => api.get(`/analytics/monthly/?months=${months}`).then((r) => r.data),
  byFarm: (params) => api.get(`/analytics/by-farm/?${buildQuery(params)}`).then((r) => r.data),
  byCrop: (params) => api.get(`/analytics/by-crop/?${buildQuery(params)}`).then((r) => r.data),
  yearly: () => api.get('/analytics/yearly/').then((r) => r.data),
}

export const schemes = createResource('schemes')
export const learning = {
  articles: createResource('learning/articles'),
  bookmarks: createResource('learning/bookmarks'),
  toggleBookmark: (id) => api.post(`/learning/articles/${id}/bookmark/`).then((r) => r.data),
}
export const community = {
  posts: createResource('community/posts'),
  replies: (postId) => createResource(`community/posts/${postId}/replies`).list(),
  addReply: (postId, payload) => createResource(`community/posts/${postId}/replies`).create(payload),
  acceptReply: (replyId) => api.post(`/community/replies/${replyId}/accept/`).then((r) => r.data),
  like: (postId) => api.post(`/community/posts/${postId}/like/`).then((r) => r.data),
  report: (postId, reason) => api.post(`/community/posts/${postId}/report/`, { reason }).then((r) => r.data),
}
export const consultations = {
  ...createResource('consultations'),
  createWithAttachment: (payload) =>
    api.post('/consultations/', toFormData(payload)).then((r) => r.data),
  cancel: (id) => api.post(`/consultations/${id}/cancel/`).then((r) => r.data),
  queue: () => api.get('/consultations/queue/').then((r) => r.data),
  claim: (id) => api.post(`/consultations/${id}/claim/`).then((r) => r.data),
  respond: (id, payload) => api.post(`/consultations/${id}/respond/`, payload).then((r) => r.data),
  all: (params) => api.get(`/consultations/all/?${buildQuery(params)}`).then((r) => r.data),
  experts: createResource('experts'),
  expertProfile: {
    get: () => api.get('/expert-profile/').then((r) => r.data),
    update: (payload) => api.patch('/expert-profile/', payload).then((r) => r.data),
  },
  availability: createResource('expert-availability'),
}

export const dashboard = {
  /** Aggregates for one workspace; the backend rejects roles the account does not hold. */
  load: (role) =>
    api.get('/dashboard/', { params: role ? { role } : undefined }).then((r) => r.data),
  overview: () => api.get('/platform/overview/').then((r) => r.data),
}

export const notifications = {
  list: (params) => createResource('notifications').list(params),
  unreadCount: () => api.get('/notifications/unread-count/').then((r) => r.data),
  markRead: (id) => api.post(`/notifications/${id}/read/`).then((r) => r.data),
  markAllRead: () => api.post('/notifications/mark-all-read/').then((r) => r.data),
  clearRead: () => api.post('/notifications/clear-read/').then((r) => r.data),
}

export const system = {
  integrations: () => api.get('/system/integrations/').then((r) => r.data),
}

export const reports = {
  list: (params) => createResource('reports').list(params),
  /** Authenticated download: token travels in the Authorization header, so we fetch a blob. */
  async download(type, { format = 'csv', ...params } = {}) {
    const { data } = await api.get(`/reports/${type}/?${buildQuery({ ...params, format })}`, {
      responseType: 'blob',
    })
    return data
  },
  triggerDownload(blob, filename) {
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },
}

function codesQuery(codes = [], extra = {}) {
  const params = { ...extra }
  if (Array.isArray(codes) && codes.length) params.codes = codes.join(',')
  const qs = buildQuery(params)
  return qs ? `?${qs}` : ''
}

export const intake = {
  subsidies: {
    async list(codes = []) {
      const { data } = await api.get(`/intake/subsidies/${codesQuery(codes)}`)
      return unwrapList(data)
    },
    async submit(payload) {
      if (payload.supporting_document instanceof File) {
        const form = new FormData()
        Object.entries(payload).forEach(([k, v]) => {
          if (v === undefined || v === null) return
          if (k === 'documents' && Array.isArray(v)) {
            form.append(k, JSON.stringify(v))
          } else {
            form.append(k, v)
          }
        })
        const { data } = await api.post('/intake/subsidies/', form)
        return data
      }
      const clean = { ...payload }
      delete clean.supporting_document
      const { data } = await api.post('/intake/subsidies/', clean)
      return data
    },
  },
  cropRelief: {
    async list(codes = []) {
      const { data } = await api.get(`/intake/crop-relief/${codesQuery(codes)}`)
      return unwrapList(data)
    },
    async submit(payload, photos = []) {
      const form = new FormData()
      Object.entries(payload).forEach(([k, v]) => {
        if (v !== undefined && v !== null) form.append(k, String(v))
      })
      photos.forEach((file) => {
        if (file instanceof File) form.append('photos', file)
      })
      const { data } = await api.post('/intake/crop-relief/', form)
      return data
    },
  },
  infrastructure: {
    async list(codes = [], requestType) {
      const extra = requestType ? { request_type: requestType } : {}
      const { data } = await api.get(`/intake/infrastructure/${codesQuery(codes, extra)}`)
      return unwrapList(data)
    },
    async submit(payload) {
      const { data } = await api.post('/intake/infrastructure/', payload)
      return data
    },
  },
  contact: {
    async list(codes = []) {
      const { data } = await api.get(`/intake/contact/${codesQuery(codes)}`)
      return unwrapList(data)
    },
    async sendMessage(payload) {
      if (payload.photo instanceof File) {
        const { data } = await api.post('/intake/contact/', toFormData(payload))
        return data
      }
      const clean = { ...payload }
      delete clean.photo
      const { data } = await api.post('/intake/contact/', clean)
      return data
    },
    async requestCallback(mobile) {
      const { data } = await api.post('/intake/contact/', {
        inquiry_type: 'callback',
        mobile,
      })
      return data
    },
  },
  assistant: {
    async ask({ message, language = 'gu', history = [] }) {
      const { data } = await api.post('/intake/assistant/', { message, language, history })
      return data
    },
  },
}
