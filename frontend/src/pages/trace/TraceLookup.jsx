import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Globe, Link2, MapPin, QrCode, ShieldCheck } from 'lucide-react'
import { trace } from '../../services/trace'
import { useApi } from '../../hooks/useApi'
import { useLanguage } from '../../i18n/LanguageContext'
import { CheckBadge, FieldProvenance, ProvenanceBadge } from './provenance'
import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  PageHeader,
} from '../../components/ui'
import { dateOnly, dateTime } from '../../utils/format'

/**
 * `/verify/:code` — the Crop Journey Passport, as a stranger reads it.
 *
 * Written to work with **no session at all**: every figure comes from the credential-free public
 * endpoint (`trace.verify`, a plain `fetch` that sends no Authorization header), this file never
 * reads the auth context, and a missing or blank code shows a code-entry box instead of a login
 * error. A visitor who happens to be signed in sees exactly the same body: the server ignores
 * credentials on that route and never attributes the look to their account.
 *
 * What a verifier gets, and nothing else: the crop, the variety, the harvest date, the grade, a
 * coarse quantity band, the display name the farmer chose, the journey stages, plus a village line
 * only when `share_location` is on and a contact line only when `share_contact` is on. No phone,
 * no email, no exact address, no coordinate, no money figure, no internal id, no other farmer.
 *
 * And the part that decides whether this page is worth reading: every stage says *who typed it*,
 * every figure says *where it came from*, and a stage an AgriSathi administrator compared shows
 * the date of that comparison — never the administrator's name or their note. Nothing here is a
 * certificate, and the page says so in the server's own words rather than in words this file
 * invented.
 */

const STAGE_TONES = {
  sown: 'info',
  planted: 'info',
  harvested: 'neutral',
  graded: 'warning',
  stored: 'info',
  transported: 'warning',
  inspected: 'warning',
  sold: 'success',
}

function StageBadge({ stage, label }) {
  const { t } = useLanguage()
  return (
    <Badge tone={STAGE_TONES[stage] || 'neutral'}>
      {t((label || stage || '').replace(/_/g, ' '))}
    </Badge>
  )
}

/** Whatever a person typed or a scanner pasted, reduced to the code itself. */
function codeFrom(value) {
  const text = String(value || '').trim()
  if (!text) return ''
  const tail = text.includes('/verify/') ? text.split('/verify/').pop() : text
  return tail
    .split('?')[0]
    .split('#')[0]
    .replace(/^\/+|\/+$/g, '')
    .trim()
    .toUpperCase()
}

function PassportJourney({ events }) {
  if (!events?.length) {
    return (
      <EmptyState
        icon={QrCode}
        title="No journey stages recorded"
        message="This lot is published, but the farmer has not recorded any stages for it yet. Nothing here is invented: an empty journey is shown as empty."
      />
    )
  }
  return (
    <ol className="relative space-y-4 border-l-2 border-forest-100 pl-5">
      {events.map((event, i) => (
        <li key={`${event.stage}-${event.occurred_on}-${i}`} className="relative">
          <span
            className="absolute -left-[27px] top-1.5 h-3 w-3 rounded-full border-2 border-white bg-forest-400"
            aria-hidden="true"
          />
          <div className="flex flex-wrap items-center gap-2">
            <StageBadge stage={event.stage} label={event.stage_display} />
            <span className="text-xs text-forest-500">{dateOnly(event.occurred_on)}</span>
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            <ProvenanceBadge provenance={event.provenance} />
            <CheckBadge checked={event.checked} checkedOn={event.checked_on} />
          </div>
          {event.label && <p className="mt-1 text-sm font-medium text-forest-800">{event.label}</p>}
          {event.note && <p className="mt-0.5 text-sm text-forest-600">{event.note}</p>}
        </li>
      ))}
    </ol>
  )
}

