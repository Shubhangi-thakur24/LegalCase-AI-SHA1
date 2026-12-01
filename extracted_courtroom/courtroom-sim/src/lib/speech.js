// ---------------------------------------------------------------------------
// Browser voice: speech synthesis for the Bench and counsel, and dictation for
// the advocate. Every entry point degrades quietly — a courtroom without a
// microphone is still a courtroom.
// ---------------------------------------------------------------------------

export function ttsSupported() {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window
}

let cachedVoices = []

export function listVoices() {
  if (!ttsSupported()) return []
  const v = window.speechSynthesis.getVoices() || []
  if (v.length) cachedVoices = v
  return cachedVoices
}

export function loadVoices(timeout = 1600) {
  return new Promise((resolve) => {
    if (!ttsSupported()) return resolve([])
    const now = listVoices()
    if (now.length) return resolve(now)
    let done = false
    const finish = () => {
      if (done) return
      done = true
      resolve(listVoices())
    }
    window.speechSynthesis.onvoiceschanged = finish
    setTimeout(finish, timeout)
  })
}

const PREFERRED_LANGS = ['en-IN', 'en-GB', 'en-US', 'en-AU', 'hi-IN', 'en']

export function rankVoices(voices) {
  return [...voices].sort((a, b) => {
    const ai = PREFERRED_LANGS.indexOf(a.lang)
    const bi = PREFERRED_LANGS.indexOf(b.lang)
    const an = a.lang?.startsWith('en')
    const bn = b.lang?.startsWith('en')
    if (an !== bn) return an ? -1 : 1
    if (ai !== bi) return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi)
    return a.name.localeCompare(b.name)
  })
}

/** Strip stage directions and legal punctuation that TTS mangles. */
export function cleanForSpeech(text) {
  return String(text || '')
    .replace(/[“”]/g, '"')
    .replace(/—/g, ', ')
    .replace(/§/g, 'section ')
    .replace(/\u20b9/g, ' rupees ')
    .replace(/\s+/g, ' ')
    .trim()
}

export function speak(text, opts = {}) {
  if (!ttsSupported()) return { ok: false, reason: 'unsupported' }
  const synth = window.speechSynthesis
  const u = new SpeechSynthesisUtterance(cleanForSpeech(text))
  const voices = listVoices()
  const voice = voices.find((v) => v.voiceURI === opts.voiceURI) || null
  if (voice) {
    u.voice = voice
    u.lang = voice.lang
  } else {
    u.lang = opts.lang || 'en-IN'
  }
  u.rate = opts.rate ?? 0.95
  u.pitch = opts.pitch ?? 1
  u.volume = opts.volume ?? 1
  if (opts.onEnd) u.onend = opts.onEnd
  if (opts.onError) u.onerror = opts.onError
  try {
    // Chrome drops utterances queued behind a paused synth.
    if (synth.paused) synth.resume()
    synth.speak(u)
    return { ok: true }
  } catch (e) {
    return { ok: false, reason: 'error', error: e }
  }
}

export function cancelSpeech() {
  if (ttsSupported()) {
    try {
      window.speechSynthesis.cancel()
    } catch {
      /* noop */
    }
  }
}

/* ------------------------------------------------------------- dictation */

export function recognitionSupported() {
  return typeof window !== 'undefined' && !!(window.SpeechRecognition || window.webkitSpeechRecognition)
}

export function createDictation({ onInterim, onFinal, onError, onEnd, lang = 'en-IN' } = {}) {
  const Ctor = window.SpeechRecognition || window.webkitSpeechRecognition
  if (!Ctor) return null
  const rec = new Ctor()
  rec.lang = lang
  rec.continuous = true
  rec.interimResults = true
  let finalText = ''

  rec.onresult = (e) => {
    let interim = ''
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const r = e.results[i]
      if (r.isFinal) finalText += r[0].transcript + ' '
      else interim += r[0].transcript
    }
    onInterim?.(interim, finalText)
    if (finalText.trim()) onFinal?.(finalText.trim(), interim)
  }
  rec.onerror = (e) => onError?.(e.error || 'recognition-error')
  rec.onend = () => onEnd?.()

  return {
    start() {
      finalText = ''
      try {
        rec.start()
        return true
      } catch {
        return false
      }
    },
    stop() {
      try {
        rec.stop()
      } catch {
        /* noop */
      }
    },
    get text() {
      return finalText
    },
  }
}
