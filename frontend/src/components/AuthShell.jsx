import { Link } from 'react-router-dom'
import { ArrowLeft, Sprout } from 'lucide-react'
import { useLanguage } from '../i18n/LanguageContext'
import LanguageMenu from '../i18n/LanguageMenu'
import PublicNavbar from './public/PublicNavbar'
import PublicFooter from './public/PublicFooter'

/**
 * Clean White & Green Auth Shell matching the public portal.
 * Features top navigation pills (Home, About, Services, Contact), centered card,
 * and agronomic footer.
 */
export default function AuthShell({ eyebrow, title, subtitle, children, size = 'md' }) {
  const { t } = useLanguage()
  const widths = { md: 'max-w-xl', lg: 'max-w-2xl', xl: 'max-w-3xl' }

  return (
    <div className="min-h-screen bg-cream-50 text-forest-900 dark:bg-forest-950 dark:text-white flex flex-col justify-between">
      <PublicNavbar />

      <main className={`mx-auto ${widths[size] || 'max-w-xl'} w-full px-4 py-8 sm:px-6 my-auto`}>
        <div className="mb-3 flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 hover:text-emerald-800 hover:underline">
            <ArrowLeft size={13} /> {t('Back to home')}
          </Link>
          <LanguageMenu id="ui-language-auth" />
        </div>

        <div className="rounded-2xl border border-forest-200/80 bg-white p-6 sm:p-8 shadow-card dark:border-forest-800 dark:bg-forest-900">
          <div className="mb-6 text-center space-y-1.5">
            {eyebrow && (
              <span className="auth-eyebrow inline-block text-xs font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                {t(eyebrow)}
              </span>
            )}
            <h1 className="auth-title text-2xl font-extrabold text-forest-900 dark:text-white">
              {t(title)}
            </h1>
            {subtitle && (
              <p className="auth-lede text-xs sm:text-sm text-forest-600 dark:text-forest-400 leading-relaxed max-w-md mx-auto">
                {t(subtitle)}
              </p>
            )}
          </div>

          <div className="mt-4">{children}</div>
        </div>

        <div className="mt-4 text-center text-xs text-forest-500">
          <span>AgriSathi Farmer Portal · All workspaces unified</span>
        </div>
      </main>

      <PublicFooter />
    </div>
  )
}
