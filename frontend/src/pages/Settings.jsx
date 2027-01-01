import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  KeyRound,
  Monitor,
  Moon,
  ShieldCheck,
  Sun,
  Trash2,
  XCircle,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { useToast } from '../context/ToastContext'
import {
  changePassword,
  fetchDeletionRequest,
  requestAccountDeletion,
  withdrawAccountDeletion,
} from '../services/auth'
import { system } from '../services'
import { useApi } from '../hooks/useApi'
import {
  Badge,
  Button,
  Card,
  ErrorState,
  Field,
  FormErrors,
  Loading,
  PageHeader,
  Select,
  TextArea,
  TextInput,
} from '../components/ui'
import { useLanguage } from '../i18n/LanguageContext'
import { LANGUAGE_META } from '../i18n/glossary'
import { speechCapabilities } from '../i18n/speech'
import { dateTime, errorMessage, fieldErrors } from '../utils/format'

function ChangePasswordCard() {
  const { signOut } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    current_password: '',
    new_password: '',
    new_password_confirm: '',
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const update = (key) => (event) => setForm((value) => ({ ...value, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await changePassword(form)
      toast.success('Password changed. Every other session was revoked — sign in again.')
      // The backend keeps the current access token only until it expires and has
      // already revoked the refresh token; clearing now avoids a half-dead session.
      await signOut()
      navigate('/login', { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)
  return (
    <Card
      title="Password"
      subtitle="Prove the current password, then choose a new one. All refresh tokens are revoked."
    >
      <form className="space-y-4" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />
        <Field label="Current password" htmlFor="current_password" error={errors.current_password} required>
          <TextInput
            id="current_password"
            type="password"
            autoComplete="current-password"
            required
            value={form.current_password}
            onChange={update('current_password')}
            error={errors.current_password}
          />
        </Field>
        <Field
          label="New password"
          htmlFor="new_password"
          error={errors.new_password}
          hint="At least 8 characters, not entirely numeric."
          required
        >
          <TextInput
            id="new_password"
            type="password"
            autoComplete="new-password"
            required
            value={form.new_password}
            onChange={update('new_password')}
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
            onChange={update('new_password_confirm')}
            error={errors.new_password_confirm}
          />
        </Field>
        {error && !Object.keys(errors).length && (
          <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
            {errorMessage(error)}
          </p>
        )}
        <Button type="submit" icon={ShieldCheck} loading={busy}>
          Change password
        </Button>
      </form>
    </Card>
  )
}

function AccountClosureCard() {
  const { signOut } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const deletion = useApi(() => fetchDeletionRequest(), [])
  const [form, setForm] = useState({ reason: '', password: '', confirmation: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const pending = deletion.data?.request?.status === 'pending'
  const update = (key) => (event) => setForm((value) => ({ ...value, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const data = await requestAccountDeletion(form)
      toast.success(data.message || 'Deletion request submitted for review.')
      await signOut()
      navigate('/login', { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  async function withdraw() {
    setBusy(true)
    try {
      const data = await withdrawAccountDeletion()
      toast.success(data.message || 'Deletion request withdrawn.')
      deletion.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  return (
    <Card
      title="Close my account"
      subtitle="A request is reviewed by the AgriSathi team. Financial and audit records are retained; your profile is anonymised on closure."
    >
      {deletion.loading ? (
        <Loading label="Checking for an open request…" rows={1} />
      ) : deletion.error ? (
        <ErrorState error={deletion.error} onRetry={deletion.reload} />
      ) : pending ? (
        <div className="space-y-3">
          <div className="flex items-start gap-3 rounded-lg border border-harvest-400/40 bg-cream-100 px-3 py-2.5 text-sm">
            <AlertTriangle size={18} className="mt-0.5 shrink-0 text-harvest-600" aria-hidden="true" />
            <div>
              <p className="font-semibold text-forest-900">Closure is awaiting review.</p>
              <p className="mt-0.5 text-xs text-forest-600">
                Requested {dateTime(deletion.data.request.created_at)}.
                {deletion.data.request.reason ? ` Reason: ${deletion.data.request.reason}` : ''}
              </p>
            </div>
          </div>
          <p className="text-xs text-forest-500">
            Withdrawing keeps the account exactly as it is now. If the team approves closure, this
            sign-in stops working and the public profile is anonymised.
          </p>
          <Button variant="secondary" onClick={withdraw} loading={busy}>
            Withdraw request
          </Button>
        </div>
      ) : (
        <form className="space-y-4" onSubmit={submit} noValidate>
          <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-xs text-red-700">
            <AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
            <p>
              This is a request, not an instant delete. It signs you out everywhere and marks the
              account for review. You can withdraw while it is pending.
            </p>
          </div>
          <FormErrors errors={errors} />
          <Field label="Why are you leaving? (optional)" htmlFor="deletion_reason" error={errors.reason}>
            <TextArea
              id="deletion_reason"
              rows={2}
              maxLength={500}
              value={form.reason}
              onChange={update('reason')}
            />
          </Field>
          <Field label="Current password" htmlFor="deletion_password" error={errors.password} required>
            <TextInput
              id="deletion_password"
              type="password"
              autoComplete="current-password"
              required
              value={form.password}
              onChange={update('password')}
              error={errors.password}
            />
          </Field>
          <Field
            label="Type DELETE to confirm"
            htmlFor="deletion_confirmation"
            error={errors.confirmation}
            required
          >
            <TextInput
              id="deletion_confirmation"
              value={form.confirmation}
              onChange={update('confirmation')}
              error={errors.confirmation}
              autoComplete="off"
            />
          </Field>
          {error && !Object.keys(errors).length && (
            <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
              {errorMessage(error)}
            </p>
          )}
          <Button type="submit" variant="danger" icon={Trash2} loading={busy} disabled={form.confirmation.trim().toUpperCase() !== 'DELETE'}>
            Request account closure
          </Button>
        </form>
      )}
    </Card>
  )
}

const THEME_CHOICES = [
  {
    value: 'system',
    label: 'Match my device',
    detail: 'Follows your operating system setting',
    icon: Monitor,
  },
  { value: 'light', label: 'Light', detail: 'Bright surfaces for daytime use', icon: Sun },
  { value: 'dark', label: 'Dark', detail: 'Low-glare green-black surfaces at night', icon: Moon },
]

export default function Settings() {
  const { user, refreshProfile, isAuthenticated } = useAuth()
  const { language, languages, setLanguage, coverage, syncState } = useLanguage()
  const { theme, setTheme, syncState: themeSync } = useTheme()
  const voice = speechCapabilities()
  const [busy, setBusy] = useState(false)
  const integrations = useApi(() => system.integrations(), [])

  const items = [
    {
      key: 'ai_assistant',
      title: 'AI Farming Assistant',
      detail: (i) => (i.mode === 'live' ? `Live provider · ${i.model}` : 'Offline knowledge-base answers'),
    },
    {
      key: 'crop_model',
      title: 'Crop Recommendation Model',
      detail: (i) => (i.configured ? 'Trained model loaded' : `Not trained yet — run: ${i.setup_hint}`),
    },
    {
      key: 'disease_model',
      title: 'Plant Disease Detection Model',
      detail: (i) => (i.configured ? 'Classifier loaded' : 'No classifier installed — see setup docs'),
    },
    { key: 'weather', title: 'Weather Data', detail: (i) => `${i.mode} · ${i.note}` },
    {
      key: 'market_data',
      title: 'Mandi Price Feed',
      detail: (i) => (i.mode === 'live' ? 'Live feed configured' : 'Seeded sample data (clearly labelled)'),
    },
  ]

  async function chooseLanguage(next) {
    setBusy(true)
    await setLanguage(next)
    setBusy(false)
    if (isAuthenticated) await refreshProfile().catch(() => {})
  }

  return (
    <div>
      <PageHeader
        title="Settings"
        description="Appearance, language, security and the status of optional integrations."
        breadcrumbs={[{ label: 'Account', to: '/dashboard' }, { label: 'Settings' }]}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Interface language" subtitle="Switches the app shell immediately — no reload, and the choice is remembered.">
          <div className="space-y-4">
            <Field label="Preferred language" htmlFor="preferred_language">
              <Select
                id="preferred_language"
                value={language}
                options={languages.map((entry) => ({ value: entry.value, label: `${entry.native} (${entry.name})` }))}
                onChange={(e) => chooseLanguage(e.target.value)}
                disabled={busy}
              />
            </Field>
            {syncState !== 'idle' && (
              <Badge tone={syncState === 'saved' ? 'success' : 'warning'}>
                {syncState === 'saved'
                  ? 'Saved to your account'
                  : syncState === 'browser'
                    ? 'Kept in this browser'
                    : isAuthenticated
                      ? 'Kept in this browser (account save failed)'
                      : 'Kept in this browser (not signed in)'}
              </Badge>
            )}
          </div>
          <p className="mt-4 text-xs text-forest-500">
            {coverage.reviewed} reviewed phrases cover navigation, page titles, buttons and status words.
            Long advisory text, article bodies and community posts stay in their original language — they are
            never machine-rewritten behind your back. Assistant answers in Hindi, Gujarati and Marathi depend on
            a configured AI provider; without one, replies come from the built-in English knowledge base and are
            labelled as such.
          </p>
        </Card>

        <Card
          title="Appearance"
          subtitle="Light, dark, or follow your device. The choice is saved to your account and applied before the page paints."
          action={
            <Badge tone={themeSync === 'local' ? 'warning' : 'success'}>
              {themeSync === 'local' ? 'This browser only' : 'Saved to your account'}
            </Badge>
          }
        >
          <div className="grid gap-2 sm:grid-cols-3">
            {THEME_CHOICES.map(({ value, label, detail, icon: Icon }) => {
              const active = theme === value
              return (
                <button
                  key={value}
                  type="button"
                  onClick={() => setTheme(value)}
                  aria-pressed={active}
                  className={`rounded-xl border p-3 text-left transition ${
                    active
                      ? 'border-forest-400 bg-forest-50 ring-1 ring-forest-300'
                      : 'border-forest-200 bg-white hover:border-forest-300 hover:bg-cream-50'
                  }`}
                >
                  <span className="flex items-center gap-2 text-sm font-semibold text-forest-900">
                    <Icon size={16} aria-hidden="true" />
                    {label}
                    {active && <CheckCircle2 size={14} className="ml-auto text-forest-600" aria-hidden="true" />}
                  </span>
                  <span className="mt-1 block text-xs text-forest-500">{detail}</span>
                </button>
              )
            })}
          </div>
          <p className="mt-3 text-xs text-forest-500">
            Dark mode restyles every surface, form control, table and status colour — it is not just a
            background swap. Native date pickers and scrollbars follow the same setting.
          </p>
        </Card>

        <Card title="Voice" subtitle="Runs in your browser. Nothing is uploaded.">
          <ul className="space-y-3 text-sm">
            <li className="flex items-start gap-3">
              <span className={voice.canSpeak ? 'mt-0.5 text-forest-600' : 'mt-0.5 text-harvest-600'}>
                {voice.canSpeak
                  ? <CheckCircle2 size={18} aria-hidden="true" />
                  : <XCircle size={18} aria-hidden="true" />}
              </span>
              <span>
                <span className="font-semibold text-forest-900">Read aloud</span>
                <span className="block text-xs text-forest-500">
                  {voice.canSpeak
                    ? `Available · ${voice.voiceCount} browser voices listed${voice.voiceCount ? '' : ' (still loading)'}`
                    : 'Not available in this browser. Every answer is still readable and typed as text.'}
                </span>
              </span>
            </li>
            <li className="flex items-start gap-3">
              <span className={voice.canListen ? 'mt-0.5 text-forest-600' : 'mt-0.5 text-harvest-600'}>
                {voice.canListen
                  ? <CheckCircle2 size={18} aria-hidden="true" />
                  : <XCircle size={18} aria-hidden="true" />}
              </span>
              <span>
                <span className="font-semibold text-forest-900">Voice input</span>
                <span className="block text-xs text-forest-500">
                  {voice.canListen
                    ? `Available · dictation runs in Chrome/Edge with the microphone permission you grant. The mic button on AI Assistant and Farm Copilot uses it in ${LANGUAGE_META[language]?.native || language}.`
                    : 'This browser has no speech-recognition API, so the mic button is not offered. Typing works everywhere.'}
                </span>
              </span>
            </li>
            {voice.note && (
              <li className="rounded-lg bg-cream-100 px-3 py-2 text-xs text-forest-600">{voice.note}</li>
            )}
          </ul>
        </Card>
        <Card title="Integration status" subtitle="Read live from the backend environment — nothing here is assumed.">
          {integrations.loading ? (
            <Loading label="Checking integrations…" rows={4} />
          ) : integrations.error ? (
            <ErrorState error={integrations.error} onRetry={integrations.reload} />
          ) : (
            <ul className="divide-y divide-forest-100">
              {items.map(({ key, title, detail }) => {
                const item = integrations.data?.integrations?.[key]
                if (!item) return null
                return (
                  <li key={key} className="flex items-start gap-3 py-3">
                    <span className={item.configured ? 'mt-0.5 text-forest-600' : 'mt-0.5 text-harvest-600'}>
                      {item.configured ? <CheckCircle2 size={18} aria-hidden="true" /> : <XCircle size={18} aria-hidden="true" />}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-forest-900">{title}</span>
                        <Badge tone={item.configured ? 'success' : 'warning'}>
                          {item.configured ? 'Ready' : 'Not configured'}
                        </Badge>
                      </span>
                      <span className="mt-0.5 block text-xs text-forest-500">{detail(item)}</span>
                      {item.missing_variable && (
                        <span className="mt-1 inline-flex items-center gap-1 rounded bg-cream-100 px-2 py-0.5 font-mono text-[11px] text-forest-700">
                          <KeyRound size={11} aria-hidden="true" /> {item.missing_variable}
                        </span>
                      )}
                    </span>
                  </li>
                )
              })}
            </ul>
          )}
        </Card>

        <ChangePasswordCard />
        <AccountClosureCard />

        <Card title="Account details" className="lg:col-span-2">
          <dl className="grid gap-4 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-forest-500">Username</dt>
              <dd className="mt-0.5 font-semibold text-forest-900">{user?.username}</dd>
            </div>
            <div>
              <dt className="text-forest-500">Email</dt>
              <dd className="mt-0.5 font-semibold text-forest-900">{user?.email || '—'}</dd>
            </div>
            <div>
              <dt className="text-forest-500">Database</dt>
              <dd className="mt-0.5 font-semibold text-forest-900">{integrations.data?.database || '—'}</dd>
            </div>
          </dl>
          <p className="mt-4 text-xs text-forest-500">
            AgriSathi stores your records in a local SQLite database. API keys live only in the backend .env
            file and are never sent to this browser.
          </p>
        </Card>
      </div>
    </div>
  )
}
