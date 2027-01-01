import { api, toFormData, tokenStore } from './api'

export async function register(payload) {
  const { data } = await api.post('/auth/register/', payload)
  return data
}

export async function login({ username, password }) {
  const { data } = await api.post('/auth/login/', { username, password })
  tokenStore.set({ access: data.access, refresh: data.refresh })
  return data
}

export async function logout() {
  try {
    if (tokenStore.access) {
      // The backend blacklists this refresh token, so it cannot mint new access tokens.
      await api.post('/auth/logout/', tokenStore.refresh ? { refresh: tokenStore.refresh } : {})
    }
  } catch {
    // A revoked or expired token must not trap the user in a signed-in shell.
  } finally {
    tokenStore.clear()
  }
  return true
}

export async function changePassword(payload) {
  const { data } = await api.post('/auth/password/change/', payload)
  return data
}

export async function requestPasswordReset(email) {
  const { data } = await api.post('/auth/password-reset/', { email })
  return data
}

export async function confirmPasswordReset(payload) {
  const { data } = await api.post('/auth/password-reset/confirm/', payload)
  return data
}

export async function fetchDeletionRequest() {
  const { data } = await api.get('/auth/account/deletion-request/')
  return data
}

export async function requestAccountDeletion(payload) {
  const { data } = await api.post('/auth/account/deletion-request/', payload)
  return data
}

export async function withdrawAccountDeletion() {
  const { data } = await api.delete('/auth/account/deletion-request/')
  return data
}

export async function fetchMe() {
  const { data } = await api.get('/auth/me/')
  return data
}

export async function switchWorkspace(role) {
  const { data } = await api.post('/auth/workspace/', { role })
  return data
}

export async function fetchProfile() {
  const { data } = await api.get('/auth/profile/')
  return data
}

export async function updateProfile(payload) {
  const hasAvatar = payload && payload.avatar instanceof File
  const body = hasAvatar ? toFormData(payload) : payload
  const { data } = await api.patch('/auth/profile/', body)
  return data
}
