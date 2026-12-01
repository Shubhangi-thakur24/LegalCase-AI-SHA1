import React, { useEffect, useMemo, useState } from 'react'
import { useStore } from '../store.jsx'
import { StageHead } from '../components/Chrome.jsx'
import { MarkArrow, MarkBook, MarkMic, MarkSound, MarkWitness } from '../components/Marks.jsx'
import { loadVoices, rankVoices, speak, cancelSpeech, ttsSupported } from '../lib/speech.js'
import { formatDuration } from '../lib/recorder.js'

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
  const { caseData, side, config, analysis } = state

  const [voices, setVoices] = useState([])
  const [sworn, setSworn] = useState(false)
  const [name, setName] = useState('')
  const [voiceNote, setVoiceNote] = useState('')

  useEffect(() => {
    let alive = true
    loadVoices().then((v) => {
      if (alive) setVoices(rankVoices(v))
    })
    return () => {
      alive = false
    }
  }, [])

  const yourParty = side === 'petitioner' ? caseData.parties?.petitioner : caseData.parties?.respondent
  const otherParty = side === 'petitioner' ? caseData.parties?.respondent : caseData.parties?.petitioner

  const testVoice = () => {
    if (!ttsSupported()) {
      setVoiceNote('This browser does not expose speech synthesis. The hearing will run silently, on the transcript.')
      return
    }
    cancelSpeech()
    const r = speak(
      `May it please this Court. I appear for the ${side || 'petitioner'}. My submissions are in three parts.`,
      {
        voiceURI: config.voiceURI,
        rate: config.voiceRate,
        pitch: 0.96,
        onError: () => setVoiceNote('The selected voice could not be played; the default will be used.'),
      },
    )
    if (!r.ok) setVoiceNote('Voice playback is unavailable in this browser.')
    else setVoiceNote('')
  }

  const canEnter = !!side && sworn

  const enter = () => {
    if (!canEnter) return
    cancelSpeech()
    const at = Date.now()
    dispatch({
      type: 'SET_OATH',
      patch: { accepted: true, on: new Date(at).toISOString(), name: name.trim() || 'Counsel' },
    })
    dispatch({
      type: 'START_SESSION',
      transcript: [
        {
          id: `oath-${at}`,
          actor: 'procedure',
          label: 'Court officer',
          text: `The Court is assembled. ${name.trim() || 'Counsel'} affirms on the Bhagavad Gītā and is permitted to address the Bench for the ${side}. Matter taken up: ${caseData.title}.`,
          at,
        },
      ],
    })
  }

  const roundWord = config.rounds === 1 ? 'round' : 'rounds'

  return (
    <>
      <StageHead
        n={3}
        kicker="Stage three"
        title="Take your side, then take the oath"
        note="You will argue as one party; the machine argues as the other. The Bench is not on anyone's side, and the witness box is not obliged to help you."
      >
        <p className="lede mt-16" style={{ maxWidth: '60ch' }}>
          A session of {config.rounds} {roundWord} of {formatDuration(config.roundSeconds)} each. The
          Bench interrupts, the opposite counsel answers, and the record is kept throughout.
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
                {caseData.parties?.petitioner?.name}. You open, you carry the burden, and you close.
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
                {caseData.parties?.respondent?.name}. You answer, you narrow, and you concede only what
                must be conceded.
              </div>
            </button>
          </div>

          <div className="panel pad mt-24">
            <div className="panel-head">
              <h3>Session</h3>
              <span className="tiny">You may change this until you enter</span>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Rounds of argument
                <span>Each round ends when you rise and submit</span>
              </div>
              <div className="seg">
                {[1, 2, 3].map((n) => (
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
                Time on your feet
                <span>{formatDuration(config.roundSeconds)} per round · the clock does not stop for interruptions</span>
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
                The Bench speaks aloud
                <span>Browser voice · the Bench, opposing counsel and the witness</span>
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
                  Off
                </button>
              </div>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Voice
                <span>
                  {!ttsSupported()
                    ? 'Speech synthesis unavailable'
                    : voices.length
                      ? `${voices.length} voices available on this device`
                      : 'System default voice'}
                </span>
              </div>
              <select
                className="select"
                style={{ width: 200 }}
                value={config.voiceURI}
                onChange={(e) => dispatch({ type: 'SET_CONFIG', patch: { voiceURI: e.target.value } })}
                disabled={!voices.length}
              >
                <option value="">Default</option>
                {voices.map((v) => (
                  <option key={v.voiceURI} value={v.voiceURI}>
                    {v.name} · {v.lang}
                  </option>
                ))}
              </select>
            </div>

            <div className="option-row">
              <div className="opt-label">
                Pace
                <span>{config.voiceRate.toFixed(2)}× · slower reads as more considered</span>
              </div>
              <input
                className="range"
                type="range"
                min="0.7"
                max="1.2"
                step="0.05"
                value={config.voiceRate}
                onChange={(e) => dispatch({ type: 'SET_CONFIG', patch: { voiceRate: Number(e.target.value) } })}
                aria-label="Voice pace"
              />
            </div>

            <div className="row mt-16" style={{ justifyContent: 'space-between' }}>
              <button className="icon-btn" onClick={testVoice}>
                <MarkSound />
                Hear the Bench
              </button>
              {voiceNote ? <span className="tiny">{voiceNote}</span> : null}
            </div>
          </div>
        </div>

        <div>
          <div className="panel pad">
            <div className="panel-head">
              <h3>Your brief</h3>
              <span className="tiny">{analysis?.proceeding?.kind === 'writ' ? 'Writ' : analysis?.proceeding?.kind === 'application' ? 'Application' : analysis?.proceeding?.kind === 'suit' ? 'Suit' : 'Proceeding'}</span>
            </div>
            <div className="small" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div>
                <span className="eyebrow">Matter</span>
                <div className="serif" style={{ fontSize: 15, marginTop: 3 }}>
                  {caseData.title}
                </div>
              </div>
              <div>
                <span className="eyebrow">Forum</span>
                <div style={{ marginTop: 3 }}>{caseData.forum}</div>
              </div>
              <div>
                <span className="eyebrow">You appear for</span>
                <div style={{ marginTop: 3 }}>
                  {side
                    ? `${yourParty?.name} — ${side === 'petitioner' ? 'petitioner' : 'respondent'}`
                    : 'Not yet chosen'}
                </div>
              </div>
              <div>
                <span className="eyebrow">Opposing counsel</span>
                <div style={{ marginTop: 3 }}>
                  {side ? `The machine, for ${otherParty?.name}` : '—'}
                </div>
              </div>
              {analysis?.proceeding?.steps?.length ? (
                <div>
                  <span className="eyebrow">Hearing sequence</span>
                  <ol className="record-facts mt-8" style={{ marginTop: 8 }}>
                    {analysis.proceeding.steps.slice(0, 3).map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ol>
                </div>
              ) : null}
            </div>
          </div>

          <div className="panel pad mt-24" style={{ background: 'var(--paper-200)' }}>
            <span className="eyebrow">Before you rise</span>
            <ul className="list" style={{ marginTop: 10, gap: 10 }}>
              <li>
                Speak in numbered propositions. The Bench takes notes in the order you give them.
              </li>
              <li>Name the provision before the principle. Cite the exhibit before the inference.</li>
              <li>
                When interrupted, answer first and expand second. Length is not depth.
              </li>
              <li>
                Everything you type or dictate is transcribed, scored and played back to you at the
                end.
              </li>
            </ul>
          </div>
        </div>
      </div>

      {/* ------------------------------------------------------------- oath */}
      <section className="oath mt-32">
        <div className="oath-inner">
          <div>
            <span className="eyebrow" style={{ textAlign: 'center', display: 'block' }}>
              The affirmation
            </span>
            <div className="oath-verse">
              <div className="oath-deva">
                {GITA.deva.split('\n').map((l, i) => (
                  <div key={i}>{l}</div>
                ))}
              </div>
              <div className="oath-translit">{GITA.translit}</div>
              <div className="oath-trans">“{GITA.translation}”</div>
              <div className="oath-cite">{GITA.cite}</div>
            </div>
          </div>

          <div className="oath-form">
            <p className="small" style={{ marginBottom: 14, color: 'var(--ink-800)' }}>
              I,{' '}
              <input
                className="input"
                style={{ display: 'inline-block', width: 190, padding: '3px 8px', fontSize: 13 }}
                placeholder="your name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                aria-label="Name for the oath"
              />{' '}
              , appearing as counsel for the{' '}
              <span className="serif" style={{ fontStyle: 'italic' }}>
                {side || '—'}
              </span>
              , do affirm on the Bhagavad Gītā that I shall address this Court only upon the truth as
              I know it; that I shall not cite an authority I have not read; and that I shall not
              misstate the record.
            </p>

            <label className="affirm">
              <input type="checkbox" checked={sworn} onChange={(e) => setSworn(e.target.checked)} />
              <span>
                I have read the affirmation above and I take it freely. I understand that the
                transcript of this sitting will be evaluated and that nothing said here binds any
                court.
              </span>
            </label>

            <div className="row" style={{ justifyContent: 'space-between', gap: 16 }}>
              <div className={`seal${sworn ? ' sworn' : ''}`}>
                {sworn ? (
                  <>
                    On the
                    <br />
                    Gītā
                    <br />
                    sworn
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
              <button className="btn" onClick={enter} disabled={!canEnter}>
                Enter the court
                <MarkArrow className="ic" />
              </button>
            </div>
            {!side ? <p className="tiny mt-16">Choose a side before you take the oath.</p> : null}
          </div>
        </div>
      </section>

      <div className="stage-actions">
        <button className="btn-quiet" onClick={() => dispatch({ type: 'GOTO', stage: 1 })}>
          ← Amend the record
        </button>
        <span className="tiny">
          {sworn ? 'Oath recorded in this sitting' : 'The oath must be taken to proceed'}
        </span>
      </div>
    </>
  )
}
