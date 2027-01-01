import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { Check, ChevronDown, ShoppingBag, Sprout, Truck, Warehouse, Wrench } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { WORKSPACES } from '../layouts/nav'
import * as authService from '../services/auth'
import { errorMessage, fieldErrors } from '../utils/format'
import { Button, Field, FormErrors, TextInput } from '../components/ui'
import AuthShell from '../components/AuthShell'
import { useLanguage } from '../i18n/LanguageContext'

const PASSWORD_RULES =
  'At least 8 characters, not fully numeric, and not a commonly used password.'

/**
 * Mirrors accounts.models.SELF_SERVICE_ROLES through accounts.serializers.RegisterSerializer:
 * these five open up by themselves. Expert, cooperative, field officer, support and
 * administrator are withheld here and on the server, because a privileged workspace has
 * to be verified by a person, not selected by the applicant.
 */
const ROLE_CHOICES = [
  {
    value: 'farmer',
    label: 'Farmer',
    icon: Sprout,
    hint: 'Manage farms, crops, advisory, finance and sell produce.',
    dashboard: 'Farmer dashboard',
  },
  {
    value: 'buyer',
    label: 'Buyer',
    icon: ShoppingBag,
    hint: 'Browse available produce and send purchase requests.',
    dashboard: 'Buyer dashboard',
  },
  {
    value: 'equipment',
    label: 'Equipment provider',
    icon: Wrench,
    hint: 'List tractors and machinery, answer booking requests.',
    dashboard: 'Provider dashboard',
  },
  {
    value: 'transporter',
    label: 'Transporter',
    icon: Truck,
    hint: 'List your vehicles, quote trips and move farmer produce.',
    dashboard: 'Transport dashboard',
  },
  {
    value: 'warehouse',
    label: 'Warehouse operator',
    icon: Warehouse,
    hint: 'Offer godown, cold or hermetic storage and accept deposits.',
    dashboard: 'Storage dashboard',
  },
]

function RoleSelect({ value, onChange }) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef(null)
  const triggerRef = useRef(null)
  const optionRefs = useRef([])
  const selectedIndex = Math.max(
    ROLE_CHOICES.findIndex((choice) => choice.value === value),
    0,
  )
  const selected = ROLE_CHOICES[selectedIndex]
  const SelectedIcon = selected.icon

  useEffect(() => {
    if (!open) return undefined
    const closeOnOutside = (event) => {
      if (!rootRef.current?.contains(event.target)) setOpen(false)
    }
    document.addEventListener('pointerdown', closeOnOutside)
    return () => document.removeEventListener('pointerdown', closeOnOutside)
  }, [open])

  useEffect(() => {
    if (!open) return
    optionRefs.current[selectedIndex]?.focus()
  }, [open, selectedIndex])

  const close = () => {
    setOpen(false)
    triggerRef.current?.focus()
  }

  const pick = (choice) => {
    onChange(choice.value)
    close()
  }

  const focusOption = (index) => {
    const count = ROLE_CHOICES.length
    optionRefs.current[(index + count) % count]?.focus()
  }

  const onMenuKeyDown = (event) => {
    const currentIndex = optionRefs.current.indexOf(document.activeElement)
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      focusOption(currentIndex + 1)
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      focusOption(currentIndex - 1)
    } else if (event.key === 'Home') {
      event.preventDefault()
      focusOption(0)
    } else if (event.key === 'End') {
      event.preventDefault()
      focusOption(ROLE_CHOICES.length - 1)
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      if (ROLE_CHOICES[currentIndex]) pick(ROLE_CHOICES[currentIndex])
    } else if (event.key === 'Escape') {
      event.preventDefault()
      close()
    } else if (event.key === 'Tab') {
      setOpen(false)
    }
  }

  return (
    <div className="role-select" ref={rootRef}>
      <input type="hidden" name="role" value={value} />
      <button
        ref={triggerRef}
        type="button"
        className="role-select-trigger"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls="register-role-listbox"
        aria-label={`Register as ${selected.label}. Opens the ${selected.dashboard}.`}
        onClick={() => setOpen((state) => !state)}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault()
            setOpen(true)
          } else if (event.key === 'Escape') {
            setOpen(false)
          }
        }}
      >
        <span className="role-option-icon role-select-icon">
          <SelectedIcon size={17} aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="role-select-name">{selected.label}</span>
          <span className="role-option-dashboard">Opens the {selected.dashboard}</span>
          <span className="role-option-hint">{selected.hint}</span>
        </span>
        <span className="role-select-action" aria-hidden="true">
          <span className="role-select-action-label">Change</span>
          <ChevronDown size={15} className="role-select-chevron" />
        </span>
      </button>

      {open && (
        <div className="role-select-menu">
          <div className="role-select-head">
            <p>Choose a workspace</p>
            <span>{ROLE_CHOICES.length} open to join</span>
          </div>
          <div
            id="register-role-listbox"
            role="listbox"
            aria-label="Choose a workspace"
            className="role-select-list"
            onKeyDown={onMenuKeyDown}
          >
            {ROLE_CHOICES.map((choice, index) => {
              const Icon = choice.icon
              const isSelected = choice.value === value
              return (
                <button
                  key={choice.value}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  tabIndex={-1}
                  ref={(node) => {
                    optionRefs.current[index] = node
                  }}
                  onClick={() => pick(choice)}
                  className={`role-select-option ${isSelected ? 'is-selected' : ''}`}
                >
                  <span className="role-option-icon">
                    <Icon size={15} aria-hidden="true" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="role-option-title">{choice.label}</span>
                    <span className="role-option-dashboard">Opens the {choice.dashboard}</span>
                    <span className="role-option-hint">{choice.hint}</span>
                  </span>
                  <span className="role-option-check" aria-hidden="true">
                    <Check size={10} strokeWidth={3.5} />
                  </span>
                </button>
              )
            })}
          </div>
          <p className="role-select-foot">
            Expert, cooperative, field officer, support and administrator workspaces are not
            self-service — an administrator assigns them after verifying credentials.
          </p>
        </div>
      )}
    </div>
  )
}

