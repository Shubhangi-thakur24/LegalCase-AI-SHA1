import React, { useEffect, useMemo, useState } from 'react'
import { useStore } from '../store.jsx'
import { courtroomApi } from '@/api/courtroom'
import { evaluateSession } from '../engine/evaluate.js'
import { runRound } from '../engine/rounds.js'
import { selectLenses } from '../engine/analyze.js'
import { StageHead } from '../components/Chrome.jsx'
import { formatDuration, downloadBlob } from '../lib/recorder.js'
import { MarkBack, MarkDownload, MarkGavel } from '../components/Marks.jsx'

function Dial({ value, label }) {
  const r = 64
  const c = 2 * Math.PI * r
  const off = c * (1 - Math.max(0, Math.min(100, value)) / 100)
  return (
    <div className="dial">
      <svg width="148" height="148" viewBox="0 0 148 148">
        <circle cx="74" cy="74" r={r} fill="none" stroke="rgba(43,27,18,0.12)" strokeWidth="1" />
        <circle
          cx="74"
          cy="74"
          r={r}
          fill="none"
          stroke="var(--ink-900)"
          strokeWidth="3"
          strokeDasharray={c}
          strokeDashoffset={off}
          strokeLinecap="butt"
          style={{ transition: 'stroke-dashoffset 1.1s cubic-bezier(.2,.8,.3,1)' }}
        />
        <circle cx="74" cy="10" r="1.6" fill="var(--seal)" />
      </svg>
      <div className="val">
        <div>
          <div className="n">{value}</div>
          <div className="b">{label}</div>
        </div>
      </div>
    </div>
  )
}

