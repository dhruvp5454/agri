import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Camera, Save, UserCircle2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { updateProfile } from '../services/auth'
import { useToast } from '../context/ToastContext'
import {
  Badge,
  Button,
  Card,
  Field,
  FormErrors,
  Loading,
  PageHeader,
  Select,
  TextInput,
} from '../components/ui'
import { LANGUAGES } from '../utils/constants'
import { dateTime, errorMessage, fieldErrors } from '../utils/format'

export default function Profile() {
  const { profile, user, refreshProfile } = useAuth()
  const toast = useToast()
  const fileRef = useRef(null)
  const [form, setForm] = useState(null)
  const [avatarFile, setAvatarFile] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (profile && !form) {
      setForm({
        full_name: profile.full_name || '',
        phone: profile.phone || '',
        location: profile.location || '',
        state: profile.state || '',
        preferred_language: profile.preferred_language || 'en',
        farming_experience_years: String(profile.farming_experience_years ?? 0),
      })
    }
  }, [profile, form])

  if (!profile || !form) {
    return <Loading label="Loading your profile…" />
  }

  const update = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }))

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const payload = { ...form, farming_experience_years: Number(form.farming_experience_years) || 0 }
      if (avatarFile) payload.avatar = avatarFile
      await updateProfile(payload)
      await refreshProfile()
      setAvatarFile(null)
      toast.success('Profile saved.')
    } catch (err) {
      setError(err)
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const errors = fieldErrors(error)
  const completion = profile.completion_percent ?? 0

  return (
    <div>
      <PageHeader
        title="My Profile"
        description="Your details help tailor crop advice, language and report labels."
        breadcrumbs={[{ label: 'Account', to: '/dashboard' }, { label: 'My Profile' }]}
      />

      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <Card title="Farmer details">
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={save} noValidate>
            <FormErrors errors={errors} />
            <Field label="Full name" htmlFor="full_name" error={errors.full_name} className="sm:col-span-2">
              <TextInput id="full_name" value={form.full_name} onChange={update('full_name')} />
            </Field>
            <Field label="Phone" htmlFor="phone" error={errors.phone} hint="Digits, + - and spaces only.">
              <TextInput id="phone" value={form.phone} onChange={update('phone')} error={errors.phone} inputMode="tel" />
            </Field>
            <Field label="Preferred language" htmlFor="preferred_language" error={errors.preferred_language}>
              <Select id="preferred_language" value={form.preferred_language} options={LANGUAGES} onChange={update('preferred_language')} />
            </Field>
            <Field label="Village / town" htmlFor="location" error={errors.location}>
              <TextInput id="location" value={form.location} onChange={update('location')} />
            </Field>
            <Field label="State" htmlFor="state" error={errors.state}>
              <TextInput id="state" value={form.state} onChange={update('state')} />
            </Field>
            <Field label="Farming experience (years)" htmlFor="farming_experience_years" error={errors.farming_experience_years}>
              <TextInput
                id="farming_experience_years"
                type="number"
                min="0"
                max="80"
                value={form.farming_experience_years}
                onChange={update('farming_experience_years')}
              />
            </Field>
            <div className="sm:col-span-2 flex items-end gap-3">
              <div>
                <span className="label">Photo</span>
                <div className="flex items-center gap-2">
                  <Button variant="secondary" icon={Camera} onClick={() => fileRef.current?.click()} type="button">
                    Choose image
                  </Button>
                  <span className="text-xs text-forest-500">
                    {avatarFile ? avatarFile.name : profile.avatar ? 'Current photo on file' : 'No photo yet'}
                  </span>
                  <input
                    ref={fileRef}
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="hidden"
                    onChange={(event) => setAvatarFile(event.target.files?.[0] || null)}
                  />
                </div>
              </div>
            </div>
            <div className="sm:col-span-2 flex justify-end pt-1">
              <Button type="submit" icon={Save} loading={busy}>
                Save profile
              </Button>
            </div>
          </form>
        </Card>

        <div className="space-y-6">
          <Card title="Profile completeness">
            <div className="flex items-center gap-4">
              <span className="grid h-14 w-14 place-items-center overflow-hidden rounded-full bg-forest-100 text-forest-600">
                {profile.avatar ? (
                  <img src={profile.avatar} alt="" className="h-full w-full object-cover" />
                ) : (
                  <UserCircle2 size={30} aria-hidden="true" />
                )}
              </span>
              <div>
                <p className="text-2xl font-bold text-forest-900">{completion}%</p>
                <p className="text-xs text-forest-500">of key details filled in</p>
              </div>
            </div>
            <div className="mt-4 h-2 overflow-hidden rounded-full bg-forest-100">
              <div className="h-full rounded-full bg-forest-600 transition-all" style={{ width: `${completion}%` }} />
            </div>
            {completion < 100 && (
              <p className="mt-3 text-xs text-forest-500">
                Add location, phone and experience so weather, irrigation and reports can use your local context.
              </p>
            )}
          </Card>

          <Card title="Account">
            <dl className="space-y-3 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-forest-500">Username</dt>
                <dd className="font-medium text-forest-900">{user?.username}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-forest-500">Email</dt>
                <dd className="truncate font-medium text-forest-900">{user?.email || '—'}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-forest-500">Joined</dt>
                <dd className="font-medium text-forest-900">{dateTime(user?.date_joined)}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-forest-500">Password</dt>
                <dd>
                  <Badge tone="info">Hashed, never shown</Badge>
                </dd>
              </div>
            </dl>
            <p className="mt-4 text-xs text-forest-500">
              Change your password from{' '}
              <Link to="/settings" className="link font-semibold">Settings → Password</Link>. Every other
              session is signed out; AgriSathi stores only the hash, never the plain text.
            </p>
          </Card>
        </div>
      </div>
    </div>
  )
}
