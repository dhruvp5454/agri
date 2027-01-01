import { BadgeCheck, PenLine, ShieldQuestion, UserRound } from 'lucide-react'
import { Badge } from '../../components/ui'
import { useLanguage } from '../../i18n/LanguageContext'
import { dateTime } from '../../utils/format'

/*
 * The two axes every journey stage carries, rendered the same way on the farmer's own page and
 * on the page a QR code opens.
 *
 * `provenance` answers *who typed this*; `checked` answers *did anybody at AgriSathi compare it
 * with the lot's own records*. Keeping them as two badges rather than one merged label is the
 * point — a stage can be farmer-entered and still checked, or entered by staff and never
 * checked, and collapsing that into a single "verified" word is exactly the overstatement this
 * page exists to avoid.
 *
 * The public page never shows a checker's name or their note; it has the date and the meaning,
 * and the meaning is written here once so both surfaces say the same thing.
 */

const SOURCES = {
  farmer_entered: { icon: PenLine, tone: 'neutral', label: 'Entered by the farmer' },
  entered_by_agrisathi_staff: { icon: UserRound, tone: 'info', label: 'Entered by an AgriSathi administrator' },
  entered_by_another_account: { icon: UserRound, tone: 'info', label: 'Entered by another AgriSathi account' },
  unattributed: { icon: ShieldQuestion, tone: 'warning', label: 'Entered by an account that has since been removed' },
}

const FIELD_SOURCES = {
  farmer_entered: { tone: 'neutral', label: 'the farmer' },
  system_derived: { tone: 'info', label: 'AgriSathi generated it' },
  account_profile: { tone: 'neutral', label: "the farmer's AgriSathi profile" },
  farm_records: { tone: 'neutral', label: 'the farm record' },
  not_recorded: { tone: 'warning', label: 'nothing — this was never recorded' },
}

export function ProvenanceBadge({ provenance }) {
  const { t } = useLanguage()
  const row = SOURCES[provenance]
  if (!row) return null
  return (
    <Badge tone={row.tone}>
      <row.icon size={12} aria-hidden="true" /> {t(row.label)}
    </Badge>
  )
}

export function CheckBadge({ checked, checkedOn, showName = false, verifiedByName, note }) {
  const { t } = useLanguage()
  if (!checked) {
    return <Badge tone="neutral">{t('Not checked by AgriSathi')}</Badge>
  }
  return (
    <Badge tone="success">
      <BadgeCheck size={12} aria-hidden="true" />{' '}
      {t('Checked by AgriSathi')}
      {checkedOn ? ` · ${dateTime(checkedOn)}` : ''}
      {showName && verifiedByName ? ` · ${verifiedByName}` : ''}
      {note ? ` — ${note}` : ''}
    </Badge>
  )
}

/** One line per figure: where the number a verifier is reading came from. */
export function FieldProvenance({ rows }) {
  const { t } = useLanguage()
  if (!rows?.length) return null
  return (
    <ul className="flex flex-wrap gap-1.5">
      {rows.map((row) => {
        const source = FIELD_SOURCES[row.source] || { tone: 'neutral' }
        return (
          <li key={row.key}>
            <Badge tone={source.tone}>
              {t(row.label)}: {t(source.label)}
            </Badge>
          </li>
        )
      })}
    </ul>
  )
}
