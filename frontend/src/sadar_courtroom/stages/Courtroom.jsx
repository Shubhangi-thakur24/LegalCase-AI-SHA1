import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { WorkingIndicator } from '@/components/ui/States'
import { useLanguage } from '@/services/preferences'
import { useStore } from '../store.jsx'
import { courtroomApi } from '@/api/courtroom'
import { documentsApi } from '@/api/documents'
import { tokenStorage } from '@/services/tokenStorage'
import { Chamber } from '../three/chamber.js'
import { selectLenses } from '../engine/analyze.js'
import { runRound, ROUND_FOCUS } from '../engine/rounds.js'
import { startSessionRecording, formatDuration } from '../lib/recorder.js'
import { createDictation, recognitionSupported, speak, cancelSpeech } from '../lib/speech.js'
import { base64AudioToBlobUrl, detectIndianScript } from '../lib/caseAdapter.js'
import ChambersResearchDrawer from '../components/ChambersResearchDrawer.jsx'
import {
  MarkArrow,
  MarkBook,
  MarkClock,
  MarkGavel,
  MarkMic,
  MarkRec,
  MarkSound,
  MarkStop,
} from '../components/Marks.jsx'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

function cleanBubbleText(raw) {
  return String(raw || '')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/__([^_]+)__/g, '$1')
    .replace(/\s+\n/g, '\n')
    .trim()
}

const ACTOR_LABEL = {
  judge: 'Hon’ble Presiding Judge',
  bench: 'Hon’ble Presiding Judge',
  opposing_counsel: 'Opposing Counsel',
  opposing: 'Opposing Counsel',
  witness: 'Witness on Stand',
  legal_research: 'Chambers Research',
  court_clerk: 'Court Clerk',
  procedure: 'Court Clerk',
  user: 'You (Counsel)',
}

const SPEAKER_STATE_TEXT = {
  AWAITING_READINESS: 'Awaiting Counsel Readiness',
  CEREMONIAL_AFFIRMATION: 'Optional Affirmation',
  YOUR_TURN: 'Your Turn to Respond',
  HEARING_OPEN: 'Your Turn to Respond',
  JUDGE_SPEAKING: 'Judge Speaking…',
  OPPOSING_COUNSEL_SPEAKING: 'Opposing Counsel Speaking…',
  WITNESS_RESPONDING: 'Witness Responding…',
  RESEARCH_WORKING: 'Chambers Research Analyzing…',
  HEARING_PAUSED: 'Hearing Paused',
  ENDED: 'Hearing Concluded',
}
const SPEAKER_STATE_TEXT_HI = {
  AWAITING_READINESS: 'वकील की तैयारी की प्रतीक्षा',
  CEREMONIAL_AFFIRMATION: 'वैकल्पिक शपथ',
  YOUR_TURN: 'आपकी बारी — उत्तर दें',
  HEARING_OPEN: 'आपकी बारी — उत्तर दें',
  JUDGE_SPEAKING: 'न्यायाधीश बोल रहे हैं…',
  OPPOSING_COUNSEL_SPEAKING: 'विपक्षी वकील बोल रहे हैं…',
  WITNESS_RESPONDING: 'गवाह उत्तर दे रहे हैं…',
  RESEARCH_WORKING: 'चैंबर शोध का विश्लेषण…',
  HEARING_PAUSED: 'सुनवाई रुकी हुई है',
  ENDED: 'सुनवाई समाप्त',
}
const ACTOR_LABEL_HI = {
  judge: 'माननीय पीठासीन न्यायाधीश', bench: 'माननीय पीठासीन न्यायाधीश',
  opposing_counsel: 'विपक्षी वकील', opposing: 'विपक्षी वकील',
  witness: 'गवाह', legal_research: 'चैंबर शोध',
  court_clerk: 'न्यायालय लिपिक', procedure: 'न्यायालय लिपिक', user: 'आप (वकील)',
}

const SHOTS = [
  ['establish', 'Chamber'],
  ['advocate', 'Counsel'],
  ['bench', 'Bench'],
  ['reverse', 'Dais'],
  ['side', 'Oblique'],
  ['plan', 'Plan'],
]

