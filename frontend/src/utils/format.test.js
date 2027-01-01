import { describe, expect, it } from 'vitest'
import {
  dateOnly,
  dateTime,
  dayStatus,
  errorMessage,
  fieldErrors,
  labelsToOptions,
  money,
  num,
  percent,
  relativeTime,
  toDateInputValue,
} from './format'

/**
 * A local `yyyy-mm-dd` string offset from today. Built from the machine's own calendar so the
 * overdue/today/upcoming assertions hold whatever timezone the runner sits in — `Date.parse`
 * treats a bare date as UTC midnight, which is a day earlier in the Americas than in India.
 */
function localDate(offsetDays = 0) {
  const d = new Date()
  d.setHours(12, 0, 0, 0)
  d.setDate(d.getDate() + offsetDays)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

describe('money', () => {
  it('shows a dash for anything that is not a number, and never for a real zero', () => {
    expect(money(null)).toBe('—')
    expect(money(undefined)).toBe('—')
    expect(money('')).toBe('—')
    expect(money('abc')).toBe('—')
    expect(money(NaN)).toBe('—')
    // A zero balance is a fact, not a missing value.
    expect(money(0)).toBe('₹0.00')
  })

  it('formats rupees with two decimals', () => {
    expect(money(1234.5)).toBe('₹1,234.50')
  })

  it('shortens a large figure when asked to be compact', () => {
    const full = money(123456)
    const compact = money(123456, { compact: true })
    expect(compact).toMatch(/^₹/)
    expect(compact.length).toBeLessThan(full.length)
  })

  it('leaves a small figure unshortened even when compact is requested', () => {
    expect(money(1200, { compact: true })).toBe('₹1,200')
  })
})

describe('num and percent', () => {
  it('groups and rounds to the requested digits', () => {
    expect(num(1234.567)).toBe('1,234.57')
    expect(num(1234.567, 1)).toBe('1,234.6')
    expect(num(null)).toBe('—')
    expect(num(0)).toBe('0')
  })

  it('fixes percentages to one decimal by default', () => {
    expect(percent(12.345)).toBe('12.3%')
    expect(percent(12.345, 2)).toBe('12.35%')
    expect(percent(undefined)).toBe('—')
    expect(percent(0)).toBe('0.0%')
  })
})

describe('dateOnly', () => {
  it('renders a day-month-year label', () => {
    expect(dateOnly('2026-03-05')).toMatch(/05\s?Mar\s?2026/)
  })

  it('echoes an unparseable value rather than saying Invalid Date', () => {
    expect(dateOnly('not a date')).toBe('not a date')
    expect(dateOnly(null)).toBe('—')
  })
})

describe('dateTime and relativeTime', () => {
  it('keeps a time with the date', () => {
    expect(dateTime('2026-03-05T10:30:00')).toContain('2026')
  })

  it('relativises seconds and days', () => {
    expect(relativeTime(Date.now() - 30 * 1000)).toMatch(/30 seconds ago/)
    expect(relativeTime(Date.now() + 3 * 86400 * 1000)).toMatch(/in 3 days/)
    expect(relativeTime('')).toBe('—')
    expect(relativeTime('nonsense')).toBe('nonsense')
  })
})

describe('dayStatus', () => {
  it('classifies against the local calendar', () => {
    expect(dayStatus(localDate(-1))).toBe('overdue')
    expect(dayStatus(localDate(0))).toBe('today')
    expect(dayStatus(localDate(1))).toBe('upcoming')
  })

  it('keeps a completed task completed even when its date has passed', () => {
    expect(dayStatus(localDate(-4), { status: 'completed' })).toBe('completed')
  })

  it('calls a task with no date undated rather than overdue', () => {
    expect(dayStatus('')).toBe('undated')
    expect(dayStatus(null)).toBe('undated')
  })
})

describe('toDateInputValue', () => {
  it('maps an instant to its UTC calendar day for a date input', () => {
    expect(toDateInputValue('2026-03-05T18:30:00Z')).toBe('2026-03-05')
    expect(toDateInputValue('')).toBe('')
  })

  it('truncates a value it cannot parse to the ten characters a date input accepts', () => {
    expect(toDateInputValue('2026-03-05 18:30 custom')).toBe('2026-03-05')
    expect(toDateInputValue('2026-03-05')).toBe('2026-03-05')
  })
})

describe('errorMessage and fieldErrors', () => {
  const friendly = { friendly: { message: 'Cannot reach the AgriSathi server.', errors: { farm: ['This field is required.'] } } }

  it('prefers the normalised message, then the raw one, then the fallback', () => {
    expect(errorMessage(friendly)).toBe('Cannot reach the AgriSathi server.')
    expect(errorMessage(new Error('boom'))).toBe('boom')
    expect(errorMessage(null)).toBe('Something went wrong.')
    expect(errorMessage(null, 'Try again later')).toBe('Try again later')
  })

  it('exposes per-field errors and an empty object when there are none', () => {
    expect(fieldErrors(friendly)).toEqual({ farm: ['This field is required.'] })
    expect(fieldErrors(new Error('boom'))).toEqual({})
    expect(fieldErrors(undefined)).toEqual({})
  })
})

describe('labelsToOptions', () => {
  it('wraps bare strings and leaves prepared objects alone', () => {
    expect(labelsToOptions(['Rain', { value: 'x', label: 'Ex' }])).toEqual([
      { value: 'Rain', label: 'Rain' },
      { value: 'x', label: 'Ex' },
    ])
    expect(labelsToOptions([])).toEqual([])
  })
})
