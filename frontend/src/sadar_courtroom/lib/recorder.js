// ---------------------------------------------------------------------------
// Session recording. Prefers camera + microphone, falls back to microphone
// alone, then to a transcript-only sitting. A blocked permission is reported,
// never thrown.
// ---------------------------------------------------------------------------

export function mediaSupported() {
  return (
    typeof navigator !== 'undefined' &&
    !!navigator.mediaDevices &&
    typeof navigator.mediaDevices.getUserMedia === 'function' &&
    typeof window.MediaRecorder !== 'undefined'
  )
}

const VIDEO_TYPES = [
  'video/webm;codecs=vp9,opus',
  'video/webm;codecs=vp8,opus',
  'video/webm',
  'video/mp4;codecs=avc1',
  'video/mp4',
]
const AUDIO_TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg']

function pickMime(list) {
  if (!mediaSupported()) return ''
  return list.find((t) => window.MediaRecorder.isTypeSupported(t)) || ''
}

export function describeMediaError(err) {
  const name = err?.name || ''
  if (name === 'NotAllowedError' || name === 'SecurityError')
    return 'Permission was blocked by the browser or the embedding frame. The sitting can proceed with the transcript as the record.'
  if (name === 'NotFoundError' || name === 'OverconstrainedError')
    return 'No camera or microphone was found on this device. Recording is unavailable; the transcript will be preserved instead.'
  if (name === 'NotReadableError') return 'The camera or microphone is held by another application. Close it and try again.'
  return 'The recorder could not start. The transcript remains the record of the sitting.'
}

/**
 * Start recording. Resolves with a controller, or with { ok:false, reason }.
 */
export async function startSessionRecording({ withVideo = true } = {}) {
  if (!mediaSupported()) {
    return {
      ok: false,
      reason: 'unsupported',
      message:
        'Recording is not available in this browser context (it requires a secure origin and MediaRecorder). The session runs on the transcript.',
    }
  }

  const attempts = []
  if (withVideo) attempts.push({ video: { width: 1280, height: 720, facingMode: 'user' }, audio: true, mode: 'video' })
  attempts.push({ video: false, audio: true, mode: 'audio' })

  let stream = null
  let mode = null
  let lastError = null
  for (const a of attempts) {
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: a.video, audio: a.audio })
      mode = a.mode
      break
    } catch (e) {
      lastError = e
      // A blocked permission will not improve on the second attempt for video,
      // but audio may still be granted, so we let the loop continue.
    }
  }

  if (!stream) {
    return { ok: false, reason: lastError?.name || 'blocked', message: describeMediaError(lastError) }
  }

  const mimeType = pickMime(mode === 'video' ? VIDEO_TYPES : AUDIO_TYPES)
  const chunks = []
  let recorder
  try {
    recorder = new window.MediaRecorder(stream, mimeType ? { mimeType } : undefined)
  } catch (e) {
    stream.getTracks().forEach((t) => t.stop())
    return { ok: false, reason: 'recorder-init', message: describeMediaError(e) }
  }

  recorder.ondataavailable = (e) => {
    if (e.data && e.data.size) chunks.push(e.data)
  }
  recorder.start(1000)

  const startedAt = Date.now()

  return {
    ok: true,
    stream,
    mode,
    mimeType: mimeType || recorder.mimeType || '',
    startedAt,
    async stop() {
      return new Promise((resolve) => {
        const finish = () => {
          const type = mimeType || recorder.mimeType || 'video/webm'
          const blob = new Blob(chunks, { type })
          stream.getTracks().forEach((t) => t.stop())
          resolve({ blob, url: URL.createObjectURL(blob), mode, mimeType: type, durationMs: Date.now() - startedAt })
        }
        if (recorder.state === 'inactive') return finish()
        recorder.onstop = finish
        try {
          recorder.stop()
        } catch {
          finish()
        }
      })
    },
    cancel() {
      try {
        if (recorder.state !== 'inactive') recorder.stop()
      } catch {
        /* noop */
      }
      stream.getTracks().forEach((t) => t.stop())
    },
  }
}

export function formatDuration(sec) {
  const s = Math.max(0, Math.round(sec))
  const m = Math.floor(s / 60)
  const r = s % 60
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
}

export function downloadBlob(url, filename, ext) {
  const a = document.createElement('a')
  a.href = url
  const guess = ext || (url.includes('mp4') ? 'mp4' : 'webm')
  a.download = filename || `sadar-adalat-session.${guess}`
  document.body.appendChild(a)
  a.click()
  a.remove()
}
