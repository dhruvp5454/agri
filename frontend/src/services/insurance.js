import { api, unwrapList } from './api'
import { createResource } from './resource'

/**
 * Crop insurance endpoints (wave 3, app `insurance`).
 *
 * The orchestrator re-exports this module from services/index.js; pages import it directly
 * from '../../services/insurance' so this app never depends on a shared file it does not own.
 *
 * Permission truth lives in Django: every `can_*` boolean below comes from the serializer,
 * which computes it from the same predicates the endpoint enforces on the locked row. React
 * hiding a button is decoration; these flags only tell the page what the server already knows.
 */

export const insurancePolicies = createResource('insurance/policies')
export const insuranceClaims = createResource('insurance/claims')
// Evidence files: read + delete only (upload happens through the nested claim action below).
export const insuranceClaimDocuments = createResource('insurance/claim-documents')

export const insurance = {
  summary: () => api.get('/insurance/summary/').then((r) => r.data),

  // Convenience listers (used by the standalone Evidence page).
  listClaims: (params = {}) => insuranceClaims.list(params),
  listAllDocuments: (params = {}) => insuranceClaimDocuments.list(params),

  // ---- claim status machine (each returns the re-serialised claim) ----
  submit: (id) => api.post(`/insurance/claims/${id}/submit/`, {}).then((r) => r.data),
  withdraw: (id, note = '') =>
    api.post(`/insurance/claims/${id}/withdraw/`, { note }).then((r) => r.data),
  requestReview: (id, note = '') =>
    api.post(`/insurance/claims/${id}/request-review/`, { note }).then((r) => r.data),
  settle: (id, settlementAmount, note = '') =>
    api
      .post(`/insurance/claims/${id}/settle/`, { settlement_amount: settlementAmount, note })
      .then((r) => r.data),
  decline: (id, note) =>
    api.post(`/insurance/claims/${id}/decline/`, { note }).then((r) => r.data),
  close: (id, note = '') =>
    api.post(`/insurance/claims/${id}/close/`, { note }).then((r) => r.data),

  // ---- evidence (nested under the claim so the server knows which one) ----
  documents: (id) => api.get(`/insurance/claims/${id}/documents/`).then((r) => unwrapList(r.data)),
  addDocument: (id, formData) =>
    api.post(`/insurance/claims/${id}/documents/`, formData).then((r) => r.data),
  uploadDocument: (id, { file, label = '' } = {}) => {
    const fd = new FormData()
    if (file) fd.append('file', file)
    if (label) fd.append('label', label)
    return api.post(`/insurance/claims/${id}/documents/`, fd).then((r) => r.data)
  },
  deleteDocument: (documentId) =>
    api.delete(`/insurance/claim-documents/${documentId}/`).then(() => true),

  // ---- audit trail (plain array, oldest event first) ----
  timeline: (id) => api.get(`/insurance/claims/${id}/timeline/`).then((r) => r.data),
}