export default function Register() {
  const { t } = useLanguage()
  const { isAuthenticated, signIn } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    password: '',
    password_confirm: '',
    role: 'farmer',
  })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)

  if (isAuthenticated) return <Navigate to="/" replace />

  const update = (key) => (event) => setForm({ ...form, [key]: event.target.value })

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await authService.register(form)
      setDone(true)
      await signIn({ username: form.username, password: form.password })
      // Return straight to the main Home portal after signup; farmers access their
      // dashboard and farm tools via "My Account" in the top bar.
      navigate('/', { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)

  return (
    <AuthShell
      eyebrow="New account"
      title="Create your AgriSathi account"
      subtitle="Pick the workspace you need. You can hold more than one later, but each new workspace has to be granted by an administrator."
      size="xl"
    >
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit} noValidate>
        <FormErrors errors={errors} />

        <fieldset className="sm:col-span-2">
          <legend className="label">{t('Register as')}</legend>
          <RoleSelect value={form.role} onChange={(role) => setForm({ ...form, role })} />
        </fieldset>

        <div className="divider sm:col-span-2" />

        <Field label="Username" htmlFor="username" error={errors.username} required className="sm:col-span-1">
          <TextInput id="username" autoComplete="username" required value={form.username} onChange={update('username')} error={errors.username} />
        </Field>
        <Field label="Email" htmlFor="email" error={errors.email} required className="sm:col-span-1">
          <TextInput id="email" type="email" autoComplete="email" required value={form.email} onChange={update('email')} error={errors.email} />
        </Field>
        <Field label="First name" htmlFor="first_name" error={errors.first_name}>
          <TextInput id="first_name" autoComplete="given-name" value={form.first_name} onChange={update('first_name')} error={errors.first_name} />
        </Field>
        <Field label="Last name" htmlFor="last_name" error={errors.last_name}>
          <TextInput id="last_name" autoComplete="family-name" value={form.last_name} onChange={update('last_name')} error={errors.last_name} />
        </Field>
        <Field
          label="Password"
          htmlFor="password"
          error={errors.password}
          hint={PASSWORD_RULES}
          required
          className="sm:col-span-2"
        >
          <TextInput id="password" type="password" autoComplete="new-password" required value={form.password} onChange={update('password')} error={errors.password} />
        </Field>
        <Field label="Confirm password" htmlFor="password_confirm" error={errors.password_confirm} required className="sm:col-span-2">
          <TextInput
            id="password_confirm"
            type="password"
            autoComplete="new-password"
            required
            value={form.password_confirm}
            onChange={update('password_confirm')}
            error={errors.password_confirm}
          />
        </Field>

        <div className="sm:col-span-2">
          <Button type="submit" loading={busy} className="w-full">
            {done ? 'Signing you in…' : 'Create account'}
          </Button>
        </div>
        {error && !done && (
          <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 sm:col-span-2" role="alert">
            {errorMessage(error)}
          </p>
        )}
      </form>

      <p className="mt-6 border-t border-forest-100 pt-5 text-center text-sm text-forest-500">
        {t('Already registered?')}{' '}
        <Link to="/login" className="link font-semibold">
          {t('Sign in')}
        </Link>
      </p>
    </AuthShell>
  )
}
