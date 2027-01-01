import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { WORKSPACES, workspaceOwningPath } from '../layouts/nav'
import { errorMessage, fieldErrors } from '../utils/format'
import { Button, Field, FormErrors, TextInput } from '../components/ui'
import AuthShell from '../components/AuthShell'
import { useLanguage } from '../i18n/LanguageContext'

/**
 * Where a signed-in member should land after login:
 * - Default to the main Home portal (`/`) so farmers stay on the public website
 *   and open their Dashboard via "My Account" whenever they want (Amazon-style flow).
 * - If they were trying to open a specific protected page (`from`), send them there,
 *   unless it belonged to a different workspace's dashboard.
 */
function landingPath(from, workspace) {
  if (!from) return '/'
  const owner = workspaceOwningPath(from)
  return owner && owner !== workspace ? WORKSPACES[workspace].dashboardPath : from
}

export default function Login() {
  const { t } = useLanguage()
  const { signIn, isAuthenticated, user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ username: '', password: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  if (isAuthenticated) {
    const workspace = WORKSPACES[user?.workspace] ? user.workspace : 'farmer'
    return <Navigate to={landingPath(location.state?.from, workspace)} replace />
  }

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const me = await signIn(form)
      const workspace = WORKSPACES[me?.workspace] ? me.workspace : 'farmer'
      navigate(landingPath(location.state?.from, workspace), { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  return (
    <AuthShell
      eyebrow="Welcome back"
      title="Sign in to AgriSathi"
      subtitle="One login for every workspace. You land on the dashboard your account is approved for, and can switch from the dashboard menu at the top."
    >
      <form className="space-y-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Username" htmlFor="username" error={errors.username} required>
          <TextInput
            id="username"
            autoComplete="username"
            required
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
            error={errors.username}
          />
        </Field>
        <Field label="Password" htmlFor="password" error={errors.password} required>
          <TextInput
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            error={errors.password}
          />
        </Field>
        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-xs font-semibold text-forest-600 hover:underline">
            {t('Forgot your password?')}
          </Link>
        </div>
        <Button type="submit" loading={busy} className="w-full">
          Sign in
        </Button>
      </form>

      {error && !errors.non_field_errors && (
        <p className="mt-4 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {errorMessage(error)}
        </p>
      )}

      <div className="mt-6 border-t border-forest-100 pt-5 text-center text-sm text-forest-500">
        {t('New to AgriSathi?')}{' '}
        <Link to="/register" className="link font-semibold">
          {t('Create an account')}
        </Link>
      </div>
    </AuthShell>
  )
}
