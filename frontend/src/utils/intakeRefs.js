const STORAGE_PREFIX = 'agrisathi.intake_refs.'

/**
 * Remember server-generated reference codes locally so anonymous farmers still see
 * their submitted subsidies, relief claims, or requests after refreshing the page.
 */
export function loadIntakeRefs(bucket) {
  try {
    const raw = window.localStorage.getItem(`${STORAGE_PREFIX}${bucket}`)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter(Boolean) : []
  } catch {
    return []
  }
}

export function rememberIntakeRef(bucket, referenceCode) {
  if (!referenceCode) return
  try {
    const current = loadIntakeRefs(bucket)
    if (!current.includes(referenceCode)) {
      const next = [referenceCode, ...current].slice(0, 50)
      window.localStorage.setItem(`${STORAGE_PREFIX}${bucket}`, JSON.stringify(next))
    }
  } catch {
    /* ignore storage quota failures */
  }
}
