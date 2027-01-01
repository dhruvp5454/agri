import { useState } from 'react'
import { CheckCircle2, KeyRound } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { Button, Field, FormErrors, TextInput } from '../components/ui'
import AuthShell from '../components/AuthShell'
import { confirmPasswordReset } from '../services/auth'
import { errorMessage, fieldErrors } from '../utils/format'
import { useLanguage } from '../i18n/LanguageContext'

export default function ResetPassword() {
  const { t } = useLanguage()
  const [params] = useSearchParams()
  const uid = params.get('uid') || ''
  const token = params.get('token') || ''
  const [form, setForm] = useState({ new_password: '', new_password_confirm: '' })
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const linkMissing = !uid || !token

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await confirmPasswordReset({ uid, token, ...form })
      setDone(true)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  if (done) {
    return (
      <AuthShell
        eyebrow="Account recovery"
        title="Password updated"
        subtitle="Every previous refresh token was revoked. Sign in with the new password on each device."
      >
        <span className="auth-icon-badge">
          <CheckCircle2 size={20} aria-hidden="true" />
        </span>
        <p className="mt-4 text-sm leading-relaxed text-forest-600">
          Your new password is active now. For safety, other devices that were signed in will have
          to enter it again.
        </p>
        <Link to="/login" className="btn-primary mt-5">{t('Sign in')}</Link>
      </AuthShell>
    )
  }

  if (linkMissing) {
    return (
      <AuthShell
        eyebrow="Account recovery"
        title="This link is incomplete"
        subtitle="The reset link needs both its account code and token."
      >
        <span className="auth-icon-badge text-harvest-600">
          <KeyRound size={20} aria-hidden="true" />
        </span>
        <p className="mt-4 text-sm leading-relaxed text-forest-600">
          Request a fresh reset link — links expire after one hour and after a successful password
          change.
        </p>
        <Link to="/forgot-password" className="btn-primary mt-5">{t('Request a new link')}</Link>
      </AuthShell>
    )
  }

  return (
    <AuthShell
      eyebrow="Account recovery"
      title="Choose a new password"
      subtitle="At least 8 characters, not entirely numeric, and not a commonly used password."
    >
      <form className="space-y-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="New password" htmlFor="new_password" error={errors.new_password} required>
          <TextInput
            id="new_password"
            type="password"
            autoComplete="new-password"
            required
            value={form.new_password}
            onChange={(event) => setForm({ ...form, new_password: event.target.value })}
            error={errors.new_password}
          />
        </Field>
        <Field
          label="Confirm new password"
          htmlFor="new_password_confirm"
          error={errors.new_password_confirm}
          required
        >
          <TextInput
            id="new_password_confirm"
            type="password"
            autoComplete="new-password"
            required
            value={form.new_password_confirm}
            onChange={(event) => setForm({ ...form, new_password_confirm: event.target.value })}
            error={errors.new_password_confirm}
          />
        </Field>
        <Button type="submit" loading={busy} className="w-full">
          Set new password
        </Button>
      </form>
      {error && !Object.keys(errors).length && (
        <p className="mt-4 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {errorMessage(error)}
        </p>
      )}
      <p className="mt-6 border-t border-forest-100 pt-5 text-center text-sm text-forest-500">
        <Link to="/forgot-password" className="link">{t('Request a new link')}</Link>
      </p>
    </AuthShell>
  )
}
