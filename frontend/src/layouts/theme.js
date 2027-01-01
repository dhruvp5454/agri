/**
 * Per-workspace visual theme.
 *
 * Class strings are written out in full, one literal per role, because Tailwind's JIT
 * scanner only keeps utilities it can see as complete strings in the source. Building a
 * class at runtime (`bg-${role}-600`) silently produces an unstyled page, so never
 * interpolate here.
 *
 * Nothing in this file is data. Numbers come from /api/v1/dashboard/; this only decides
 * which colour a workspace wears.
 */

export const ROLE_THEMES = {
  farmer: {
    label: 'Farmer',
    hero: 'bg-gradient-to-br from-forest-600 via-forest-800 to-forest-950',
    accentText: 'text-forest-600',
    accentBg: 'bg-forest-600',
    iconWrap: 'bg-forest-50 text-forest-700',
    softWrap: 'bg-forest-50 text-forest-800',
    chip: 'border-forest-100 bg-forest-50 text-forest-700 hover:bg-forest-100',
    heading: 'text-forest-900',
    rail: 'from-forest-600 to-forest-800',
    navActive: 'bg-forest-700 text-white shadow-card',
    navIcon: 'text-forest-500',
  },
  buyer: {
    label: 'Buyer',
    hero: 'bg-gradient-to-br from-market-600 via-market-800 to-market-950',
    accentText: 'text-market-600',
    accentBg: 'bg-market-600',
    iconWrap: 'bg-market-50 text-market-700',
    softWrap: 'bg-market-50 text-market-800',
    chip: 'border-market-100 bg-market-50 text-market-700 hover:bg-market-100',
    heading: 'text-market-900',
    rail: 'from-market-500 to-market-800',
    navActive: 'bg-market-700 text-white shadow-card',
    navIcon: 'text-market-500',
  },
  equipment: {
    label: 'Equipment Provider',
    hero: 'bg-gradient-to-br from-rig-600 via-rig-800 to-rig-950',
    accentText: 'text-rig-600',
    accentBg: 'bg-rig-600',
    iconWrap: 'bg-rig-50 text-rig-700',
    softWrap: 'bg-rig-50 text-rig-800',
    chip: 'border-rig-100 bg-rig-50 text-rig-700 hover:bg-rig-100',
    heading: 'text-rig-900',
    rail: 'from-rig-500 to-rig-800',
    navActive: 'bg-rig-700 text-white shadow-card',
    navIcon: 'text-rig-500',
  },
  expert: {
    label: 'Agricultural Expert',
    hero: 'bg-gradient-to-br from-scholar-600 via-scholar-800 to-scholar-950',
    accentText: 'text-scholar-600',
    accentBg: 'bg-scholar-600',
    iconWrap: 'bg-scholar-50 text-scholar-700',
    softWrap: 'bg-scholar-50 text-scholar-800',
    chip: 'border-scholar-100 bg-scholar-50 text-scholar-700 hover:bg-scholar-100',
    heading: 'text-scholar-900',
    rail: 'from-scholar-500 to-scholar-800',
    navActive: 'bg-scholar-700 text-white shadow-card',
    navIcon: 'text-scholar-500',
  },
  admin: {
    label: 'Administrator',
    hero: 'bg-gradient-to-br from-command-600 via-command-800 to-command-950',
    accentText: 'text-command-600',
    accentBg: 'bg-command-600',
    iconWrap: 'bg-command-50 text-command-700',
    softWrap: 'bg-command-50 text-command-800',
    chip: 'border-command-100 bg-command-50 text-command-700 hover:bg-command-100',
    heading: 'text-command-900',
    rail: 'from-command-500 to-command-800',
    navActive: 'bg-command-700 text-white shadow-card',
    navIcon: 'text-command-500',
  },
  transporter: {
    label: 'Transporter',
    hero: 'bg-gradient-to-br from-haul-600 via-haul-800 to-haul-950',
    accentText: 'text-haul-600',
    accentBg: 'bg-haul-600',
    iconWrap: 'bg-haul-50 text-haul-700',
    softWrap: 'bg-haul-50 text-haul-800',
    chip: 'border-haul-100 bg-haul-50 text-haul-700 hover:bg-haul-100',
    heading: 'text-haul-900',
    rail: 'from-haul-500 to-haul-800',
    navActive: 'bg-haul-700 text-white shadow-card',
    navIcon: 'text-haul-500',
  },
  warehouse: {
    label: 'Warehouse Operator',
    hero: 'bg-gradient-to-br from-chill-600 via-chill-800 to-chill-950',
    accentText: 'text-chill-600',
    accentBg: 'bg-chill-600',
    iconWrap: 'bg-chill-50 text-chill-700',
    softWrap: 'bg-chill-50 text-chill-800',
    chip: 'border-chill-100 bg-chill-50 text-chill-700 hover:bg-chill-100',
    heading: 'text-chill-900',
    rail: 'from-chill-500 to-chill-800',
    navActive: 'bg-chill-700 text-white shadow-card',
    navIcon: 'text-chill-500',
  },
  cooperative: {
    label: 'FPO / Cooperative Manager',
    hero: 'bg-gradient-to-br from-olive-600 via-olive-800 to-olive-950',
    accentText: 'text-olive-600',
    accentBg: 'bg-olive-600',
    iconWrap: 'bg-olive-50 text-olive-700',
    softWrap: 'bg-olive-50 text-olive-800',
    chip: 'border-olive-100 bg-olive-50 text-olive-700 hover:bg-olive-100',
    heading: 'text-olive-900',
    rail: 'from-olive-500 to-olive-800',
    navActive: 'bg-olive-700 text-white shadow-card',
    navIcon: 'text-olive-500',
  },
  field_officer: {
    label: 'Field Officer',
    hero: 'bg-gradient-to-br from-earth-600 via-earth-800 to-earth-950',
    accentText: 'text-earth-600',
    accentBg: 'bg-earth-600',
    iconWrap: 'bg-earth-50 text-earth-700',
    softWrap: 'bg-earth-50 text-earth-800',
    chip: 'border-earth-100 bg-earth-50 text-earth-700 hover:bg-earth-100',
    heading: 'text-earth-900',
    rail: 'from-earth-500 to-earth-800',
    navActive: 'bg-earth-700 text-white shadow-card',
    navIcon: 'text-earth-500',
  },
  support: {
    label: 'Support Staff',
    hero: 'bg-gradient-to-br from-relay-600 via-relay-800 to-relay-950',
    accentText: 'text-relay-600',
    accentBg: 'bg-relay-600',
    iconWrap: 'bg-relay-50 text-relay-700',
    softWrap: 'bg-relay-50 text-relay-800',
    chip: 'border-relay-100 bg-relay-50 text-relay-700 hover:bg-relay-100',
    heading: 'text-relay-900',
    rail: 'from-relay-500 to-relay-800',
    navActive: 'bg-relay-700 text-white shadow-card',
    navIcon: 'text-relay-500',
  },
}

