import { useState } from 'react'
import { Mail } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button, Field, FormErrors, TextInput } from '../components/ui'
import AuthShell from '../components/AuthShell'
import { requestPasswordReset } from '../services/auth'
import { errorMessage, fieldErrors } from '../utils/format'
import { useLanguage } from '../i18n/LanguageContext'

export default function ForgotPassword() {
  const { t } = useLanguage()
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await requestPasswordReset(email)
      setSent(true)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  if (sent) {
    return (
      <AuthShell
        eyebrow="Account recovery"
        title="Check your email"
        subtitle="If that address belongs to an AgriSathi account, a single-use reset link is on its way."
      >
        <span className="auth-icon-badge">
          <Mail size={20} aria-hidden="true" />
        </span>
        <p className="mt-4 text-sm leading-relaxed text-forest-600">
          We sent the link to <span className="font-semibold text-forest-900">{email}</span>. The
          response is the same whether or not the address is registered, so nobody can use this
          page to discover who has an account.
        </p>
        <p className="auth-note mt-4">
          Local development without an email provider: the link is printed in the backend console
          (the terminal running <code className="font-mono">manage.py runserver</code>). It expires
          after one hour.
        </p>
        <div className="mt-5 flex flex-wrap gap-2">
          <Link to="/login" className="btn-primary">{t('Back to sign in')}</Link>
          <Button variant="secondary" onClick={() => setSent(false)}>{t('Use another email')}</Button>
        </div>
      </AuthShell>
    )
  }

  return (
    <AuthShell
      eyebrow="Account recovery"
      title="Forgot your password?"
      subtitle="Enter the email address on your account and we will send a single-use reset link."
    >
      <form className="space-y-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Email address" htmlFor="email" error={errors.email} required>
          <TextInput
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            error={errors.email}
          />
        </Field>
        <Button type="submit" loading={busy} className="w-full">
          Send reset link
        </Button>
      </form>
      {error && !errors.email && (
        <p className="mt-4 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {errorMessage(error)}
        </p>
      )}
      <p className="mt-6 border-t border-forest-100 pt-5 text-center text-sm text-forest-500">
        {t('Remembered it?')}{' '}
        <Link to="/login" className="link font-semibold">{t('Back to sign in')}</Link>
      </p>
    </AuthShell>
  )
}
