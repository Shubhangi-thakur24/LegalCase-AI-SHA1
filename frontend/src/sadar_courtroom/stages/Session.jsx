import React, { useEffect, useRef, useState } from 'react'
import { useStore } from '../store.jsx'
import { courtroomApi } from '@/api/courtroom'
import { StageHead } from '../components/Chrome.jsx'
import { MarkArrow, MarkBook, MarkMic, MarkRec, MarkSound, MarkWitness } from '../components/Marks.jsx'
import { formatDuration } from '../lib/recorder.js'
import { base64AudioToBlobUrl } from '../lib/caseAdapter.js'

const GITA = {
  deva: 'अनुद्वेगकरं वाक्यं सत्यं प्रियहितं च यत् ।\nस्वाध्यायाभ्यसनं चैव वाङ्मयस्तप उच्यते ॥',
  translit:
    'anudvega-karaṁ vākyaṁ satyaṁ priya-hitaṁ ca yat | svādhyāyābhyasanaṁ caiva vāṅ-mayaṁ tapa ucyate ||',
  translation:
    'Speech that does not agitate, that is truthful, agreeable and beneficial — and the regular study of what has been learnt: that is called the austerity of speech.',
  cite: 'Bhagavad Gītā 17.15',
}

export default function Session() {
  const { state, dispatch } = useStore()
  const {
    caseId,
    caseData,
    side,
    config,
    voicePreferences,
    voiceCapabilities,
    participants,
    analysis,
  } = state

  const [sworn, setSworn] = useState(false)
  const [oathMode, setOathMode] = useState('gita') // 'gita' | 'skip'
  const [name, setName] = useState('')
  const [readyConfirmed, setReadyConfirmed] = useState(false)
  const [previewBusy, setPreviewBusy] = useState(false)
  const [voiceNote, setVoiceNote] = useState('')
  const [micStatus, setMicStatus] = useState('unchecked') // 'unchecked' | 'granted' | 'denied'
  const [camStatus, setCamStatus] = useState('off') // 'off' | 'granted' | 'denied'
  const [starting, setStarting] = useState(false)
  const [startError, setStartError] = useState('')
  const previewAudioRef = useRef(null)

  useEffect(() => {
    let alive = true
    courtroomApi
      .getVoiceStatus()
      .then((caps) => {
        if (!alive || !caps) return
        dispatch({ type: 'SET_VOICE_CAPS', caps })
        if (caps.savedPreferences) {
          dispatch({ type: 'SET_VOICE_PREFS', patch: caps.savedPreferences })
        }
      })
      .catch(() => {})
    return () => {
      alive = false
      if (previewAudioRef.current) {
        previewAudioRef.current.pause()
        previewAudioRef.current = null
      }
    }
  }, [dispatch])

  const yourParty = side === 'petitioner' ? caseData.parties?.petitioner : caseData.parties?.respondent
  const otherParty = side === 'petitioner' ? caseData.parties?.respondent : caseData.parties?.petitioner

  const updateVoicePref = (patch) => {
    dispatch({ type: 'SET_VOICE_PREFS', patch })
    courtroomApi.saveVoicePreferences({ ...voicePreferences, ...patch }).catch(() => {})
  }

  const testVoice = async () => {
    if (previewBusy) return
    if (previewAudioRef.current) {
      previewAudioRef.current.pause()
      previewAudioRef.current = null
    }
    setPreviewBusy(true)
    setVoiceNote('Synthesizing Adaptive Indian Voice preview…')
    try {
      const res = await courtroomApi.previewVoice({
        role: 'judge',
        voicePreferences,
      })
      if (!res?.audioBase64) {
        setVoiceNote('Audio preview returned empty; text transcript will accompany responses.')
        return
      }
      const { url } = base64AudioToBlobUrl(res.audioBase64, res.mimeType)
      const audio = new Audio(url)
      previewAudioRef.current = audio
      audio.onended = () => URL.revokeObjectURL(url)
      await audio.play()
      setVoiceNote(
        `Playing ${res.provider || 'Indian Voice'}${res.voiceId ? ` · ${res.voiceId}` : ''} (${res.accent || voicePreferences.accent}, ${voicePreferences.voiceGender})`,
      )
    } catch (err) {
      setVoiceNote(err?.message || 'Preview unavailable right now.')
    } finally {
      setPreviewBusy(false)
    }
  }

  const testMicrophone = async () => {
    if (!navigator?.mediaDevices?.getUserMedia) {
      setMicStatus('denied')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.getTracks().forEach((t) => t.stop())
      setMicStatus('granted')
    } catch {
      setMicStatus('denied')
    }
  }

  const toggleCamera = async (enable) => {
    dispatch({ type: 'SET_CAMERA_ENABLED', enabled: enable })
    updateVoicePref({ cameraEnabled: enable })
    if (!enable) {
      setCamStatus('off')
      return
    }
    if (!navigator?.mediaDevices?.getUserMedia) {
      setCamStatus('denied')
      dispatch({ type: 'SET_CAMERA_ENABLED', enabled: false })
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false })
      stream.getTracks().forEach((t) => t.stop())
      setCamStatus('granted')
    } catch {
      setCamStatus('denied')
      dispatch({ type: 'SET_CAMERA_ENABLED', enabled: false })
    }
  }

  const oathOk = oathMode === 'skip' || sworn
  const canEnter = !!side && readyConfirmed && oathOk && !starting

  const enter = async () => {
    if (!canEnter) return
    if (previewAudioRef.current) {
      previewAudioRef.current.pause()
      previewAudioRef.current = null
    }
    setStarting(true)
    setStartError('')
    const at = Date.now()
    const counselName = name.trim() || 'Counsel'
    const oathAccepted = oathMode === 'gita' && sworn

    dispatch({
      type: 'SET_OATH',
      patch: {
        accepted: oathAccepted,
        mode: oathMode,
        on: oathAccepted ? new Date(at).toISOString() : null,
        name: counselName,
      },
    })

    let createdSession = null
    if (caseId) {
      try {
        createdSession = await courtroomApi.createSession(caseId, {
          position: side,
          roundsCount: config.rounds,
          roundSeconds: config.roundSeconds,
          participants,
          voicePreferences,
        })
        dispatch({ type: 'SET_BACKEND_SESSION', session: createdSession })
      } catch (err) {
        setStartError(err?.message || 'Could not initialize backend hearing session.')
      }
    }

    const whoLabel = counselName.toLowerCase() === 'counsel' ? 'Counsel' : `Counsel ${counselName}`
    const openingText = oathAccepted
      ? `The Court is in session. ${whoLabel} appears for the ${side} on ceremonial affirmation (Bhagavad Gītā 17.15 simulation). You have ${config.rounds} round(s) of ${formatDuration(config.roundSeconds)}. Please state your preliminary submissions clearly and cite authorities from the record.`
      : `The Court is in session. ${whoLabel} appears for the ${side}. You have ${config.rounds} round(s) of ${formatDuration(config.roundSeconds)}. Please begin with your opening propositions grounded in the record.`

    dispatch({
      type: 'START_SESSION',
      hearingState: 'YOUR_TURN',
      transcript: [
        {
          id: `opening-${at}`,
          messageId: `opening-${at}`,
          actor: 'judge',
          speaker: 'judge',
          label: 'Hon’ble Presiding Judge',
          roleLabel: 'Presiding Bench',
          text: openingText,
          language: voicePreferences.accent === 'hi-IN' ? 'hi' : voicePreferences.accent === 'bilingual' ? 'mixed' : 'en',
          at,
          round: 1,
        },
      ],
    })
    setStarting(false)
  }

  const roundWord = config.rounds === 1 ? 'round' : 'rounds'
  const verifiedVoices = voiceCapabilities?.voices || voiceCapabilities?.verifiedIndianVoices || []

  return (
    <>
      <StageHead
        n={3}
        kicker="Stage three"
        title="Take your side & configure Indian voices"
        note="Select your party, hearing rounds, adaptive Indian voice profile, and optional camera before entering chambers."
      >
        <p className="lede mt-16" style={{ maxWidth: '64ch' }}>
          A hearing of {config.rounds} {roundWord} · {formatDuration(config.roundSeconds)} per round.
          Adaptive Indian English, Hindi, and Hinglish voices match your spoken language automatically.
        </p>
      </StageHead>

      <div className="setup-grid">
        <div>
          <span className="eyebrow mb-8" style={{ display: 'block' }}>
            Appear for
          </span>
          <div className="role-cards">
            <button
              className={`role-card${side === 'petitioner' ? ' active' : ''}`}
              onClick={() => dispatch({ type: 'SET_SIDE', side: 'petitioner' })}
            >
              <MarkBook className="rc-i" />
              <span className="rc-k">Moving party</span>
              <div className="rc-t">Petitioner</div>
              <div className="rc-d">
                {caseData.parties?.petitioner?.name}. You open, carry the burden, and close.
              </div>
            </button>
            <button
              className={`role-card${side === 'respondent' ? ' active' : ''}`}
              onClick={() => dispatch({ type: 'SET_SIDE', side: 'respondent' })}
            >
              <MarkWitness className="rc-i" />
              <span className="rc-k">Answering party</span>
              <div className="rc-t">Respondent</div>
              <div className="rc-d">
                {caseData.parties?.respondent?.name}. You reply, narrow issues, and defend the record.
              </div>
            </button>
          </div>

          <div className="panel pad mt-24">
            <div className="panel-head">
              <h3>Hearing configuration &amp; Adaptive Indian Voice</h3>
              <span className="tiny">Persists to your profile</span>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Rounds of argument
                <span>Number of structured hearing rounds</span>
              </div>
              <div className="seg">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    className={config.rounds === n ? 'on' : ''}
                    onClick={() => dispatch({ type: 'SET_CONFIG', patch: { rounds: n } })}
                  >
                    {n}
                  </button>
                ))}
              </div>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Round duration
                <span>{formatDuration(config.roundSeconds)} per round</span>
              </div>
              <input
                className="range"
                type="range"
                min="60"
                max="300"
                step="30"
                value={config.roundSeconds}
                onChange={(e) => dispatch({ type: 'SET_CONFIG', patch: { roundSeconds: Number(e.target.value) } })}
                aria-label="Round timer"
              />
            </div>

            <div className="option-row">
              <div className="opt-label">
                Audio output
                <span>Spoken AI Judge, opposing counsel &amp; witness</span>
              </div>
              <div className="seg">
                <button
                  className={config.voiceEnabled ? 'on' : ''}
                  onClick={() => dispatch({ type: 'SET_CONFIG', patch: { voiceEnabled: true } })}
                >
                  On
                </button>
                <button
                  className={!config.voiceEnabled ? 'on' : ''}
                  onClick={() => dispatch({ type: 'SET_CONFIG', patch: { voiceEnabled: false } })}
                >
                  Muted
                </button>
              </div>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Voice gender
                <span>Selects verified Indian neural voices</span>
              </div>
              <div className="seg">
                {[
                  { id: 'female', label: 'Female' },
                  { id: 'male', label: 'Male' },
                  { id: 'neutral', label: 'Neutral' },
                ].map((g) => (
                  <button
                    key={g.id}
                    className={voicePreferences.voiceGender === g.id ? 'on' : ''}
                    onClick={() => updateVoicePref({ voiceGender: g.id })}
                  >
                    {g.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Voice &amp; accent
                <span>
                  {verifiedVoices.length
                    ? `${verifiedVoices.length} verified Indian neural voices active`
                    : 'Indian English, Hindi, or Bilingual Hinglish'}
                </span>
              </div>
              <select
                className="select"
                style={{ width: 220 }}
                value={voicePreferences.accent}
                onChange={(e) => {
                  const accent = e.target.value
                  updateVoicePref({
                    accent,
                    languagePreference: voicePreferences.languagePreference === 'auto' ? 'auto' : accent,
                  })
                }}
                aria-label="Indian voice accent"
              >
                <option value="en-IN">Indian English (en-IN)</option>
                <option value="hi-IN">Hindi (India · hi-IN)</option>
                <option value="bilingual">Multilingual Hindi–English</option>
              </select>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Language detection mode
                <span>Auto adapts to Hindi, English, or Hinglish</span>
              </div>
              <select
                className="select"
                style={{ width: 220 }}
                value={voicePreferences.languagePreference}
                onChange={(e) => updateVoicePref({ languagePreference: e.target.value })}
                aria-label="Language detection mode"
              >
                <option value="auto">Auto-detect spoken language</option>
                <option value="en-IN">Force Indian English</option>
                <option value="hi-IN">Force Hindi</option>
                <option value="bilingual">Force Hinglish bilingual</option>
              </select>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Speaking style &amp; tone
                <span>Sets judicial cadence</span>
              </div>
              <select
                className="select"
                style={{ width: 220 }}
                value={voicePreferences.voiceStyle}
                onChange={(e) => updateVoicePref({ voiceStyle: e.target.value })}
                aria-label="Speaking style"
              >
                <option value="formal">Formal judicial tone</option>
                <option value="natural">Natural conversational voice</option>
                <option value="measured">Clear &amp; measured</option>
                <option value="slower_legal">Slower legal explanation</option>
              </select>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Voice pace ({Number(voicePreferences.speakingRate || 1).toFixed(2)}×)
                <span>Distinct agent voices: {voicePreferences.agentVoiceVariation ? 'Enabled' : 'Unified'}</span>
              </div>
              <div className="row gap-12">
                <input
                  className="range"
                  type="range"
                  min="0.75"
                  max="1.2"
                  step="0.05"
                  value={voicePreferences.speakingRate}
                  onChange={(e) => updateVoicePref({ speakingRate: Number(e.target.value) })}
                  aria-label="Voice pace"
                />
                <button
                  className={`chip${voicePreferences.agentVoiceVariation ? '' : ' muted'}`}
                  type="button"
                  onClick={() => updateVoicePref({ agentVoiceVariation: !voicePreferences.agentVoiceVariation })}
                >
                  {voicePreferences.agentVoiceVariation ? 'Distinct voices' : 'Single voice'}
                </button>
              </div>
            </div>

            <div className="row mt-16 wrap" style={{ justifyContent: 'space-between', gap: 12 }}>
              <button className="icon-btn" type="button" onClick={testVoice} disabled={previewBusy} aria-busy={previewBusy || undefined} data-loop-loader={previewBusy ? 'true' : undefined}>
                <MarkSound />
                {previewBusy ? 'Synthesizing…' : 'Preview voice'}
              </button>
              {voiceNote ? <span className="tiny">{voiceNote}</span> : null}
            </div>
          </div>
        </div>

        <div>
          <div className="panel pad">
            <div className="panel-head">
              <h3>Your brief &amp; participants</h3>
              <span className="tiny">{analysis?.proceeding?.label || 'High Court Hearing'}</span>
            </div>
            <div className="small" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div>
                <span className="eyebrow">Matter</span>
                <div className="serif" style={{ fontSize: 15, marginTop: 3 }}>
                  {caseData.title}
                </div>
              </div>
              <div>
                <span className="eyebrow">You appear for</span>
                <div style={{ marginTop: 3 }}>
                  {side
                    ? `${yourParty?.name} (${side === 'petitioner' ? 'Petitioner' : 'Respondent'})`
                    : 'Not yet chosen'}
                </div>
              </div>
              <div>
                <span className="eyebrow">Opposing party</span>
                <div style={{ marginTop: 3 }}>{side ? otherParty?.name : '—'}</div>
              </div>

              <div className="mt-8">
                <span className="eyebrow" style={{ display: 'block', marginBottom: 6 }}>
                  Active AI Courtroom Roles
                </span>
                <div className="chips">
                  {[
                    { key: 'judge', label: 'Judge (Locked)', locked: true },
                    { key: 'opposing_counsel', label: 'Opposing Counsel' },
                    { key: 'witness', label: 'Witness' },
                    { key: 'legal_research', label: 'Chambers Research' },
                    { key: 'court_clerk', label: 'Court Clerk' },
                  ].map((r) => (
                    <button
                      key={r.key}
                      type="button"
                      className="chip"
                      style={{
                        cursor: r.locked ? 'default' : 'pointer',
                        opacity: participants[r.key] ? 1 : 0.45,
                        borderColor: participants[r.key] ? 'var(--brass)' : undefined,
                      }}
                      onClick={() => {
                        if (!r.locked) dispatch({ type: 'SET_PARTICIPANTS', patch: { [r.key]: !participants[r.key] } })
                      }}
                    >
                      {participants[r.key] ? '✓ ' : ''}
                      {r.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="panel pad mt-24" style={{ background: 'var(--paper-200)' }}>
            <div className="panel-head">
              <h3>Audio &amp; optional camera check</h3>
              <span className="tiny">Required before sitting</span>
            </div>
            <div className="stack gap-12">
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span className="small">
                  Microphone:{' '}
                  <strong>
                    {micStatus === 'granted'
                      ? 'Ready for speech'
                      : micStatus === 'denied'
                        ? 'Blocked (typed input ready)'
                        : 'Optional · not checked'}
                  </strong>
                </span>
                <button className="btn-quiet" type="button" onClick={testMicrophone}>
                  <MarkMic style={{ width: 13, height: 13, marginRight: 5 }} />
                  Check mic
                </button>
              </div>

              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span className="small">
                  Camera (optional):{' '}
                  <strong>
                    {camStatus === 'granted'
                      ? 'Enabled'
                      : camStatus === 'denied'
                        ? 'Unavailable (audio/text mode)'
                        : 'Off'}
                  </strong>
                </span>
                <button
                  className="btn-quiet"
                  type="button"
                  onClick={() => toggleCamera(!state.cameraEnabled)}
                >
                  <MarkRec style={{ width: 13, height: 13, marginRight: 5 }} />
                  {state.cameraEnabled ? 'Disable camera' : 'Enable camera'}
                </button>
              </div>

              <label className="affirm" style={{ marginTop: 4 }}>
                <input
                  type="checkbox"
                  checked={readyConfirmed}
                  onChange={(e) => setReadyConfirmed(e.target.checked)}
                />
                <span>
                  I confirm I am ready to begin oral/written submissions under the Judge&apos;s courtroom rules.
                </span>
              </label>
            </div>
          </div>
        </div>
      </div>

      {/* --------------------------------------------------- optional ceremonial affirmation */}
      <section className="oath mt-32">
        <div className="oath-inner">
          <div>
            <span className="eyebrow" style={{ textAlign: 'center', display: 'block' }}>
              Optional ceremonial affirmation
            </span>
            <div className="oath-verse">
              <div className="oath-deva">
                {GITA.deva.split('\n').map((l, i) => (
                  <div key={i}>{l}</div>
                ))}
              </div>
              <div className="oath-translit">{GITA.translit}</div>
              <div className="oath-trans">“{GITA.translation}”</div>
              <div className="oath-cite">{GITA.cite} · Non-binding educational simulation</div>
            </div>
          </div>

          <div className="oath-form">
            <div className="seg mb-16">
              <button
                type="button"
                className={oathMode === 'gita' ? 'on' : ''}
                onClick={() => setOathMode('gita')}
              >
                Take Bhagavad Gītā Affirmation
              </button>
              <button
                type="button"
                className={oathMode === 'skip' ? 'on' : ''}
                onClick={() => setOathMode('skip')}
              >
                Skip affirmation
              </button>
            </div>

            <p className="small" style={{ marginBottom: 14, color: 'var(--ink-800)' }}>
              Counsel{' '}
              <input
                className="input"
                style={{ display: 'inline-block', width: 190, padding: '3px 8px', fontSize: 13 }}
                placeholder="your name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                aria-label="Counsel name"
              />{' '}
              appearing for the{' '}
              <span className="serif" style={{ fontStyle: 'italic' }}>
                {side || '—'}
              </span>
              . {oathMode === 'gita'
                ? 'Optional simulated affirmation that submissions rest truthfully on the record.'
                : 'Proceeding directly on standard professional readiness without ceremonial affirmation.'}
            </p>

            {oathMode === 'gita' ? (
              <label className="affirm">
                <input type="checkbox" checked={sworn} onChange={(e) => setSworn(e.target.checked)} />
                <span>
                  I take this optional simulated affirmation freely. Nothing in this rehearsal constitutes
                  real judicial oath or binds any court.
                </span>
              </label>
            ) : null}

            {startError ? (
              <div className="notice mt-16">
                <span>!</span>
                <span>{startError}</span>
              </div>
            ) : null}

            <div className="row" style={{ justifyContent: 'space-between', gap: 16 }}>
              <div className={`seal${sworn && oathMode === 'gita' ? ' sworn' : ''}`}>
                {oathMode === 'gita' && sworn ? (
                  <>
                    On the
                    <br />
                    Gītā
                    <br />
                    affirmed
                  </>
                ) : (
                  <>
                    Seal
                    <br />
                    of the
                    <br />
                    chamber
                  </>
                )}
              </div>
              <button className="btn" onClick={enter} disabled={!canEnter} aria-busy={starting || undefined} data-loop-loader={starting ? 'true' : undefined}>
                {starting ? 'Assembling Court…' : 'Enter the court'}
                <MarkArrow className="ic" />
              </button>
            </div>
            {!side ? <p className="tiny mt-16">Choose Petitioner or Respondent to enter.</p> : null}
          </div>
        </div>
      </section>

      <div className="stage-actions">
        <button className="btn-quiet" onClick={() => dispatch({ type: 'GOTO', stage: 1 })}>
          ← Amend the record
        </button>
        <span className="tiny">
          {canEnter
            ? 'Ready to enter chambers'
            : !side
              ? 'Select a side'
              : !readyConfirmed
                ? 'Confirm readiness above'
                : 'Check or skip optional affirmation'}
        </span>
      </div>
    </>
  )
}