/** Roles added later fall back to the farmer palette until they get their own entry. */
export function themeFor(role) {
  return ROLE_THEMES[role] || ROLE_THEMES.farmer
}

/**
 * Metric tiles keep a neutral colour unless the number itself deserves attention —
 * an overdue or awaiting-verification count should read urgent in every workspace.
 */
export const TONE_KEYS = {
  danger: [
    'overdue_tasks',
    'pending_verifications',
    'fallback_answers',
    'overdue_follow_ups',
    'high_severity',
    'urgent_tickets',
    'open_risk_flags',
    'risk_flags_open',
  ],
  warning: [
    'unread_alerts',
    'pending_tasks',
    'purchase_requests',
    'requests',
    'pending_orders',
    'queue_unclaimed',
    'articles_draft',
    'maintenance_items',
    'requests_waiting',
    'maintenance_vehicles',
    'maintenance_facilities',
    'join_requests',
    'open_purchases',
    'open_follow_ups',
    'unassigned_tickets',
    'open_tickets',
    'pending_user_tickets',
    'open_claims',
    'insurance_claims_open',
    'unsynced_changes',
    'unsynced_mutations',
  ],
  money: [
    'season_income',
    'season_expense',
    'month_net',
    'total_spend',
    'rental_revenue',
    'order_value',
    'freight_value',
    'storage_revenue',
    'insurance_paid_out',
  ],
}

export function toneForMetric(key, value) {
  if (TONE_KEYS.danger.includes(key)) return Number(value) > 0 ? 'danger' : 'ok'
  if (TONE_KEYS.warning.includes(key)) return Number(value) > 0 ? 'warning' : 'ok'
  if (TONE_KEYS.money.includes(key)) return 'money'
  return 'ok'
}

export const TILE_TONES = {
  ok: { wrap: 'bg-cream-100 text-forest-700', accent: 'text-forest-500' },
  money: { wrap: 'bg-earth-100 text-earth-700', accent: 'text-earth-500' },
  warning: { wrap: 'bg-cream-100 text-harvest-600', accent: 'text-harvest-500' },
  danger: { wrap: 'bg-red-50 text-red-700', accent: 'text-red-500' },
}
