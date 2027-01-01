import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Browser voice I/O for the assistant and copilot (spec §7). Nothing is sent to a
 * server: speech recognition and speech synthesis both run in the browser, and when
 * a browser does not expose one, the UI is told it is unavailable and keeps the text
 * path. No button here is decorative.
 */

const SpeechRecognitionImpl =
  typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null

export function speechCapabilities() {
  const synthesis = typeof window !== 'undefined' && 'speechSynthesis' in window
  const recognition = Boolean(SpeechRecognitionImpl)
  return {
    canSpeak: synthesis,
    canListen: recognition,
    // Voices load asynchronously in Chrome; an empty list at first paint is normal.
    voiceCount: synthesis ? window.speechSynthesis.getVoices().length : 0,
    note: synthesis || recognition
      ? null
      : 'This browser exposes no speech API, so voice input and read-aloud are unavailable. Text works everywhere.',
  }
}

/** Pick a voice for `tag` ('hi-IN'), falling back to any voice whose language starts with the same code. */
function pickVoice(tag) {
  if (typeof window === 'undefined' || !window.speechSynthesis) return null
  const voices = window.speechSynthesis.getVoices()
  if (!voices.length) return null
  const exact = voices.find((v) => v.lang.replace('_', '-') === tag)
  if (exact) return exact
  const base = tag.split('-')[0]
  return voices.find((v) => v.lang.toLowerCase().startsWith(base)) ?? null
}

export function speak(text, tag, { onEnd, onStart } = {}) {
  const caps = speechCapabilities()
  if (!caps.canSpeak || !text) {
    onEnd?.()
    return { started: false, reason: caps.canSpeak ? 'empty-text' : 'unsupported' }
  }
  window.speechSynthesis.cancel()
  const utterance = new window.SpeechSynthesisUtterance(text)
  utterance.lang = tag
  const voice = pickVoice(tag)
  if (voice) utterance.voice = voice
  utterance.rate = 0.95
  utterance.onend = () => onEnd?.()
  utterance.onerror = () => onEnd?.()
  onStart?.()
  window.speechSynthesis.speak(utterance)
  return { started: true }
}

export function stopSpeaking() {
  if (typeof window !== 'undefined' && window.speechSynthesis) window.speechSynthesis.cancel()
}

/**
 * Read-aloud control for one block of text. Returns the current state so the caller can
 * render a real Stop button while speaking, and an honest unsupported hint otherwise.
 */
export function useSpeechTag(tag) {
  const [speaking, setSpeaking] = useState(false)
  const caps = speechCapabilities()
  const supported = caps.canSpeak

  useEffect(() => () => {
    if (typeof window !== 'undefined' && window.speechSynthesis) window.speechSynthesis.cancel()
  }, [])

  const toggle = useCallback((text) => {
    if (!supported) return
    if (speaking) {
      stopSpeaking()
      setSpeaking(false)
      return
    }
    const result = speak(text, tag, {
      onStart: () => setSpeaking(true),
      onEnd: () => setSpeaking(false),
    })
    if (!result.started) setSpeaking(false)
  }, [supported, speaking, tag])

  return { supported, speaking, toggle, voiceCount: caps.voiceCount }
}

/**
 * Dictation for a composer. Chrome/Edge only; Safari and Firefox get `supported: false`
 * and the caller keeps the text box. Interim results stream into `transcript`.
 */
export function useDictation(tag) {
  const supported = speechCapabilities().canListen
  const [listening, setListening] = useState(false)
  const [transcript, setTranscript] = useState('')
  const [error, setError] = useState(null)
  const engineRef = useRef(null)
  const heldRef = useRef('')

  const stop = useCallback(() => {
    const engine = engineRef.current
    if (engine) {
      engine.onend = null
      engine.onerror = null
      try {
        engine.stop()
      } catch {
        /* already stopped */
      }
    }
    engineRef.current = null
    setListening(false)
  }, [])

  useEffect(() => stop, [stop])

  const start = useCallback(() => {
    if (!supported || listening) return
    setError(null)
    heldRef.current = transcript
    const engine = new SpeechRecognitionImpl()
    engine.lang = tag
    engine.interimResults = true
    engine.continuous = false
    engine.maxAlternatives = 1
    engine.onresult = (event) => {
      let interim = ''
      let finalText = ''
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const chunk = event.results[i][0].transcript
        if (event.results[i].isFinal) finalText += chunk
        else interim += chunk
      }
      setTranscript(`${heldRef.current}${finalText}${interim}`.trimStart())
    }
    engine.onerror = (event) => {
      const code = event?.error
      setError(code === 'not-allowed' || code === 'service-not-allowed'
        ? 'microphone-blocked'
        : code || 'unknown')
      setListening(false)
      engineRef.current = null
    }
    engine.onend = () => {
      setListening(false)
      engineRef.current = null
    }
    engineRef.current = engine
    setListening(true)
    try {
      engine.start()
    } catch {
      setListening(false)
      setError('start-failed')
    }
  }, [supported, listening, transcript, tag])

  const reset = useCallback(() => {
    stop()
    setTranscript('')
    setError(null)
  }, [stop])

  return { supported, listening, transcript, error, start, stop, reset, setTranscript }
}
