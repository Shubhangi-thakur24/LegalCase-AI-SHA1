import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useStore } from '../store.jsx'
import { Chamber } from '../three/chamber.js'
import { selectLenses } from '../engine/analyze.js'
import { runRound, ROUND_FOCUS } from '../engine/rounds.js'
import { startSessionRecording, formatDuration, downloadBlob } from '../lib/recorder.js'
import { createDictation, recognitionSupported, speak, cancelSpeech } from '../lib/speech.js'
import {
  MarkArrow,
  MarkClock,
  MarkMic,
  MarkMicOff,
  MarkRec,
  MarkStop,
  MarkGavel,
} from '../components/Marks.jsx'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const ACTOR_LABEL = {
  bench: 'The Bench',
  opposing: 'Opposing counsel',
  witness: 'Witness',
  procedure: 'Court officer',
  user: 'You, at the bar',
}

const SHOTS = [
  ['establish', 'Chamber'],
  ['advocate', 'At the bar'],
  ['bench', 'The Bench'],
  ['reverse', 'From the dais'],
  ['side', 'Oblique'],
  ['plan', 'Plan'],
]

export default function Courtroom() {
  const { state, dispatch } = useStore()
  const { caseData, side, config, session, oath } = state

  const canvasRef = useRef(null)
  const chamberRef = useRef(null)
  const wrapRef = useRef(null)
  const videoRef = useRef(null)
  const recRef = useRef(null)
  const dictationRef = useRef(null)
  const transcriptRef = useRef(null)
  const aborted = useRef(false)
  const lastBench = useRef('')

  const [refused, setRefused] = useState([])
  const [text, setText] = useState('')
  const [interim, setInterim] = useState('')
  const [listening, setListening] = useState(false)
  const [busy, setBusy] = useState(false)
  const [speaking, setSpeaking] = useState(null)
  const [shot, setShot] = useState('establish')
  const [remaining, setRemaining] = useState(config.roundSeconds)
  const [overrun, setOverrun] = useState(false)
  const [recState, setRecState] = useState({ status: 'idle', mode: null, message: '' })
  const [closed, setClosed] = useState(false)

  const lenses = useMemo(() => selectLenses(caseData, '', 9), [caseData])
  const round = session.roundIndex
  const focus = ROUND_FOCUS[Math.min(round - 1, ROUND_FOCUS.length - 1)]
  const isLast = round >= config.rounds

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
    const map = {
      KeyW: 'forward',
      ArrowUp: 'forward',
      KeyS: 'back',
      ArrowDown: 'back',
      KeyA: 'left',
      ArrowLeft: 'left',
      KeyD: 'right',
      ArrowRight: 'right',
    }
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

  /* ------------------------------------------------------------- recording */

  useEffect(() => {
    aborted.current = false
    let local = null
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
      }
    })()
    return () => {
      aborted.current = true
      if (local) local.cancel()
      cancelSpeech()
    }
  }, [])

  const retryRecording = async () => {
    setRecState({ status: 'starting', mode: null, message: '' })
    const res = await startSessionRecording({ withVideo: true })
    if (res.ok) {
      recRef.current = res
      if (videoRef.current && res.mode === 'video') videoRef.current.srcObject = res.stream
      setRecState({ status: 'live', mode: res.mode, message: '' })
    } else {
      setRecState({ status: 'blocked', mode: null, message: res.message })
    }
  }

  /* ---------------------------------------------------------------- timer */

  useEffect(() => {
    setRemaining(config.roundSeconds)
    setOverrun(false)
  }, [round, config.roundSeconds])

  useEffect(() => {
    if (busy || closed) return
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
  }, [busy, closed, round])

  /* ------------------------------------------------------------- dictation */

  const toggleDictation = () => {
    if (listening) {
      dictationRef.current?.stop()
      setListening(false)
      return
    }
    if (!recognitionSupported()) {
      setRefused((r) => [...new Set([...r, 'dictation'])])
      return
    }
    const d = createDictation({
      onInterim: (i) => setInterim(i),
      onFinal: (all) => {
        setText((t) => (all.length > t.length ? all : t))
        setInterim('')
      },
      onError: () => {
        setListening(false)
        setRefused((r) => [...new Set([...r, 'dictation-denied'])])
      },
      onEnd: () => setListening(false),
    })
    if (!d) {
      setRefused((r) => [...new Set([...r, 'dictation'])])
      return
    }
    dictationRef.current = d
    setListening(true)
    d.start()
  }

  /* ------------------------------------------------------------ transcript */

  useEffect(() => {
    const el = transcriptRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [session.transcript.length, speaking])

  const pushEntry = useCallback(
    (actor, txt, extra = {}) => {
      dispatch({
        type: 'ADD_ENTRIES',
        entries: [
          {
            id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            actor,
            label: extra.label || ACTOR_LABEL[actor],
            text: txt,
            at: Date.now(),
            round,
            kind: extra.kind,
          },
        ],
      })
    },
    [dispatch, round],
  )

  const speakerOf = (actor) =>
    actor === 'bench' ? 'bench' : actor === 'opposing' ? 'opposing' : actor === 'witness' ? 'witness' : 'advocate'

  /* --------------------------------------------------------------- submit */

  const submit = async () => {
    if (busy) return
    const body = text.trim()
    if (!body) return
    setBusy(true)
    if (listening) {
      dictationRef.current?.stop()
      setListening(false)
    }
    cancelSpeech()
    pushEntry('user', body)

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
      chamberRef.current?.setSpeaker(speakerOf(b.actor))
      setSpeaking({ label: ACTOR_LABEL[b.actor], text: b.text })
      pushEntry(b.actor, b.text, {
        label: b.witnessName
          ? `${b.witnessId ? `${b.witnessId} — ` : ''}${b.witnessName}`
          : undefined,
        kind: b.kind,
      })
      if (config.voiceEnabled && b.actor !== 'procedure') {
        speak(b.text, { voiceURI: config.voiceURI, rate: config.voiceRate, pitch: b.actor === 'bench' ? 0.92 : 1.04 })
      }
      await sleep(b.actor === 'bench' ? 1500 : 1150)
    }

    chamberRef.current?.setSpeaker(null)
    setSpeaking(null)
    dispatch({ type: 'SET_ROUND_RESULT', round, result })
    setText('')
    setInterim('')
    if (!isLast) dispatch({ type: 'NEXT_ROUND', round: round + 1 })
    else setClosed(true)
    setBusy(false)
  }

  /* ---------------------------------------------------------------- close */

  const closeHearing = async () => {
    setBusy(true)
    cancelSpeech()
    let recording = null
    if (recRef.current && recState.status === 'live') {
      const out = await recRef.current.stop()
      recording = { url: out.url, mode: out.mode, mimeType: out.mimeType, durationMs: out.durationMs }
      recRef.current = null
    }
    dispatch({ type: 'SET_RECORDING', recording })
    dispatch({ type: 'FINISH' })
  }

  const stopRecordingEarly = async () => {
    if (!recRef.current) return
    const out = await recRef.current.stop()
    recRef.current = null
    setRecState({ status: 'saved', mode: out.mode, message: '' })
    dispatch({
      type: 'SET_RECORDING',
      recording: { url: out.url, mode: out.mode, mimeType: out.mimeType, durationMs: out.durationMs },
    })
  }

  const status = recState.status
  const pct = Math.max(0, Math.min(1, remaining / config.roundSeconds))
  const yourName = side === 'petitioner' ? caseData.parties?.petitioner?.name : caseData.parties?.respondent?.name

  return (
    <>
      <div className="stage-head" style={{ paddingBottom: 18, marginBottom: 20 }}>
        <div>
          <div className="idx">
            <span className="n">04</span>
            <span className="t">Stage four · in chambers</span>
          </div>
          <h1 style={{ fontSize: 'clamp(24px,2.7vw,34px)' }}>{caseData.title}</h1>
          <div className="row wrap mt-8" style={{ gap: 14 }}>
            <span className="tiny">{caseData.forum}</span>
            <span className="tiny sep">·</span>
            <span className="tiny">
              You appear for {yourName} ({side})
            </span>
            <span className="tiny sep">·</span>
            <span className="tiny">Round {round} of {config.rounds}</span>
          </div>
        </div>
        <div className="side-note court-note" style={{ fontSize: 13 }}>
          <span className="eyebrow" style={{ marginBottom: 6 }}>Round {round} · {focus.title}</span>
          {focus.brief}
        </div>
      </div>

      <div className="court">
        <div className="stage-wrap" ref={wrapRef}>
          <canvas ref={canvasRef} className="stage-canvas" />

          <div className="hud">
            <div className="hud-top">
              <div className="round-tag">
                <span className="round-num">{String(round).padStart(2, '0')}</span>
                <div className="round-meta">
                  <div className="k">Round {round} of {config.rounds}</div>
                  <div className="t">{focus.title} — {focus.subtitle}</div>
                </div>
              </div>

              <div className="row gap-12" style={{ alignItems: 'flex-start' }}>
                <div className={`rec-chip${status === 'live' ? ' live' : ''}`}>
                  <span className={`dot${status === 'live' ? ' live' : ''}`} />
                  {status === 'live'
                    ? recState.mode === 'video'
                      ? 'Recording'
                      : 'Audio only'
                    : status === 'starting'
                      ? 'Requesting'
                      : status === 'saved'
                        ? 'Saved'
                        : 'No record'}
                </div>
                <div className="timer">
                  <div className={`clock${remaining <= 30 && remaining > 0 ? ' warn' : ''}`}>
                    {formatDuration(remaining)}
                  </div>
                  <div className="lbl">{overrun ? 'Time taken' : 'Time on your feet'}</div>
                </div>
              </div>
              <div className="timer-bar">
                <i style={{ width: `${pct * 100}%` }} />
              </div>
            </div>

            {speaking ? (
              <div className="speaking-now">
                <div className="speak-item">
                  <span className="who">{speaking.label}</span>
                  {speaking.text.length > 230 ? `${speaking.text.slice(0, 230)}…` : speaking.text}
                </div>
              </div>
            ) : null}

            {status === 'live' && recState.mode === 'video' ? (
              <div className="pip">
                <video ref={videoRef} autoPlay muted playsInline />
                <span className="pip-lbl">You · recording</span>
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

              <div className="row gap-12" style={{ alignItems: 'flex-end' }}>
                <div className="move-pad" aria-label="Move the advocate">
                  <span className="spacer" />
                  <button onPointerDown={holdPad('forward', true)} onPointerUp={holdPad('forward', false)} onPointerLeave={holdPad('forward', false)} aria-label="Forward">
                    ↑
                  </button>
                  <span className="spacer" />
                  <button onPointerDown={holdPad('left', true)} onPointerUp={holdPad('left', false)} onPointerLeave={holdPad('left', false)} aria-label="Left">
                    ←
                  </button>
                  <button onPointerDown={holdPad('back', true)} onPointerUp={holdPad('back', false)} onPointerLeave={holdPad('back', false)} aria-label="Back">
                    ↓
                  </button>
                  <button onPointerDown={holdPad('right', true)} onPointerUp={holdPad('right', false)} onPointerLeave={holdPad('right', false)} aria-label="Right">
                    →
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* ------------------------------------------------------- side panel */}
        <aside className="side-panel">
          <div className="side-head">
            <h3>The record</h3>
            <span className="tiny">{session.transcript.length} entries</span>
          </div>

          <div className="transcript" ref={transcriptRef}>
            <div className="t-item bench note">
              <div className="t-who">
                <span className="bar" />
                <span className="name">Chamber</span>
              </div>
              <div className="t-text">
                {oath?.accepted
                  ? `${oath.name || 'Counsel'} is on affirmation on the Gītā. ${focus.brief}`
                  : focus.brief}
              </div>
            </div>

            {session.transcript.map((t) => (
              <div key={t.id} className={`t-item ${t.actor}${t.kind ? ` ${t.kind}` : ''}`}>
                <div className="t-who">
                  <span className="bar" />
                  <span className="name">{t.label}</span>
                  <span className="stamp">
                    {new Date(t.at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                  </span>
                </div>
                <div className="t-text">{t.text}</div>
              </div>
            ))}

            {busy ? (
              <div className="t-item">
                <div className="t-who">
                  <span className="bar" />
                  <span className="name">Chamber</span>
                </div>
                <div className="t-text">
                  <span className="dot live" style={{ display: 'inline-block', marginRight: 8 }} />
                  The Bench is considering.
                </div>
              </div>
            ) : null}
          </div>

          <div className="composer">
            {status === 'blocked' ? (
              <div className="notice">
                <span style={{ flex: 'none' }}>!</span>
                <span>
                  {recState.message}{' '}
                  <button
                    className="btn-quiet"
                    style={{ padding: 0, textDecoration: 'underline', color: 'inherit' }}
                    onClick={retryRecording}
                  >
                    Try again
                  </button>
                </span>
              </div>
            ) : null}

            {refused.includes('dictation') || refused.includes('dictation-denied') ? (
              <div className="notice neutral">
                <span style={{ flex: 'none' }}>!</span>
                <span>
                  Dictation is unavailable {refused.includes('dictation-denied') ? '(microphone blocked)' : 'in this browser'}. Type your
                  submission — the evaluation is identical.
                </span>
              </div>
            ) : null}

            {overrun ? (
              <div className="notice neutral">
                <span style={{ flex: 'none' }}>!</span>
                <span>Your time has run out. You may still submit; the Court will note the overrun.</span>
              </div>
            ) : null}

            {closed ? (
              <div>
                <p className="serif" style={{ fontSize: 15, marginBottom: 12 }}>
                  The arguments are closed. The Court will rise and record its assessment.
                </p>
                <div className="row" style={{ justifyContent: 'space-between' }}>
                  <button className="btn-quiet" onClick={() => downloadBlob(state.recording?.url || '', 'sadar-adalat.webm')} disabled={!state.recording}>
                    Save recording
                  </button>
                  <button className="btn" onClick={closeHearing} disabled={busy}>
                    <MarkGavel className="ic" />
                    {busy ? 'Closing' : 'Close the hearing'}
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div className="c-top">
                  <span className="eyebrow">
                    Round {round} · {focus.title}
                  </span>
                  <div className="row gap-8">
                    {status === 'live' ? (
                      <button className="icon-btn" onClick={stopRecordingEarly} title="Stop recording">
                        <MarkStop />
                        Stop
                      </button>
                    ) : null}
                    <button
                      className={`icon-btn${listening ? ' on' : ''}`}
                      onClick={toggleDictation}
                      disabled={busy}
                      title="Dictate your submission"
                    >
                      {listening ? <MarkMic /> : <MarkMic />}
                      {listening ? 'Listening' : 'Dictate'}
                    </button>
                  </div>
                </div>

                <textarea
                  value={text + (interim ? ` ${interim}` : '')}
                  onChange={(e) => {
                    setText(e.target.value)
                    setInterim('')
                  }}
                  placeholder={
                    round === 1
                      ? 'May it please this Court. I appear for the… My submissions are in three parts. First, on maintainability…'
                      : round === 2
                        ? 'The provision I rely on is… The document at Exhibit… The authority for that proposition is…'
                        : 'The relief I seek is… If the Court is with me, the smallest order that preserves the position is…'
                  }
                  disabled={busy}
                  aria-label="Your submission"
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey && !e.metaKey && !e.ctrlKey) {
                      e.preventDefault()
                      submit()
                    }
                  }}
                />

                <div className="c-bottom">
                  <span className="wordcount">
                    {(text.trim() ? text.trim().split(/\s+/).length : 0)} words
                    {listening ? ' · dictating' : ''}
                  </span>
                  <button className="btn btn-sm" onClick={submit} disabled={busy || !text.trim()}>
                    {busy ? 'Rising' : isLast ? 'Submit and close' : 'Rise and submit'}
                    <MarkArrow className="ic" />
                  </button>
                </div>
              </>
            )}
          </div>
        </aside>
      </div>

      <div className="row wrap mt-16" style={{ justifyContent: 'space-between' }}>
        <div className="row gap-16 wrap">
          <span className="tiny">
            <MarkClock style={{ width: 11, height: 11, verticalAlign: '-1px', marginRight: 4 }} />
            The clock pauses while the Bench speaks.
          </span>
          <span className="tiny">W A S D or arrow keys to move at the bar · drag the chamber to look</span>
        </div>
        <div className="row gap-8">
          {recState.status === 'blocked' ? (
            <span className="tiny">Transcript-only sitting</span>
          ) : (
            <span className="tiny">
              {recState.mode === 'video' ? 'Camera & microphone' : recState.mode === 'audio' ? 'Microphone only' : 'Preparing capture'}
            </span>
          )}
          <MarkRec style={{ width: 14, height: 14, opacity: 0.4 }} />
        </div>
      </div>
    </>
  )
}
