import { describe, expect, it } from 'vitest'
import { GLOSSARY, LANGUAGE_META, LANGUAGE_ORDER, glossaryCoverage, translate } from './glossary'

const entries = Object.entries(GLOSSARY)
const DEVANAGARI = /[\u0900-\u097F]/
const GUJARATI = /[\u0A80-\u0AFF]/

describe('language list', () => {
  it('offers English, Hindi, Gujarati and Marathi in that order', () => {
    expect(LANGUAGE_ORDER).toEqual(['en', 'hi', 'gu', 'mr'])
  })

  it('gives every language a display name, its own script name and an India speech tag', () => {
    for (const code of LANGUAGE_ORDER) {
      const meta = LANGUAGE_META[code]
      expect(meta, `missing metadata for ${code}`).toBeTruthy()
      expect(meta.name).toBeTruthy()
      expect(meta.native).toBeTruthy()
      expect(meta.speechTag).toBe(`${code}-IN`)
    }
  })
})

describe('glossary shape', () => {
  it('holds exactly three translations for every English key', () => {
    for (const [key, value] of entries) {
      expect(Array.isArray(value), key).toBe(true)
      expect(value, key).toHaveLength(3)
      value.forEach((text, i) => {
        expect(typeof text, `${key}[${i}]`).toBe('string')
        expect(text.trim(), `${key}[${i}] is blank`).not.toBe('')
      })
    }
  })

  it('keeps every key trimmed', () => {
    for (const key of Object.keys(GLOSSARY)) {
      expect(key).toBe(key.trim())
    }
  })

  it('never lets two spellings of the same label drift apart', () => {
    // Lookup is an exact string match, so "Equipment provider" (the register form) and
    // "Equipment Provider" (the sidebar) are two keys, not one. That duplication is untidy
    // but safe while they hold the same text — this stops a fix landing in only one of them.
    const byNormalised = new Map()
    for (const [key, value] of entries) {
      const normalised = key.toLowerCase()
      const previous = byNormalised.get(normalised)
      if (!previous) {
        byNormalised.set(normalised, key)
        continue
      }
      expect(GLOSSARY[previous], `"${key}" and "${previous}" must translate identically`).toEqual(value)
    }
  })

  it('writes Hindi and Marathi in Devanagari and Gujarati in its own script', () => {
    // The realistic mistake in a three-column table is pasting the wrong script into a column.
    for (const [key, [hi, gu, mr]] of entries) {
      expect(DEVANAGARI.test(hi), `Hindi for "${key}" has no Devanagari`).toBe(true)
      expect(GUJARATI.test(gu), `Gujarati for "${key}" has no Gujarati letters`).toBe(true)
      expect(DEVANAGARI.test(mr), `Marathi for "${key}" has no Devanagari`).toBe(true)
    }
  })
})

describe('translate', () => {
  it('always resolves English, for every reviewed phrase', () => {
    for (const key of Object.keys(GLOSSARY)) {
      expect(translate(key, 'en')).toBe(key)
    }
  })

  it('picks the right column for each language', () => {
    for (const [key, value] of entries) {
      expect(translate(key, 'hi')).toBe(value[0])
      expect(translate(key, 'gu')).toBe(value[1])
      expect(translate(key, 'mr')).toBe(value[2])
    }
  })

  it('leaves an unreviewed phrase in English rather than guessing', () => {
    expect(translate('A phrase nobody has reviewed yet', 'hi')).toBe('A phrase nobody has reviewed yet')
    expect(translate('A phrase nobody has reviewed yet', 'gu')).toBe('A phrase nobody has reviewed yet')
  })

  it('passes empty input through untouched', () => {
    expect(translate('', 'hi')).toBe('')
    expect(translate(null, 'hi')).toBe(null)
  })
})

describe('sign-in and registration copy', () => {
  // The screens a farmer meets before an account exists; a missing entry here is what made
  // the register form render half in Hindi and half in English.
  const AUTH_PHRASES = [
    'Username',
    'Email',
    'Email address',
    'Password',
    'First name',
    'Last name',
    'Confirm password',
    'New password',
    'Confirm new password',
    'Create account',
    'Create an account',
    'Sign in',
    'Signing you in…',
    'Register as',
    'New account',
    'Welcome back',
    'Account recovery',
    'Forgot your password?',
    'Already registered?',
    'New to AgriSathi?',
    'Back to home',
    'Back to sign in',
    'Send reset link',
    'Set new password',
  ]

  it('reviews every label the auth screens show', () => {
    for (const phrase of AUTH_PHRASES) {
      expect(GLOSSARY[phrase], `auth phrase missing from the glossary: "${phrase}"`).toBeTruthy()
    }
  })
})

describe('glossaryCoverage', () => {
  it('reports the real number of phrases, not a claimed one', () => {
    const coverage = glossaryCoverage()
    expect(coverage.total).toBe(entries.length)
    expect(coverage.reviewed).toBeLessThanOrEqual(coverage.total)
    // Every entry in this file is fully translated, so the two numbers must agree.
    expect(coverage.reviewed).toBe(coverage.total)
  })
})