function buildWsUrl(caseId, sessionId) {
  const rawBase = import.meta.env.VITE_API_BASE_URL || '/api/v1'
  const token = tokenStorage.get()
  const basePath = `${rawBase.replace(/\/+$/, '')}/cases/${encodeURIComponent(caseId)}/courtroom/sessions/${encodeURIComponent(sessionId)}/live`
  const qs = token ? `?token=${encodeURIComponent(token)}` : ''
  if (/^https?:\/\//i.test(basePath)) {
    return `${basePath.replace(/^http/i, 'ws')}${qs}`
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}${basePath.startsWith('/') ? '' : '/'}${basePath}${qs}`
}

export default function Courtroom() {
  const { state, dispatch } = useStore()
  const [language] = useLanguage()
  const hindi = language === 'hi'
  const languageRef = useRef(language)
  languageRef.current = language
  const actorLabel = (actor) => (languageRef.current === 'hi' ? ACTOR_LABEL_HI[actor] : ACTOR_LABEL[actor]) || actor
  const {
    caseId,
    caseData,
    documents,
    side,
    config,
    voicePreferences,
    backendSession,
    hearingState,
    session,
    oath,
    attachedReferences,
    audioMuted,
    cameraEnabled,
    chambersOpen,
  } = state

  const canvasRef = useRef(null)
  const chamberRef = useRef(null)
  const wrapRef = useRef(null)
  const videoRef = useRef(null)
  const recRef = useRef(null)
  const dictationRef = useRef(null)
  const transcriptRef = useRef(null)
  const wsRef = useRef(null)
  const aborted = useRef(false)
  const lastBench = useRef('')

  // Stale audio cancellation & interruption guard
  const playbackEpochRef = useRef(0)
  const activeAudioRef = useRef(null)
  const ttsAbortRef = useRef(null)
  const currentTurnRef = useRef({ turnId: null, messageId: null })
  const mediaRecFallbackRef = useRef(null)
  const docReqIdRef = useRef(0)

  const [wsConnected, setWsConnected] = useState(false)
  const [text, setText] = useState('')
  const [interim, setInterim] = useState('')
  const [listening, setListening] = useState(false)
  const [busy, setBusy] = useState(false)
  const [paused, setPaused] = useState(false)
  const [speaking, setSpeaking] = useState(null)
  const [shot, setShot] = useState('establish')
  const [remaining, setRemaining] = useState(config.roundSeconds)
  const [overrun, setOverrun] = useState(false)
  const [recState, setRecState] = useState({ status: 'idle', mode: null, message: '' })
  const [closed, setClosed] = useState(false)
  const [pipExpanded, setPipExpanded] = useState(false)
  const [activeDocModal, setActiveDocModal] = useState(null)
  const [docLoading, setDocLoading] = useState(false)
  const [transcribingMic, setTranscribingMic] = useState(false)
  const [endingHearing, setEndingHearing] = useState(false)
  const [micNote, setMicNote] = useState('')
  const [showTranscriptLatest, setShowTranscriptLatest] = useState(false)

  const lenses = useMemo(() => selectLenses(caseData, '', 9), [caseData])
  const round = session.roundIndex
  const focus = ROUND_FOCUS[Math.min(round - 1, ROUND_FOCUS.length - 1)]
  const isLast = round >= config.rounds
  const sessionId = backendSession?.id || null

  const chamberSeatOf = (actor) => {
    if (actor === 'judge' || actor === 'bench') return 'bench'
    if (actor === 'opposing_counsel' || actor === 'opposing') return 'opposing'
    if (actor === 'witness') return 'witness'
    return 'advocate'
  }

  /* ---------------------------------------------- playback + interruption */

  const stopAllAgentSpeech = useCallback(
    async ({ notifyServer = true } = {}) => {
      playbackEpochRef.current += 1
      cancelSpeech()
      if (ttsAbortRef.current) {
        try {
          ttsAbortRef.current.abort()
        } catch {
          /* noop */
        }
        ttsAbortRef.current = null
      }
      if (activeAudioRef.current) {
        try {
          activeAudioRef.current.pause()
          activeAudioRef.current.src = ''
        } catch {
          /* noop */
        }
        activeAudioRef.current = null
      }
      chamberRef.current?.setSpeaker(null)
      setSpeaking(null)
      setBusy(false)

      const { turnId, messageId } = currentTurnRef.current
      dispatch({ type: 'MARK_INTERRUPTED', turnId, messageId })
      dispatch({ type: 'SET_HEARING_STATE', hearingState: 'YOUR_TURN' })

      if (notifyServer) {
        if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
          wsRef.current.send(JSON.stringify({ type: 'interrupt', turn_id: turnId, message_id: messageId }))
        } else if (caseId && sessionId) {
          courtroomApi.interruptSpeech(caseId, sessionId, turnId ? String(turnId) : undefined).catch(() => {})
        }
      }
    },
    [caseId, dispatch, sessionId],
  )

  const playAdaptiveAudio = useCallback(
    async ({ role, text: speechText, detectedLanguage, turnId }) => {
      if (!speechText?.trim() || audioMuted || !config.voiceEnabled || !caseId || !sessionId) {
        return
      }
      const myEpoch = playbackEpochRef.current
      const ctrl = new AbortController()
      ttsAbortRef.current = ctrl
      try {
        const res = await courtroomApi.synthesizeSpeech(caseId, sessionId, role, speechText, {
          voicePreferences,
          turnId: turnId ? String(turnId) : undefined,
          detectedLanguage: detectedLanguage || detectIndianScript(speechText),
          signal: ctrl.signal,
        })
        if (myEpoch !== playbackEpochRef.current || res?.cancelled || !res?.audioBase64) return
        const { url } = base64AudioToBlobUrl(res.audioBase64, res.mimeType)
        if (myEpoch !== playbackEpochRef.current) {
          URL.revokeObjectURL(url)
          return
        }
        await new Promise((resolve) => {
          const audio = new Audio(url)
          activeAudioRef.current = audio
          const cleanup = () => {
            if (activeAudioRef.current === audio) activeAudioRef.current = null
            URL.revokeObjectURL(url)
            resolve()
          }
          audio.onended = cleanup
          audio.onerror = cleanup
          audio.play().catch(cleanup)
        })
      } catch {
        /* fallback cleanly to text chat bubble */
      }
    },
    [audioMuted, caseId, config.voiceEnabled, sessionId, voicePreferences],
  )

  /* ------------------------------------------------------------- 3D stage */

  useEffect(() => {
    if (!canvasRef.current) return
    const chamber = new Chamber(canvasRef.current)
    chamberRef.current = chamber
    const ro = new ResizeObserver(() => chamber.resize())
    if (wrapRef.current) ro.observe(wrapRef.current)
    return () => {
      ro.disconnect()
      chamber.dispose()
      chamberRef.current = null
    }
  }, [])

  /* --------------------------------------------------------- movement keys */

  useEffect(() => {
    const map = { KeyW: 'forward', ArrowUp: 'forward', KeyS: 'back', ArrowDown: 'back', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right' }
    const isTyping = (el) => el && /INPUT|TEXTAREA|SELECT/.test(el.tagName)
    const down = (e) => {
      if (isTyping(document.activeElement)) return
      const k = map[e.code]
      if (!k) return
      e.preventDefault()
      chamberRef.current?.setInput({ [k]: true })
    }
    const up = (e) => {
      const k = map[e.code]
      if (!k) return
      chamberRef.current?.setInput({ [k]: false })
    }
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    return () => {
      window.removeEventListener('keydown', down)
      window.removeEventListener('keyup', up)
    }
  }, [])

  const holdPad = (k, v) => (e) => {
    e.preventDefault()
    chamberRef.current?.setInput({ [k]: v })
  }

  /* ------------------------------------------------------------- WebSocket */

  useEffect(() => {
    if (!caseId || !sessionId) return
    let active = true
    const ws = new WebSocket(buildWsUrl(caseId, sessionId))
    wsRef.current = ws

    ws.onopen = () => {
      if (!active) return
      setWsConnected(true)
    }
    ws.onclose = () => {
      if (!active) return
      setWsConnected(false)
    }
    ws.onmessage = (evt) => {
      if (!active) return
      let msg
      try {
        msg = JSON.parse(evt.data)
      } catch {
        return
      }
      if (msg.type === 'agent_status') {
        if (msg.state === 'working' && msg.agent_id && msg.agent_id !== 'user') {
          chamberRef.current?.setSpeaker(chamberSeatOf(msg.agent_id))
          setSpeaking({
            actor: msg.agent_id,
            label: msg.speaker_label || actorLabel(msg.agent_id),
            text: '',
            voice: '',
          })
        }
        return
      }
      if (msg.type === 'speaker.turn_started') {
        currentTurnRef.current = { turnId: msg.turn_id, messageId: msg.message_id }
        chamberRef.current?.setSpeaker(chamberSeatOf(msg.speaker))
        dispatch({ type: 'SET_HEARING_STATE', hearingState: msg.hearing_state || 'JUDGE_SPEAKING' })
        setSpeaking({
          actor: msg.speaker,
          label: msg.speaker_label || actorLabel(msg.speaker),
          text: '',
          voice: msg.selected_voice?.label || msg.selected_voice?.voice_id || '',
          language: msg.detected_language,
        })
        dispatch({
          type: 'UPSERT_ENTRY',
          entry: {
            id: msg.message_id,
            messageId: msg.message_id,
            turnId: msg.turn_id,
            actor: msg.speaker,
            speaker: msg.speaker,
            label: msg.speaker_label || actorLabel(msg.speaker),
            text: '',
            streaming: true,
            language: msg.detected_language,
            voiceLabel: msg.selected_voice?.label || msg.selected_voice?.voice_id,
            at: Date.now(),
            round,
          },
        })
      } else if (msg.type === 'output_transcription.delta') {
        setSpeaking((prev) => ({
          ...(prev || {}),
          actor: msg.speaker,
          label: actorLabel(msg.speaker),
          text: msg.accumulated_text || `${prev?.text || ''}${msg.delta || ''}`,
        }))
        dispatch({
          type: 'UPSERT_ENTRY',
          append: !msg.accumulated_text,
          entry: {
            id: msg.message_id,
            messageId: msg.message_id,
            turnId: msg.turn_id,
            actor: msg.speaker,
            text: msg.accumulated_text ?? msg.delta ?? '',
            streaming: true,
          },
        })
      } else if (msg.type === 'turn_complete') {
        const finalText = msg.agent_text || msg.text || ''
        dispatch({
          type: 'UPSERT_ENTRY',
          entry: {
            id: msg.message_id,
            messageId: msg.message_id,
            turnId: msg.turn_id,
            actor: msg.speaker,
            label: actorLabel(msg.speaker),
            text: finalText,
            streaming: false,
            language: msg.detected_language,
            voiceLabel: msg.selected_voice?.label || msg.selected_voice?.voice_id,
          },
        })
        if (msg.speaker === 'judge') lastBench.current = finalText
        if (msg.speaker && finalText && msg.speaker !== 'user') {
          playAdaptiveAudio({
            role: msg.speaker,
            text: finalText,
            detectedLanguage: msg.detected_language,
            turnId: msg.turn_id,
          })
        }
      } else if (msg.type === 'turn_interrupted') {
        dispatch({ type: 'MARK_INTERRUPTED', messageId: msg.message_id, turnId: msg.turn_id })
        chamberRef.current?.setSpeaker(null)
        setSpeaking(null)
        setBusy(false)
        dispatch({ type: 'SET_HEARING_STATE', hearingState: 'YOUR_TURN' })
      } else if (msg.type === 'hearing.paused') {
        setPaused(true)
        dispatch({ type: 'SET_HEARING_STATE', hearingState: 'HEARING_PAUSED' })
      } else if (msg.type === 'hearing.resumed') {
        setPaused(false)
        dispatch({ type: 'SET_HEARING_STATE', hearingState: 'YOUR_TURN' })
      } else if (msg.type === 'input_ready') {
        chamberRef.current?.setSpeaker('advocate')
        setSpeaking(null)
        setBusy(false)
        dispatch({ type: 'SET_HEARING_STATE', hearingState: msg.hearing_state || 'YOUR_TURN' })
      }
    }

    return () => {
      active = false
      try {
        ws.close()
      } catch {
        /* noop */
      }
      wsRef.current = null
    }
  }, [caseId, dispatch, playAdaptiveAudio, round, sessionId])

  /* --------------------------------------------------- optional media rec */

  useEffect(() => {
    aborted.current = false
    let local = null
    if (!cameraEnabled) {
      setRecState({ status: 'idle', mode: 'audio', message: '' })
      return
    }
    ;(async () => {
      setRecState({ status: 'starting', mode: null, message: '' })
      const res = await startSessionRecording({ withVideo: true })
      if (aborted.current) {
        res.cancel?.()
        return
      }
      if (res.ok) {
        local = res
        recRef.current = res
        if (videoRef.current && res.mode === 'video') videoRef.current.srcObject = res.stream
        setRecState({ status: 'live', mode: res.mode, message: '' })
      } else {
        setRecState({ status: 'blocked', mode: null, message: res.message })
        dispatch({ type: 'SET_CAMERA_ENABLED', enabled: false })
      }
    })()
    return () => {
      aborted.current = true
      if (local) local.cancel()
      stopAllAgentSpeech({ notifyServer: false })
    }
  }, [cameraEnabled, dispatch, stopAllAgentSpeech])

  /* ---------------------------------------------------------------- timer */

  useEffect(() => {
    setRemaining(config.roundSeconds)
    setOverrun(false)
  }, [round, config.roundSeconds])

  useEffect(() => {
    if (busy || closed || paused) return
    const id = setInterval(() => {
      setRemaining((r) => {
        if (r <= 1) {
          setOverrun(true)
          return 0
        }
        return r - 1
      })
    }, 1000)
    return () => clearInterval(id)
  }, [busy, closed, paused, round])

  const lastMsgText = session.transcript[session.transcript.length - 1]?.text || ''
  useEffect(() => {
    const el = transcriptRef.current
    if (el) setShowTranscriptLatest(el.scrollHeight - el.scrollTop - el.clientHeight > 96)
  }, [session.transcript.length, lastMsgText, speaking])

  const updateTranscriptPosition = () => {
    const el = transcriptRef.current
    if (el) setShowTranscriptLatest(el.scrollHeight - el.scrollTop - el.clientHeight > 96)
  }

  /* --------------------------------------------- dictation + backend STT */

  const stopBackendMicFallback = async () => {
    const mr = mediaRecFallbackRef.current
    if (!mr) return
    mediaRecFallbackRef.current = null
    setTranscribingMic(true)
    try {
      const blob = await mr.stopBlob()
      if (blob && blob.size > 400) {
        const res = caseId && sessionId
          ? await courtroomApi.transcribeAudio(caseId, sessionId, blob)
          : await courtroomApi.transcribeStandalone(blob, voicePreferences.accent)
        if (res?.transcript?.trim()) {
          setText((prev) => `${prev ? `${prev} ` : ''}${res.transcript.trim()}`)
          setMicNote(`Transcribed (${res.detectedLanguage || res.languageCode || 'auto'})`)
        }
      }
    } catch {
      setMicNote('Voice transcription unavailable — type your argument directly.')
    } finally {
      setTranscribingMic(false)
    }
  }

  const toggleDictation = async () => {
    if (listening) {
      dictationRef.current?.stop()
      await stopBackendMicFallback()
      setListening(false)
      return
    }
    // Real interruption if agent is speaking when user activates mic
    if (speaking || busy || activeAudioRef.current) {
      await stopAllAgentSpeech({ notifyServer: true })
    }
    setMicNote('')
    const langMap = { 'hi-IN': 'hi-IN', bilingual: 'hi-IN', 'en-IN': 'en-IN', auto: 'en-IN' }
    const speechLang = langMap[voicePreferences.languagePreference] || langMap[voicePreferences.accent] || 'en-IN'

    if (recognitionSupported()) {
      const d = createDictation({
        lang: speechLang,
        onInterim: (i) => setInterim(i),
        onFinal: (all) => {
          setText((t) => (all.length > t.length ? all : t))
          setInterim('')
        },
        onError: () => {
          setListening(false)
          setMicNote('Microphone blocked or unavailable. Typed input remains ready.')
        },
        onEnd: () => setListening(false),
      })
      if (d) {
        dictationRef.current = d
        setListening(true)
        d.start()
        return
      }
    }
    // Backend MediaRecorder + Gemini Indian STT fallback
    if (navigator?.mediaDevices?.getUserMedia && window.MediaRecorder) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
        const chunks = []
        const mr = new window.MediaRecorder(stream)
        mr.ondataavailable = (e) => e.data?.size && chunks.push(e.data)
        mr.start(500)
        mediaRecFallbackRef.current = {
          stopBlob: () =>
            new Promise((resolve) => {
              mr.onstop = () => {
                stream.getTracks().forEach((t) => t.stop())
                resolve(new Blob(chunks, { type: mr.mimeType || 'audio/webm' }))
              }
              mr.stop()
            }),
        }
        setListening(true)
        setMicNote('Recording for Hindi / English / Hinglish speech-to-text…')
      } catch {
        setMicNote('Microphone permission denied. Type your submission below.')
      }
    } else {
      setMicNote('Speech input unavailable in this browser. Type your submission below.')
    }
  }


  const togglePause = () => {
    const next = !paused
    setPaused(next)
    if (next) {
      stopAllAgentSpeech({ notifyServer: false })
      dispatch({ type: 'SET_HEARING_STATE', hearingState: 'HEARING_PAUSED' })
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'pause' }))
      }
    } else {
      dispatch({ type: 'SET_HEARING_STATE', hearingState: 'YOUR_TURN' })
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'resume' }))
      }
    }
  }

  /* --------------------------------------------------- open case document */

  const openLeftDocument = async (doc) => {
    const reqId = ++docReqIdRef.current
    setDocLoading(true)
    setActiveDocModal({ title: doc.label, mark: doc.mark, loading: true, text: doc.summary || '', url: null })
    if (caseId && doc.documentId) {
      try {
        const [detail, viewUrl] = await Promise.all([
          documentsApi.get(caseId, doc.documentId).catch(() => null),
          documentsApi.getViewUrl(caseId, doc.documentId).catch(() => ''),
        ])
        let fetchedText = ''
        if (!detail?.extractedText && viewUrl && /\.(txt|md|csv|json|log)$/i.test(doc.label || '')) {
          try {
            const resp = await fetch(viewUrl)
            if (resp.ok) fetchedText = await resp.text()
          } catch {
            /* noop */
          }
        }
        if (docReqIdRef.current !== reqId) return
        setActiveDocModal({
          title: detail?.name || doc.label,
          mark: doc.mark,
          loading: false,
          url: viewUrl || null,
          text:
            detail?.extractedText ||
            detail?.pagesText?.map((p) => `[Page ${p.page}]\n${p.text}`).join('\n\n') ||
            fetchedText ||
            doc.summary ||
            'Original file view available above.',
        })
      } catch {
        if (docReqIdRef.current !== reqId) return
        setActiveDocModal({ title: doc.label, mark: doc.mark, loading: false, text: doc.summary || 'Document preview loaded from case record.', url: null })
      }
    } else {
      setActiveDocModal({
        title: doc.label,
        mark: doc.mark,
        loading: false,
        url: null,
        text: doc.summary || `Chamber record document (${doc.mark}): ${doc.label}`,
      })
    }
    if (docReqIdRef.current === reqId) setDocLoading(false)
  }

  const closeLeftDocument = () => {
    docReqIdRef.current += 1
    setDocLoading(false)
    setActiveDocModal(null)
  }

  /* --------------------------------------------------------------- submit */

  const submit = async () => {
    if (busy || paused) return
    const body = text.trim()
    if (!body) return
    setBusy(true)
    if (listening) {
      dictationRef.current?.stop()
      await stopBackendMicFallback()
      setListening(false)
    }
    await stopAllAgentSpeech({ notifyServer: false })

    const detectedLang = detectIndianScript(body)
    const msgId = `user-${Date.now()}`
    dispatch({
      type: 'ADD_ENTRIES',
      entries: [
        {
          id: msgId,
          messageId: msgId,
          actor: 'user',
          speaker: 'user',
          label: actorLabel('user'),
          text: body,
          language: detectedLang,
          at: Date.now(),
          round,
        },
      ],
    })
    setText('')
    setInterim('')

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN && caseId && sessionId) {
      dispatch({ type: 'SET_HEARING_STATE', hearingState: 'RESEARCH_WORKING' })
      wsRef.current.send(
        JSON.stringify({
          type: 'text',
          text: body,
          detected_language: detectedLang,
          response_language: language,
          source_references: attachedReferences,
        }),
      )
      if (!isLast) {
        const nextRound = round + 1
        dispatch({ type: 'NEXT_ROUND', round: nextRound })
        wsRef.current.send(JSON.stringify({ type: 'advance_round', round: nextRound }))
      } else {
        setClosed(true)
      }
      return
    }

    if (caseId && sessionId) {
      try {
        dispatch({ type: 'SET_HEARING_STATE', hearingState: 'JUDGE_SPEAKING' })
        setSpeaking({ actor: 'opposing_counsel', label: actorLabel('opposing_counsel'), text: '' })
        const updated = await courtroomApi.submitArgument(caseId, sessionId, {
          content: body,
          requestId: typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}`,
          inputSource: 'typed',
          inputLanguage: detectedLang,
          responseLanguage: language,
          sourceReferences: attachedReferences,
        })
        dispatch({ type: 'SET_BACKEND_SESSION', session: updated })
        const newRounds = (updated.rounds || []).slice(-3)
        for (const r of newRounds) {
          if (r.speaker === 'user') continue
          const id = `rest-${r.id || Date.now()}-${r.speaker}`
          dispatch({
            type: 'UPSERT_ENTRY',
            entry: {
              id,
              messageId: id,
              actor: r.speaker,
              speaker: r.speaker,
              label: actorLabel(r.speaker),
              text: r.content,
              language,
              at: Date.now(),
              round,
            },
          })
          chamberRef.current?.setSpeaker(chamberSeatOf(r.speaker))
          setSpeaking({ actor: r.speaker, label: actorLabel(r.speaker), text: r.content })
          await playAdaptiveAudio({ role: r.speaker, text: r.content, detectedLanguage: language })
        }
        chamberRef.current?.setSpeaker('advocate')
        setSpeaking(null)
        dispatch({ type: 'SET_HEARING_STATE', hearingState: 'YOUR_TURN' })
        if (!isLast) dispatch({ type: 'NEXT_ROUND', round: round + 1 })
        else setClosed(true)
        setBusy(false)
        return
      } catch {
        /* fallback gracefully below if backend unreachable */
      }
    }

    // Offline chamber rehearsal fallback
    const result = runRound({
      round,
      side,
      text: body,
      caseData,
      lenses,
      elapsedLabel: `${formatDuration(config.roundSeconds - remaining)} into the round`,
      prevBench: lastBench.current,
      rounds: config.rounds,
    })
    lastBench.current = result.beats.find((b) => b.actor === 'bench')?.text || lastBench.current
    for (const b of result.beats) {
      if (aborted.current) break
      chamberRef.current?.setSpeaker(chamberSeatOf(b.actor))
      setSpeaking({ label: actorLabel(b.actor), text: b.text })
      dispatch({
        type: 'ADD_ENTRIES',
        entries: [{ id: `${Date.now()}-${b.actor}`, actor: b.actor, label: actorLabel(b.actor), text: b.text, at: Date.now(), round }],
      })
      if (config.voiceEnabled && !audioMuted && b.actor !== 'procedure') {
        const pitchByRole = { bench: 0.88, judge: 0.88, opposing: 1.04, opposing_counsel: 1.04, witness: 1.12 }
        speak(b.text, { rate: voicePreferences.speakingRate || 0.95, pitch: pitchByRole[b.actor] ?? 1.0 })
      }
      await sleep(1100)
    }
    chamberRef.current?.setSpeaker('advocate')
    setSpeaking(null)
    dispatch({ type: 'SET_ROUND_RESULT', round, result })
    if (!isLast) dispatch({ type: 'NEXT_ROUND', round: round + 1 })
    else setClosed(true)
    setBusy(false)
  }

  /* ---------------------------------------------------------------- close */

  const closeHearing = async () => {
    if (endingHearing) return
    setEndingHearing(true)
    setBusy(true)
    await stopAllAgentSpeech({ notifyServer: false })
    let recording = null
    if (recRef.current && recState.status === 'live') {
      const out = await recRef.current.stop()
      recording = { url: out.url, mode: out.mode, mimeType: out.mimeType, durationMs: out.durationMs }
      recRef.current = null
    }
    let concluded = backendSession
    if (caseId && sessionId) {
      try {
        concluded = await courtroomApi.concludeSession(caseId, sessionId)
        dispatch({ type: 'SET_BACKEND_SESSION', session: concluded })
      } catch {
        /* evaluation falls back safely */
      }
    }
    dispatch({ type: 'SET_RECORDING', recording })
    dispatch({ type: 'FINISH', backendSession: concluded })
    setEndingHearing(false)
  }

  const pct = Math.max(0, Math.min(1, remaining / config.roundSeconds))
  const isAiSpeaking = Boolean(speaking || busy || activeAudioRef.current)
  const turnText = paused
    ? (hindi ? SPEAKER_STATE_TEXT_HI.HEARING_PAUSED : SPEAKER_STATE_TEXT.HEARING_PAUSED)
    : speaking?.label
      ? `${hindi ? ACTOR_LABEL_HI[speaking.actor] || speaking.label : speaking.label} ${hindi ? 'बोल रहे हैं…' : 'Speaking…'}`
      : (hindi ? SPEAKER_STATE_TEXT_HI[hearingState] : SPEAKER_STATE_TEXT[hearingState]) || (hindi ? 'आपकी बारी — उत्तर दें' : 'Your Turn to Respond')

  return (
    <>
      <div className="court-topbar">
        <div className="row wrap gap-12">
          <span className="serif" style={{ fontSize: 17, fontWeight: 600 }}>
            {caseData.title}
          </span>
          {caseData.caseNumber ? <span className="badge-mini">{caseData.caseNumber}</span> : null}
          <span className="tiny">
            Round {round}/{config.rounds} · {focus.title}
          </span>
        </div>

        <div className="row wrap gap-8">
          <span className={`turn-banner${isAiSpeaking ? ' speaking' : paused ? ' paused' : ['YOUR_TURN', 'HEARING_OPEN', 'AWAITING_READINESS'].includes(hearingState) ? ' your-turn' : ''}`}>
            <span className={`dot${isAiSpeaking || !paused ? ' live' : ''}`} />
            {turnText}
          </span>
          <span className="badge-mini">
            {voicePreferences.accent} · {voicePreferences.voiceGender}
          </span>
          <span className="badge-mini">{wsConnected ? 'Live WS' : 'HTTP Sync'}</span>
          <button
            type="button"
            className={`icon-btn${chambersOpen ? ' on' : ''}`}
            onClick={() => dispatch({ type: 'TOGGLE_CHAMBERS' })}
          >
            <MarkBook />
            Chambers Research
          </button>
        </div>
      </div>

      <div className="court">
        {/* ========================================= LEFT PANEL: CASE & DOCS */}
        <aside className="case-panel" aria-label="Case information and documents">
          <div className="side-head">
            <h3>Case Record</h3>
            <span className="badge-mini">{side === 'petitioner' ? 'Petitioner' : 'Respondent'}</span>
          </div>

          <div className="case-scroll">
            <div className="case-block">
              <span className="eyebrow">Forum &amp; Role</span>
              <div className="small mt-4">{caseData.forum}</div>
              <div className="tiny mt-4">
                Appearing for{' '}
                <strong>
                  {side === 'petitioner'
                    ? caseData.parties?.petitioner?.name
                    : caseData.parties?.respondent?.name}
                </strong>
              </div>
            </div>

            <div className="case-block">
              <span className="eyebrow">Parties</span>
              <div className="small mt-4">P: {caseData.parties?.petitioner?.name}</div>
              <div className="small mt-4">R: {caseData.parties?.respondent?.name}</div>
            </div>

            {caseData.subject ? (
              <div className="case-block">
                <span className="eyebrow">Brief Description</span>
                <p className="small mt-4" style={{ fontSize: 12 }}>
                  {caseData.subject}
                </p>
              </div>
            ) : null}

            {caseData.statutes?.length ? (
              <div className="case-block">
                <span className="eyebrow">Legal Issues &amp; Provisions</span>
                <div className="chips mt-4">
                  {caseData.statutes.map((s, i) => (
                    <span className="chip" key={i} style={{ fontSize: 11 }}>
                      {s}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}

            <div className="case-block">
              <span className="eyebrow">Uploaded Documents &amp; Evidence ({documents.length})</span>
              {documents.length === 0 ? (
                <p className="tiny mt-4">No exhibits uploaded for this matter.</p>
              ) : (
                documents.map((doc, idx) => (
                  <button
                    key={doc.id || idx}
                    type="button"
                    className="doc-row"
                    onClick={() => openLeftDocument(doc)}
                  >
                    <span className="mono" style={{ color: 'var(--brass-dim)' }}>
                      {doc.mark || `D-${idx + 1}`}
                    </span>
                    <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {doc.label}
                    </span>
                    <span className="tiny">Open</span>
                  </button>
                ))
              )}
            </div>

            {attachedReferences.length ? (
              <div className="case-block">
                <span className="eyebrow">Attached Authorities ({attachedReferences.length})</span>
                {attachedReferences.map((r) => (
                  <div key={r.id} className="doc-row" style={{ cursor: 'default' }}>
                    <span style={{ flex: 1, fontSize: 11 }}>{r.label}</span>
                    <button
                      type="button"
                      className="btn-quiet"
                      onClick={() => dispatch({ type: 'REMOVE_REFERENCE', id: r.id })}
                    >
                      ✕
                    </button>
                  </div>
                ))}
              </div>
            ) : null}

            <div className="case-block">
              <span className="eyebrow">Hearing Rounds &amp; Timer</span>
              <div className="small mt-4">
                Round {round} of {config.rounds} · Remaining {formatDuration(remaining)}
              </div>
              <div className="tiny mt-4">{oath?.accepted ? 'Ceremonial affirmation noted' : 'Standard oral hearing'}</div>
            </div>
          </div>
        </aside>

        {/* ========================================= CENTER PANEL: 3D CHAMBER */}
        <div className="stage-wrap" ref={wrapRef}>
          <canvas ref={canvasRef} className="stage-canvas" />

          <div className="hud">
            <div className="hud-top">
              <div className="round-tag">
                <span className="round-num">{String(round).padStart(2, '0')}</span>
                <div className="round-meta">
              <div className="k">{hindi ? 'न्यायाधीश · वकील · गवाह · लिपिक' : 'Judge · Counsel · Witness · Clerk'}</div>
                  <div className="t">{focus.title} — {focus.subtitle}</div>
                </div>
              </div>

              <div className="row gap-12" style={{ alignItems: 'flex-start' }}>
                <div className="timer">
                  <div className={`clock${remaining <= 30 && remaining > 0 ? ' warn' : ''}`}>
                    {formatDuration(remaining)}
                  </div>
                  <div className="lbl">{paused ? 'Paused' : overrun ? 'Overrun' : 'Remaining'}</div>
                </div>
              </div>
              <div className="timer-bar">
                <i style={{ width: `${pct * 100}%` }} />
              </div>
            </div>

            {speaking ? (
              <div className="speaking-now">
                <div className="speak-item">
                  <span className="who">
                    {speaking.label}
                    {speaking.voice ? ` · ${speaking.voice}` : ''}
                  </span>
                  {speaking.text
                    ? speaking.text.length > 210
                      ? `${speaking.text.slice(0, 210)}…`
                      : speaking.text
                    : <span>{hindi ? 'सोच रहे हैं' : 'Thinking'}<span className="typing-dots" aria-label={hindi ? 'सोच रहे हैं' : 'Thinking'}><i /><i /><i /></span></span>}
                </div>
              </div>
            ) : null}

            {recState.status === 'live' && recState.mode === 'video' ? (
              <div className={`pip${pipExpanded ? ' expanded' : ''}`}>
                <video ref={videoRef} autoPlay muted playsInline />
                <div className="pip-lbl">
                  <span>{hindi ? 'अधिवक्ता कैमरा' : 'Counsel camera'}</span>
                  <button
                    type="button"
                    className="pip-toggle"
                    onClick={() => setPipExpanded((v) => !v)}
                    aria-label={pipExpanded ? (hindi ? 'वीडियो छोटा करें' : 'Shrink video') : (hindi ? 'वीडियो बड़ा करें' : 'Expand video')}
                  >
                    {pipExpanded ? (hindi ? 'छोटा' : 'Compact') : (hindi ? 'बड़ा स्क्रीन' : 'Large')}
                  </button>
                </div>
              </div>
            ) : null}

            <div className="hud-bottom">
              <div className="shots">
                {SHOTS.map(([key, label]) => (
                  <button
                    key={key}
                    className={shot === key ? 'on' : ''}
                    onClick={() => {
                      setShot(key)
                      chamberRef.current?.setShot(key)
                    }}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <div className="move-pad" aria-label="Move advocate">
                <span className="spacer" />
                <button onPointerDown={holdPad('forward', true)} onPointerUp={holdPad('forward', false)} onPointerLeave={holdPad('forward', false)} aria-label="Forward">↑</button>
                <span className="spacer" />
                <button onPointerDown={holdPad('left', true)} onPointerUp={holdPad('left', false)} onPointerLeave={holdPad('left', false)} aria-label="Left">←</button>
                <button onPointerDown={holdPad('back', true)} onPointerUp={holdPad('back', false)} onPointerLeave={holdPad('back', false)} aria-label="Back">↓</button>
                <button onPointerDown={holdPad('right', true)} onPointerUp={holdPad('right', false)} onPointerLeave={holdPad('right', false)} aria-label="Right">→</button>
              </div>
            </div>
          </div>
        </div>

        {/* ==================================== RIGHT PANEL: LIVE CHAT BUBBLES */}
        <aside className="side-panel" aria-label="Live courtroom conversation">
          <div className="side-head">
            <h3>{hindi ? 'लाइव सुनवाई रिकॉर्ड' : 'Live Hearing Record'}</h3>
            <span className="tiny">
              {session.transcript.length} {hindi ? 'संदेश' : 'messages'} · {audioMuted ? (hindi ? 'आवाज़ बंद' : 'Audio muted') : (hindi ? 'भारतीय आवाज़ चालू' : 'Indian Voice ON')}
            </span>
          </div>

          <div className="transcript" ref={transcriptRef} onScroll={updateTranscriptPosition}>
            {session.transcript.map((t) => (
              <div
                key={t.id}
                className={`chat-bubble ${t.actor}${t.interrupted ? ' interrupted' : ''}`}
              >
                <div className="t-who">
                  <span className="bar" />
                  <span className="name">{hindi ? ACTOR_LABEL_HI[t.actor] || t.label || ACTOR_LABEL[t.actor] || t.actor : t.label || ACTOR_LABEL[t.actor] || t.actor}</span>
                  {t.language ? <span className="badge-mini">{t.language}</span> : null}
                  {t.voiceLabel ? <span className="badge-mini">{t.voiceLabel}</span> : null}
                  {t.interrupted ? <span className="badge-mini">Interrupted</span> : null}
                  {t.streaming ? <span className="badge-mini">{hindi ? 'बोल रहे हैं…' : 'Streaming…'}</span> : null}
                  <span className="stamp">
                    {new Date(t.at || Date.now()).toLocaleTimeString('en-IN', {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                </div>
                <div className="t-text">
                  {cleanBubbleText(t.text) || (t.streaming
                    ? <span className="thinking-inline">{hindi ? 'सोच रहे हैं' : 'Thinking'}<span className="typing-dots" aria-label={hindi ? 'सोच रहे हैं' : 'Thinking'}><i /><i /><i /></span></span>
                    : '…')}
                </div>
              </div>
            ))}
            {speaking && !speaking.text && !session.transcript.some((t) => t.streaming && !cleanBubbleText(t.text)) && (
              <div className={`chat-bubble ${speaking.actor || 'judge'} thinking`}>
                <div className="t-who">
                  <span className="bar" />
                  <span className="name">{speaking.label || actorLabel(speaking.actor)}</span>
                  <span className="badge-mini">{hindi ? 'विचार जारी' : 'Thinking'}</span>
                </div>
                <div className="t-text">
                  <span className="thinking-inline">{hindi ? 'सोच रहे हैं' : 'Thinking'}<span className="typing-dots" aria-label={hindi ? 'सोच रहे हैं' : 'Thinking'}><i /><i /><i /></span></span>
                </div>
              </div>
            )}
            {showTranscriptLatest && <button type="button" className="transcript-latest" onClick={() => { const el = transcriptRef.current; if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' }); setShowTranscriptLatest(false) }}>{hindi ? '↓ नवीनतम' : '↓ Latest'}</button>}
          </div>

          <div className="composer">
            {micNote ? (
              <div className="notice neutral" style={{ marginBottom: 6 }}>
                <span>!</span>
                <span>{micNote}</span>
              </div>
            ) : null}
            {closed ? (
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span className="small">All configured rounds completed.</span>
                <button className="btn btn-sm" onClick={closeHearing}>
                  <MarkGavel className="ic" />
                  End Hearing &amp; Evaluate
                </button>
              </div>
            ) : (
              <>
                <textarea
                  value={text + (interim ? ` ${interim}` : '')}
                  onChange={(e) => {
                    setText(e.target.value)
                    setInterim('')
                  }}
                  placeholder={
                    paused
                      ? (hindi ? 'सुनवाई रुकी है — भेजने के लिए फिर शुरू करें।' : 'Hearing paused — click Resume to submit.')
                      : (hindi ? 'अपनी दलील हिंदी, अंग्रेज़ी या हिंग्लिश में बोलें या लिखें…' : 'Speak or type your submission in English, Hindi (हिन्दी), or Hinglish…')
                  }
                  disabled={busy || paused}
                  aria-label={hindi ? 'आपकी दलील' : 'Your submission'}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey && !e.metaKey && !e.ctrlKey) {
                      e.preventDefault()
                      submit()
                    }
                  }}
                />
                <div className="c-bottom">
                  <span className="wordcount">
                    {text.trim() ? text.trim().split(/\s+/).length : 0} {hindi ? 'शब्द' : 'words'}
                    {listening ? (hindi ? ' · सुन रहा है' : ' · listening') : transcribingMic ? (hindi ? ' · लिख रहा है' : ' · transcribing') : ''}
                  </span>
                  <button
                    className="btn btn-sm"
                    onClick={submit}
                    disabled={busy || paused || !text.trim()}
                    aria-busy={busy || undefined}
                    data-loop-loader={busy ? 'true' : undefined}
                  >
                    {busy ? (hindi ? 'सुनवाई…' : 'Hearing…') : (hindi ? 'दलील भेजें' : 'Submit Argument')}
                    <MarkArrow className="ic" />
                  </button>
                </div>
              </>
            )}
          </div>
        </aside>

        <ChambersResearchDrawer />
      </div>

      {/* ============================================= BOTTOM CONTROLS BAR */}
      <div className="court-controls">
        <div className="row wrap gap-8">
          <button
            type="button"
            className={`icon-btn${listening ? ' on' : ''}`}
            onClick={toggleDictation}
            disabled={paused || transcribingMic}
            aria-busy={transcribingMic || undefined}
            data-loop-loader={transcribingMic ? 'true' : undefined}
          >
            <MarkMic />
            {listening ? (hindi ? 'माइक रोकें' : 'Stop Mic') : transcribingMic ? (hindi ? 'लिप्यंतरण…' : 'Transcribing…') : (hindi ? 'माइक' : 'Mic')}
          </button>

          <button
            type="button"
            className={`icon-btn${cameraEnabled ? ' on' : ''}`}
            onClick={() => dispatch({ type: 'SET_CAMERA_ENABLED', enabled: !cameraEnabled })}
          >
            <MarkRec />
            {cameraEnabled ? (hindi ? 'कैमरा चालू' : 'Camera On') : (hindi ? 'कैमरा बंद' : 'Camera Off')}
          </button>

          <button
            type="button"
            className={`icon-btn${audioMuted || !config.voiceEnabled ? ' on' : ''}`}
            onClick={() => {
              const nextMuted = !audioMuted
              dispatch({ type: 'SET_AUDIO_MUTED', muted: nextMuted })
              if (nextMuted && activeAudioRef.current) {
                activeAudioRef.current.pause()
              }
            }}
          >
            <MarkSound />
            {audioMuted || !config.voiceEnabled ? (hindi ? 'आवाज़ बंद' : 'Audio Muted') : (hindi ? 'आवाज़ चालू' : 'Audio On')}
          </button>

          <button
            type="button"
            className={`icon-btn${isAiSpeaking ? ' on' : ''}`}
            onClick={() => stopAllAgentSpeech({ notifyServer: true })}
            title="Interrupt active speaker immediately"
          >
            <MarkStop />
            Stop Agent
          </button>

          <button type="button" className="icon-btn" onClick={togglePause}>
            <MarkClock />
            {paused ? 'Resume' : 'Pause'}
          </button>
        </div>

        <div className="row wrap gap-8">
          <button
            type="button"
            className="btn btn-sm btn-ghost"
            onClick={() => dispatch({ type: 'TOGGLE_CHAMBERS' })}
          >
            <MarkBook className="ic" />
            {chambersOpen ? (hindi ? 'शोध बंद करें' : 'Close Research') : (hindi ? 'चैंबर शोध' : 'Chambers Research')}
          </button>

          <button type="button" className="btn btn-sm" onClick={closeHearing} disabled={endingHearing} aria-busy={endingHearing || undefined} data-loop-loader={endingHearing ? 'true' : undefined}>
            <MarkGavel className="ic" />
            {endingHearing ? (hindi ? 'मूल्यांकन…' : 'Evaluating…') : (hindi ? 'सुनवाई समाप्त करें' : 'End Hearing')}
          </button>
        </div>
      </div>

      {activeDocModal ? (
        <div className="doc-modal-backdrop" role="dialog" aria-modal="true" aria-label={activeDocModal.title}>
          <div className="doc-modal">
            <div className="side-head">
              <div>
                <span className="eyebrow">{activeDocModal.mark}</span>
                <h3>{activeDocModal.title}</h3>
              </div>
              <div className="row gap-8">
                {activeDocModal.url ? (
                  <a
                    href={activeDocModal.url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-sm btn-ghost"
                  >
                    Open Original File ↗
                  </a>
                ) : null}
                <button className="btn btn-sm" type="button" onClick={closeLeftDocument}>
                  Return to Hearing
                </button>
              </div>
            </div>
            <div className="case-scroll" style={{ padding: 18 }}>
              {docLoading ? (
                <WorkingIndicator label="Loading original document text" />
              ) : (
                <pre
                  style={{
                    whiteSpace: 'pre-wrap',
                    fontFamily: 'var(--serif)',
                    fontSize: 13.5,
                    lineHeight: 1.65,
                    color: 'var(--ink-900)',
                  }}
                >
                  {activeDocModal.text}
                </pre>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </>
  )
}
