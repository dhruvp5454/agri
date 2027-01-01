import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { updateProfile } from '../services/auth'
import { useAuth } from '../context/AuthContext'
import { GLOSSARY, LANGUAGE_META, LANGUAGE_ORDER, glossaryCoverage, translate } from './glossary'

const STORAGE_KEY = 'agrisathi.ui-language'
const SUPPORTED = new Set(LANGUAGE_ORDER)

const LanguageContext = createContext(null)

function readStored() {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY)
    return SUPPORTED.has(value) ? value : null
  } catch {
    return null
  }
}

/**
 * Interface language + voice settings for the whole app (spec §7).
 *
 * The choice is kept in this browser immediately, and mirrored to the account's
 * `preferred_language` so it follows the farmer to another device. `syncState` says
 * honestly which of the two happened: a signed-out visitor gets `local-only` and the
 * Settings page says so instead of pretending the server stored it.
 */
export function LanguageProvider({ children }) {
  const { isAuthenticated, profile } = useAuth()
  const [language, setLanguage] = useState(() => readStored() ?? profile?.preferred_language ?? 'en')
  const [syncState, setSyncState] = useState('idle')

  // A profile loaded after mount (sign-in, or a slow /me) supplies the language when this
  // browser has no explicit choice yet. The same comparison tells the Settings page whether
  // what is on screen is actually the account's stored choice, instead of assuming failure.
  useEffect(() => {
    const stored = readStored()
    const fromProfile = profile?.preferred_language
    if (!stored && fromProfile && SUPPORTED.has(fromProfile)) setLanguage(fromProfile)
    if (isAuthenticated && SUPPORTED.has(fromProfile)) {
      setSyncState(fromProfile === language ? 'saved' : 'browser')
    }
  }, [profile, isAuthenticated, language])

  useEffect(() => {
    document.documentElement.lang = language
  }, [language])

  const choose = useCallback(async (next) => {
    if (!SUPPORTED.has(next)) return
    setLanguage(next)
    try {
      window.localStorage.setItem(STORAGE_KEY, next)
    } catch {
      /* private mode: the in-memory choice still applies for this visit */
    }
    if (!isAuthenticated) {
      setSyncState('local-only')
      return
    }
    try {
      await updateProfile({ preferred_language: next })
      setSyncState('saved')
    } catch {
      setSyncState('local-only')
    }
  }, [isAuthenticated])

  const value = useMemo(() => {
    const meta = LANGUAGE_META[language] ?? LANGUAGE_META.en
    const coverage = glossaryCoverage()
    return {
      language,
      meta,
      speechTag: meta.speechTag,
      languages: LANGUAGE_ORDER.map((code) => ({ value: code, ...LANGUAGE_META[code] })),
      // `t` takes English source text, so an untranslated phrase stays English rather
      // than appearing in a machine-guessed form.
      t: (text) => translate(text, language),
      coverage,
      isTranslated: (text) => Boolean(GLOSSARY[text]),
      syncState,
      setLanguage: choose,
      // English always resolves; the other three are the reviewed scope.
      translatedRatio: language === 'en' ? 1 : coverage.reviewed / Math.max(coverage.total, 1),
    }
  }, [language, choose, syncState])

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useLanguage() {
  const ctx = useContext(LanguageContext)
  if (!ctx) throw new Error('useLanguage must be used inside LanguageProvider')
  return ctx
}
