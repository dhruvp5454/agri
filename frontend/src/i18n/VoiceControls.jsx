import { AudioLines, Mic, Radio, Square } from 'lucide-react'
import { useLanguage } from './LanguageContext'
import { useSpeechTag } from './speech'

/**
 * Read-aloud control for one block of text. It renders nothing when the browser has no
 * speech engine, so there is never a dead button; the calling page keeps its text path.
 */
export function SpeakButton({ text, compact = false, className = '' }) {
  const { speechTag, t } = useLanguage()
  const { supported, speaking, toggle } = useSpeechTag(speechTag)
  if (!supported || !text) return null

  return (
    <button
      type="button"
      onClick={() => toggle(text)}
      aria-pressed={speaking}
      title={speaking ? t('Stop') : t('Read aloud')}
      className={`inline-flex items-center gap-1.5 rounded-lg border border-forest-200 bg-white px-2 py-1 text-xs font-semibold text-forest-600 transition hover:bg-forest-50 ${
        speaking ? 'border-forest-400 text-forest-800' : ''
      } ${className}`}
    >
      {speaking ? <Square size={12} aria-hidden="true" /> : <AudioLines size={13} aria-hidden="true" />}
      {!compact && (speaking ? t('Stop') : t('Read aloud'))}
    </button>
  )
}

/** Mic button bound to a `useDictation` instance; hidden where dictation does not exist. */
export function MicButton({ dictation, className = '' }) {
  const { speechTag, t } = useLanguage()
  const { supported, listening, start, stop, error } = dictation
  if (!supported) return null

  return (
    <button
      type="button"
      onClick={() => (listening ? stop() : start())}
      aria-pressed={listening}
      title={listening ? t('Stop listening') : `${t('Voice input')} (${speechTag})`}
      className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-2 text-xs font-semibold transition ${
        listening
          ? 'border-harvest-500 bg-harvest-50 text-harvest-600'
          : 'border-forest-200 bg-white text-forest-600 hover:bg-forest-50'
      } ${className}`}
    >
      <MicIcon listening={listening} />
      {t(listening ? 'Listening…' : 'Mic')}
      {error && !listening ? <span className="font-normal text-red-600">· {error}</span> : null}
    </button>
  )
}

function MicIcon({ listening }) {
  return listening ? <Radio size={14} aria-hidden="true" /> : <Mic size={14} aria-hidden="true" />
}
