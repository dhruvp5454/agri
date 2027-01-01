import { Languages } from 'lucide-react'
import { useLanguage } from './LanguageContext'

/**
 * Header language switcher. Changing it re-labels the shell at once (no reload) and
 * mirrors the choice to the account; `syncState` is shown so a signed-out visitor can
 * see the preference is only kept in this browser.
 */
export default function LanguageMenu({ className = '', id = 'ui-language' }) {
  const { language, languages, setLanguage, syncState, t } = useLanguage()

  return (
    <div className={`language-menu ${className}`}>
      <Languages size={15} className="language-menu-icon" aria-hidden="true" />
      <label className="sr-only" htmlFor={id}>
        {t('Interface language')}
      </label>
      <select
        id={id}
        value={language}
        onChange={(event) => setLanguage(event.target.value)}
        className="language-select"
        aria-label={t('Interface language')}
      >
        {languages.map((entry) => (
          <option key={entry.value} value={entry.value}>
            {entry.native}
          </option>
        ))}
      </select>
      {syncState === 'local-only' && (
        <span className="hidden text-[11px] text-forest-400 sm:inline" title="Saved in this browser only">
          this browser
        </span>
      )}
    </div>
  )
}