function VerifyResult({ batch }) {
  const { t } = useLanguage()
  const facts = [
    { label: 'Crop', value: batch.crop_name },
    { label: 'Variety', value: batch.variety || 'Not stated' },
    { label: 'Harvested', value: dateOnly(batch.harvest_date) },
    { label: 'Grade', value: batch.grade_display },
    { label: 'Quantity', value: batch.quantity_band },
    { label: 'Farmer', value: batch.farmer_name },
  ]
  const stages = batch.events?.length ?? 0
  const checked = batch.checked_stages ?? 0
  return (
    <div className="space-y-5">
      <Card
        title="Record summary"
        subtitle="Everything below is what the farmer entered into AgriSathi and chose to publish."
      >
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {facts.map((fact) => (
            <div key={fact.label} className="rounded-lg border border-forest-100 bg-cream-50 px-3 py-2">
              <dt className="text-[11px] font-bold uppercase tracking-wide text-forest-500">
                {t(fact.label)}
              </dt>
              <dd className="mt-0.5 text-sm font-semibold text-forest-900">{fact.value || '—'}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 flex flex-wrap items-center gap-2 text-xs text-forest-500">
          <ShieldCheck size={14} aria-hidden="true" />
          Trace <span className="font-mono text-forest-700">{batch.public_code}</span>
          {batch.published_at ? ` · ${t('first published')} ${dateTime(batch.published_at)}` : ''}
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {batch.share_location && batch.location_label ? (
            <Badge tone="info">
              <MapPin size={12} aria-hidden="true" /> {batch.location_label}
            </Badge>
          ) : (
            <Badge tone="neutral">
              <MapPin size={12} aria-hidden="true" /> {t('Location not shared')}
            </Badge>
          )}
          {batch.share_contact && batch.contact_label ? (
            <Badge tone="success">
              <Link2 size={12} aria-hidden="true" /> {batch.contact_label}
            </Badge>
          ) : (
            <Badge tone="neutral">
              <Link2 size={12} aria-hidden="true" /> {t('Contact through AgriSathi only')}
            </Badge>
          )}
        </div>
        <div className="mt-4 border-t border-forest-100 pt-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-forest-500">
            {t('Where each figure comes from')}
          </p>
          <div className="mt-2">
            <FieldProvenance rows={batch.field_provenance} />
          </div>
        </div>
      </Card>

      <Card
        title={`${t('Journey')} — ${stages} ${stages === 1 ? t('stage') : t('stages')}`}
        subtitle={
          checked
            ? `${checked} / ${stages} ${t('compared by an AgriSathi administrator')}. ${
                t(batch.verification_meaning)
              }`
            : `Oldest first, exactly as the farmer typed it. ${t(
                'No administrator has compared any of it with the records this lot holds.',
              )}`
        }
      >
        <PassportJourney events={batch.events} />
      </Card>

      <p className="text-xs text-forest-500">
        This page is served by <span className="font-mono">/api/v1/traceability/public/</span>, which
        returns only the fields a farmer opted into: no phone number, email address, exact location
        or price, and one anonymous look counted per opening.
      </p>
    </div>
  )
}

function CodeEntry({ preset = '', onDone }) {
  const navigate = useNavigate()
  const [value, setValue] = useState(preset)
  const cleaned = useMemo(() => codeFrom(value), [value])

  useEffect(() => {
    setValue(preset)
  }, [preset])

  return (
    <Card
      title="Check a trace code"
      subtitle="Type the code from the label, or paste the whole link a scanner gave you."
    >
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          if (!cleaned) return
          navigate(`/verify/${encodeURIComponent(cleaned)}`)
          onDone?.()
        }}
      >
        <span className="min-w-[14rem] flex-1">
          <span className="label" id="trace-code-label">
            AgriSathi trace code
          </span>
          <input
            className="input font-mono uppercase"
            aria-labelledby="trace-code-label"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder="AGT-XXXXXXXXXX"
            autoComplete="off"
            spellCheck="false"
          />
        </span>
        <button type="submit" className="btn-primary" disabled={!cleaned}>
          <Globe size={16} aria-hidden="true" /> Verify
        </button>
      </form>
      {!cleaned && (
        <p className="mt-2 text-xs text-forest-500">
          The code starts with <span className="font-mono">AGT-</span>. Nothing is sent until you type
          one.
        </p>
      )}
      <p className="mt-3 text-xs text-forest-500">
        A code only opens a page. It certifies nothing: what a verifier reads is what the farmer
        typed.
      </p>
    </Card>
  )
}

export default function TraceLookup() {
  const params = useParams()
  const code = codeFrom(params.code)
  const [entryOpen, setEntryOpen] = useState(!code)
  const res = useApi(() => trace.verify(code), [code], { skip: !code })

  useEffect(() => {
    setEntryOpen(!code)
  }, [code])

  const notFound = res.error?.status === 404

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title="AgriSathi trace verification"
        description="This page opens for anybody holding the code — no account, no sign-in. What is published here is what the farmer chose to publish."
      />

      <div className="mb-5 rounded-xl2 border border-cream-300 bg-cream-50 px-4 py-3 text-sm text-forest-700">
        <strong>{t('A QR code proves nothing by itself.')}</strong>{' '}
        {t('It is a link to the records a farmer entered into AgriSathi. AgriSathi does not inspect, test or certify a lot. Where a stage is marked checked, an AgriSathi administrator compared that entry with the records the lot already holds — that is a record of a look, not a laboratory result.')}
      </div>

      {entryOpen && (
        <div className="mb-5">
          <CodeEntry preset={code} onDone={() => setEntryOpen(false)} />
        </div>
      )}

      {code && !entryOpen && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-forest-600">
            Looking up <span className="font-mono font-semibold text-forest-900">{code}</span>
          </p>
          <button type="button" className="btn-secondary text-sm" onClick={() => setEntryOpen(true)}>
            Check another code
          </button>
        </div>
      )}

      {code && !res.data && !res.error && <Loading label="Reading the trace…" rows={4} />}

      {/* A dead code answers with the server's own sentence, which never says whether the lot
          existed, was never published, or was withdrawn. */}
      {code && notFound && <ErrorState error={res.error} onRetry={res.reload} />}

      {code && res.error && !notFound && <ErrorState error={res.error} onRetry={res.reload} />}

      {code && res.data && (
        <VerifyResult batch={res.data} />
      )}
    </div>
  )
}