export default function Evaluation() {
  const { state, dispatch } = useStore()
  const { caseId, caseData, side, session, oath, recording, backendSession, sessionHistory } = state
  const [selectedPastSession, setSelectedPastSession] = useState(null)

  useEffect(() => {
    if (!caseId) return
    let active = true
    courtroomApi
      .listSessions(caseId)
      .then((sessions) => {
        if (active) dispatch({ type: 'SET_SESSION_HISTORY', sessions })
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [caseId, dispatch])

  const activeBackendSession = selectedPastSession || backendSession
  const activeTranscript = useMemo(() => {
    if (selectedPastSession?.rounds?.length) {
      return selectedPastSession.rounds.map((r, i) => ({
        id: r.id || `past-${i}`,
        actor: r.speaker,
        label: r.speaker === 'user' ? 'You (Counsel)' : r.speaker === 'judge' ? 'Hon’ble Presiding Judge' : r.speaker,
        text: r.content,
        at: r.createdAt || Date.now(),
      }))
    }
    if (session.transcript.length) return session.transcript
    if (backendSession?.rounds?.length) {
      return backendSession.rounds.map((r, i) => ({
        id: r.id || `be-${i}`,
        actor: r.speaker,
        label: r.speaker === 'user' ? 'You (Counsel)' : r.speaker === 'judge' ? 'Hon’ble Presiding Judge' : r.speaker,
        text: r.content,
        at: r.createdAt || Date.now(),
      }))
    }
    return []
  }, [selectedPastSession, session.transcript, backendSession])

  const derivedRounds = useMemo(() => {
    if (session.results.filter(Boolean).length) return session.results
    const userTurns = activeTranscript.filter((t) => t.actor === 'user' && String(t.text || '').trim())
    if (!userTurns.length) return []
    const lenses = selectLenses(caseData, '', 9)
    return userTurns.map((t, i) =>
      runRound({
        round: i + 1,
        side: activeBackendSession?.position || side || 'petitioner',
        text: t.text,
        caseData,
        lenses,
        elapsedLabel: 'on record',
        prevBench: '',
        rounds: userTurns.length,
      }),
    )
  }, [session.results, activeTranscript, caseData, activeBackendSession, side])

  const fallbackReport = useMemo(
    () =>
      evaluateSession({
        caseData,
        side: activeBackendSession?.position || side,
        rounds: derivedRounds,
        oath,
        durationSec: session.endedAt && session.startedAt ? (session.endedAt - session.startedAt) / 1000 : 0,
        recordingMode: recording?.mode || 'transcript',
      }),
    [caseData, activeBackendSession, side, derivedRounds, oath, session, recording],
  )

  const report = useMemo(() => {
    const userTurns = activeTranscript.filter((t) => t.actor === 'user')
    const transcriptWords = userTurns.reduce(
      (sum, t) => sum + (String(t.text || '').trim() ? String(t.text).trim().split(/\s+/).length : 0),
      0,
    )
    const computedRounds =
      activeBackendSession?.rounds?.filter((r) => r.speaker === 'user')?.length ||
      userTurns.length ||
      fallbackReport.meta.rounds
    const computedWords = fallbackReport.aggregate.words || transcriptWords

    const rawEv = activeBackendSession?.evaluation
    const ev = rawEv?.structuredData || rawEv
    if (!ev || ev.overall == null) {
      return {
        ...fallbackReport,
        aggregate: { ...fallbackReport.aggregate, words: computedWords },
        meta: { ...fallbackReport.meta, rounds: computedRounds },
      }
    }
    const maxOverall = ev.overallMax || 100
    const overallPct = Math.round((Number(ev.overall) / Number(maxOverall || 100)) * 100)
    const bandLabel = overallPct >= 80 ? 'Commanding' : overallPct >= 62 ? 'Prepared' : overallPct >= 45 ? 'Developing' : 'Brief Inadequate'
    return {
      ...fallbackReport,
      overall: overallPct,
      band: { label: bandLabel },
      remark: ev.summary || fallbackReport.remark,
      aggregate: { ...fallbackReport.aggregate, words: computedWords },
      dimensions: (ev.criteria || []).length
        ? ev.criteria.map((c) => {
            const cMax = c.max || 100
            const score = c.score != null ? Math.round((Number(c.score) / Number(cMax)) * 100) : 0
            return {
              key: c.key,
              label: c.label,
              score,
              comment: c.feedback || (c.deficiencies || []).join(' ') || 'Assessed from hearing record.',
            }
          })
        : fallbackReport.dimensions,
      strengths: ev.strengths?.length ? ev.strengths : fallbackReport.strengths,
      improvements: ev.improvements?.length
        ? ev.improvements
        : ev.weaknesses?.length
          ? ev.weaknesses
          : fallbackReport.improvements,
      inclination: {
        leaning: bandLabel,
        note: ev.simulationDisclaimer || fallbackReport.inclination.note,
      },
      meta: {
        ...fallbackReport.meta,
        rounds: computedRounds,
      },
    }
  }, [activeBackendSession, activeTranscript, fallbackReport])

  const downloadTranscript = () => {
    const lines = [
      `SADAR ADALAT — record of sitting`,
      `Matter: ${caseData.title}`,
      `Forum: ${caseData.forum}`,
      `Appearing for: ${side === 'petitioner' ? caseData.parties?.petitioner?.name : caseData.parties?.respondent?.name} (${side})`,
      `Oath: ${oath?.accepted ? `affirmed on the Bhagavad Gita at ${new Date(oath.on).toLocaleString('en-IN')}` : 'not recorded'}`,
      '',
      '—'.repeat(46),
      '',
      ...activeTranscript.map((t) => `[${new Date(t.at || Date.now()).toLocaleTimeString('en-IN')}] ${String(t.label || t.actor).toUpperCase()}\n${t.text}\n`),
      '—'.repeat(46),
      '',
      `Assessment: ${report.overall}/100 — ${report.band.label}`,
      ...report.dimensions.map((d) => `  ${d.label}: ${d.score}`),
    ]
    const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `sadar-adalat-transcript-${Date.now()}.txt`
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 4000)
  }

  if (!activeTranscript.length && !session.results.filter(Boolean).length && !activeBackendSession?.evaluation) {
    return (
      <>
        <StageHead n={5} kicker="Stage five" title="No sitting to assess" note="Return to the chamber and complete at least one round." />
        <button className="btn" onClick={() => dispatch({ type: 'GOTO', stage: 4 })}>
          <MarkBack className="ic" /> Back to the chamber
        </button>
      </>
    )
  }

  return (
    <>
      <StageHead
        n={5}
        kicker="Stage five"
        title="The Court rises"
        note="An assessment of the argument, not of the person. Read the weakest line first; it is the only one worth carrying into the next sitting."
      >
        <p className="lede mt-16" style={{ maxWidth: '64ch' }}>
          {report.meta.rounds} round{report.meta.rounds === 1 ? '' : 's'} ·{' '}
          {formatDuration(report.meta.durationSec)} in the chamber ·{' '}
          {report.aggregate.words} words on the record ·{' '}
          {report.meta.recordingMode === 'video' ? 'video recorded' : report.meta.recordingMode === 'audio' ? 'audio recorded' : 'transcript only'}
        </p>
      </StageHead>

      <div className="report-head">
        <div>
          <span className="eyebrow mb-8">Assessment in the matter of</span>
          <h2 style={{ fontSize: 'clamp(22px,2.4vw,30px)', lineHeight: 1.2, marginBottom: 10 }}>
            {caseData.title}
          </h2>
          <div className="row wrap gap-12">
            <span className="chip">{side === 'petitioner' ? 'Petitioner' : 'Respondent'}</span>
            <span className="chip">{caseData.forum}</span>
            <span className="chip seal">{report.band.label}</span>
          </div>
        </div>
        <div className="row gap-20">
          <Dial value={report.overall} label={`${report.band.label}  /  100`} />
        </div>
      </div>

      <blockquote className="remark mb-24">{report.remark}</blockquote>

      <div className="report-grid">
        <div>
          <div className="panel pad">
            <div className="panel-head">
              <h3>Rubric</h3>
              <span className="tiny">Weighted · grounding carries the most</span>
            </div>
            {report.dimensions.map((d) => (
              <div className="dim" key={d.key}>
                <div className="dim-top">
                  <span className="dim-name">{d.label}</span>
                  <span className="dim-score">{d.score}</span>
                </div>
                <div className="meter">
                  <i
                    className={d.score >= 72 ? '' : d.score >= 52 ? 'mid' : 'low'}
                    style={{ width: `${d.score}%` }}
                  />
                </div>
                <p className="dim-note">{d.comment}</p>
              </div>
            ))}
          </div>

          <div className="row gap-20 mt-24 wrap" style={{ alignItems: 'flex-start' }}>
            <div className="panel pad grow" style={{ minWidth: 280 }}>
              <div className="panel-head">
                <h3>Round by round</h3>
                <span className="tiny">Consistency {report.consistency}</span>
              </div>
              <table className="round-table">
                <thead>
                  <tr>
                    <th>Round</th>
                    <th>Words</th>
                    <th>Struct</th>
                    <th>Ground</th>
                    <th>Bench</th>
                    <th>Poise</th>
                  </tr>
                </thead>
                <tbody>
                  {report.perRound.map((r) => (
                    <tr key={r.n}>
                      <td>{['Framing', 'Merits', 'Relief'][r.n - 1] || `Round ${r.n}`}</td>
                      <td>{r.words}</td>
                      <td>{r.scores.structure}</td>
                      <td>{r.scores.grounding}</td>
                      <td>{r.scores.responsiveness}</td>
                      <td>{r.scores.poise}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {report.coverage.total ? (
                <div className="mt-16">
                  <span className="eyebrow">Provisions touched</span>
                  <div className="row gap-8 mt-8" style={{ alignItems: 'baseline' }}>
                    <span className="serif" style={{ fontSize: 22 }}>
                      {report.coverage.touched}/{report.coverage.total}
                    </span>
                    <span className="tiny">on the file</span>
                  </div>
                  {report.coverage.untouched.length ? (
                    <div className="chips mt-8">
                      {report.coverage.untouched.map((s, i) => (
                        <span className="chip" key={i} style={{ opacity: 0.7 }}>
                          {s}
                        </span>
                      ))}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>

            <div className="panel pad grow" style={{ minWidth: 260 }}>
              <div className="panel-head">
                <h3>The Bench's inclination</h3>
              </div>
              <div className="serif" style={{ fontSize: 17, marginBottom: 8 }}>
                {report.inclination.leaning}
              </div>
              <p className="small">{report.inclination.note}</p>

              <div className="mt-24">
                <span className="eyebrow mb-8">On the record</span>
                <div className="row wrap gap-12 mt-8">
                  <span className="tiny">{report.aggregate.authorities} authorities cited</span>
                  <span className="tiny">{report.aggregate.recordRefs} record references</span>
                  <span className="tiny">{report.aggregate.articles.length + report.aggregate.sections.length} provisions named</span>
                </div>
              </div>

              {report.aggregate.caseNames?.length ? (
                <div className="mt-16">
                  <span className="eyebrow mb-8">Authorities you used</span>
                  <ul className="list" style={{ marginTop: 8 }}>
                    {report.aggregate.caseNames.slice(0, 5).map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          </div>

          <div className="panel pad mt-24">
            <div className="panel-head">
              <h3>What to keep, what to lose</h3>
            </div>
            <div className="two-col" style={{ gap: 26, alignItems: 'start' }}>
              <div>
                <span className="eyebrow mb-8" style={{ display: 'block' }}>
                  Keep
                </span>
                <ul className="score-list up">
                  {report.strengths.map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              </div>
              <div>
                <span className="eyebrow mb-8" style={{ display: 'block' }}>
                  Lose
                </span>
                <ul className="score-list down">
                  {report.improvements.map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          <div className="panel pad mt-24">
            <div className="panel-head">
              <h3>The record, as it was taken down</h3>
              <span className="tiny">{activeTranscript.length} entries</span>
            </div>
            <div style={{ maxHeight: 340, overflowY: 'auto', paddingRight: 8 }}>
              {activeTranscript.map((t) => (
                <div key={t.id} className="t-item" style={{ marginBottom: 12 }}>
                  <div className="t-who">
                    <span className="bar" />
                    <span className="name">{t.label}</span>
                    <span className="stamp">
                      {new Date(t.at || Date.now()).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>
                  <div className="t-text" style={{ fontSize: 12.5 }}>
                    {t.text}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="panel pad mt-24">
            <div className="panel-head">
              <h3>Rehearsal plan</h3>
              <span className="tiny">Five exercises before the next sitting</span>
            </div>
            {report.drills.map((d, i) => (
              <div className="drill" key={i}>
                <span className="dn">{String(i + 1).padStart(2, '0')}</span>
                <div>
                  <h4>{d.title}</h4>
                  <p>{d.detail}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <aside>
          <div className="panel pad">
            <div className="panel-head">
              <h3>Playback</h3>
              <span className="tiny">{recording ? (recording.mode === 'video' ? 'Video' : 'Audio') : 'None'}</span>
            </div>

            {recording?.url ? (
              <div className="playback">
                {recording.mode === 'video' ? (
                  <video src={recording.url} controls playsInline />
                ) : (
                  <audio src={recording.url} controls />
                )}
                <div className="pb-meta">
                  <div>
                    <div className="k">Captured</div>
                    <div className="v">{formatDuration((recording.durationMs || 0) / 1000)}</div>
                  </div>
                  <button
                    className="btn btn-sm btn-on-ink"
                    onClick={() =>
                      downloadBlob(
                        recording.url,
                        `sadar-adalat-${caseData.id || 'session'}.${recording.mimeType?.includes('mp4') ? 'mp4' : 'webm'}`,
                      )
                    }
                  >
                    <MarkDownload className="ic" />
                    Download
                  </button>
                </div>
              </div>
            ) : (
              <div>
                <p className="small">
                  No capture was made for this sitting. The transcript is the record, and it can be
                  downloaded in full.
                </p>
                <button className="btn btn-ghost mt-16" style={{ width: '100%' }} onClick={downloadTranscript}>
                  <MarkDownload className="ic" />
                  Download transcript
                </button>
              </div>
            )}

            {recording?.url ? (
              <button className="btn-quiet mt-16" onClick={downloadTranscript}>
                Also download the transcript
              </button>
            ) : null}
          </div>

          <div className="panel pad mt-24" style={{ background: 'var(--paper-200)' }}>
            <div className="panel-head">
              <h3>Oath on record</h3>
            </div>
            {oath?.accepted ? (
              <div className="row" style={{ gap: 14, alignItems: 'center' }}>
                <div className="seal sworn">
                  On the
                  <br />
                  Gītā
                  <br />
                  sworn
                </div>
                <div>
                  <div className="serif" style={{ fontSize: 14 }}>
                    {oath.name}
                  </div>
                  <div className="tiny">
                    Affirmed {new Date(oath.on).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}
                  </div>
                </div>
              </div>
            ) : (
              <p className="small">No affirmation was recorded in this sitting.</p>
            )}
          </div>

          {sessionHistory?.length ? (
            <div className="panel pad mt-24">
              <div className="panel-head">
                <h3>Hearing history</h3>
                <span className="tiny">{sessionHistory.length} sitting(s)</span>
              </div>
              <div className="stack gap-8">
                {sessionHistory.slice(0, 6).map((s) => {
                  const isActive = activeBackendSession?.id === s.id
                  return (
                    <button
                      key={s.id}
                      type="button"
                      className="doc-row"
                      style={{
                        borderColor: isActive ? 'var(--seal)' : undefined,
                        background: isActive ? 'var(--paper-200)' : undefined,
                      }}
                      onClick={() => setSelectedPastSession(s)}
                    >
                      <span className="mono" style={{ fontSize: 10 }}>
                        {s.position || 'counsel'}
                      </span>
                      <span style={{ flex: 1, fontSize: 11.5 }}>
                        {s.status} · {s.rounds?.length || 0} turns
                      </span>
                      <span className="tiny">
                        {s.evaluation?.overall != null ? `${s.evaluation.overall}/100` : 'View'}
                      </span>
                    </button>
                  )
                })}
              </div>
            </div>
          ) : null}

          <div className="panel pad mt-24">
            <div className="panel-head">
              <h3>Next</h3>
            </div>
            <div className="stack gap-8">
              <button className="btn" onClick={() => dispatch({ type: 'RESTART_HEARING' })}>
                <MarkGavel className="ic" />
                Argue the same matter again
              </button>
              <button className="btn btn-ghost" onClick={() => dispatch({ type: 'GOTO', stage: 2 })}>
                Re-read the five briefs
              </button>
              <button className="btn btn-ghost" onClick={() => dispatch({ type: 'NEW_MATTER' })}>
                <MarkBack className="ic" />
                Take a new brief
              </button>
            </div>
            <p className="tiny mt-16">
              Arguing the other side of the same matter is the fastest way to find the hole in your
              own.
            </p>
          </div>
        </aside>
      </div>
    </>
  )
}
