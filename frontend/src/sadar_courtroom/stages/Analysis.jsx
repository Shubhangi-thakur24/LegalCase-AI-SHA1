import React, { useEffect, useMemo, useRef, useState } from 'react'
import { useStore } from '../store.jsx'
import { buildAnalysis } from '../engine/agents.js'
import { documentsApi } from '@/api/documents'
import { courtroomApi } from '@/api/courtroom'
import { StageHead } from '../components/Chrome.jsx'
import { AGENT_MARKS, MarkArrow } from '../components/Marks.jsx'

function Block({ b }) {
  if (b.kind === 'text')
    return (
      <div className="block">
        <span className="block-label">{b.label}</span>
        <p className="small" style={{ fontSize: 13, color: 'var(--ink-800)' }}>
          {b.text}
        </p>
      </div>
    )

  if (b.kind === 'pairs')
    return (
      <div className="block">
        <span className="block-label">{b.label}</span>
        <div className="pairs">
          {b.items.map((it, i) => (
            <div className="pair" key={i}>
              <h4>{it.h}</h4>
              <p>{it.t}</p>
            </div>
          ))}
        </div>
      </div>
    )

  if (b.kind === 'quotes')
    return (
      <div className="block">
        <span className="block-label">{b.label}</span>
        <div>
          {b.items.map((q, i) => (
            <div className="quote-item" key={i}>
              {q}
            </div>
          ))}
        </div>
      </div>
    )

  if (b.kind === 'timeline')
    return (
      <div className="block">
        <span className="block-label">{b.label}</span>
        <div className="timeline">
          {b.items.map((it, i) => (
            <div className="tl-item" key={i}>
              <span className="tl-n">{String(it.n).padStart(2, '0')}</span>
              <span>{it.text}</span>
            </div>
          ))}
        </div>
      </div>
    )

  if (b.kind === 'panel')
    return (
      <div className="block">
        <span className="block-label">{b.label}</span>
        {b.items.map((it, i) => (
          <div className="panel-item" key={i}>
            <div className="who">{it.name}</div>
            <div className="what">{it.role}</div>
          </div>
        ))}
      </div>
    )

  return (
    <div className="block">
      <span className="block-label">{b.label}</span>
      <ul className={`list${b.tone === 'risk' ? ' risk' : ''}`}>
        {b.items.map((it, i) => (
          <li key={i}>{it}</li>
        ))}
      </ul>
    </div>
  )
}

export default function Analysis() {
  const { state, dispatch } = useStore()
  const { caseId, caseData, analysis } = state
  const cached = useRef(!!analysis)

  useEffect(() => {
    if (!caseId) return
    let active = true
    documentsApi
      .list(caseId)
      .then((docs) => {
        if (!active || !docs?.length) return
        const mappedDocs = docs.map((d, i) => ({
          id: d.id,
          documentId: d.id,
          mark: `Exh. ${i + 1}`,
          label: d.name || d.filename || d.title || `Document ${i + 1}`,
          category: d.type || d.category || d.documentType || 'Record',
          status: d.status || d.processingStatus || 'uploaded',
          pageCount: d.pages || d.pageCount || null,
          summary: d.summary || d.excerpt || '',
        }))
        dispatch({ type: 'SET_DOCUMENTS', documents: mappedDocs })
      })
      .catch(() => {})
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

  const result = useMemo(() => buildAnalysis(caseData), [caseData])
  const totalLatency = Math.max(...result.agents.map((a) => a.latency)) + 260

  const [elapsed, setElapsed] = useState(cached.current ? totalLatency : 0)

  useEffect(() => {
    if (cached.current) return
    const started = performance.now()
    const id = setInterval(() => {
      setElapsed(performance.now() - started)
    }, 90)
    return () => clearInterval(id)
  }, [])

  const done = elapsed >= totalLatency

  useEffect(() => {
    if (done && !analysis) {
      const t = setTimeout(() => dispatch({ type: 'SET_ANALYSIS', analysis: result }), 180)
      return () => clearTimeout(t)
    }
  }, [done, analysis, dispatch, result])

  const progress = (a) => Math.min(1, elapsed / a.latency)

  return (
    <>
      <StageHead
        n={2}
        kicker="Stage two"
        title="Five readings of the same record"
        note="Each agent reasons from its own institutional position. The petitioner's counsel and the respondent's counsel are given the same facts and asked to reach opposite conclusions — which is the only honest way to prepare."
      >
        <div className="analysis-bar">
          <div className="run-state">
            <span className={`dot ${done ? '' : 'live'}`} />
            {done ? 'All five briefs filed' : `Reading the record · ${Math.min(5, Math.ceil((elapsed / totalLatency) * 5))} of 5`}
          </div>
          <span className="tiny">{result.proceeding.label}</span>
          <span className="tiny" style={{ marginLeft: 'auto' }}>
            {result.lenses.length} lenses engaged on this record
          </span>
        </div>
        <div className="lens-strip">
          {result.lenses.map((l) => (
            <span className="lens-tag" key={l.id}>
              {l.label}
              <span className="n">{l.hits}</span>
            </span>
          ))}
        </div>
      </StageHead>

      <div className="agent-grid">
        {result.agents.map((a, i) => {
          const p = progress(a)
          const running = p < 1
          const Mark = AGENT_MARKS[a.id]
          return (
            <div className="agent" key={a.id} style={{ animationDelay: `${i * 70}ms` }}>
              <div className="agent-head">
                <div className="agent-glyph">
                  <Mark style={{ width: 18, height: 18 }} />
                </div>
                <div>
                  <div className="agent-name">{a.name}</div>
                  <div className="agent-role">{a.stance}</div>
                </div>
                <div className={`agent-status${running ? ' running' : ''}`}>
                  {running ? `${Math.round(p * 100)}%` : 'Filed'}
                </div>
              </div>

              <div className="agent-body">
                {running ? (
                  <div>
                    <div className="skeleton" style={{ width: '92%' }} />
                    <div className="skeleton" style={{ width: '78%' }} />
                    <div className="skeleton" style={{ width: '86%' }} />
                    <div className="skeleton" style={{ width: '54%' }} />
                  </div>
                ) : (
                  <>
                    <p className="agent-headline">{a.headline}</p>
                    {a.blocks.map((b) => (
                      <Block key={b.key} b={b} />
                    ))}
                    {a.meta?.lenses?.length ? (
                      <div className="block">
                        <span className="block-label">Lenses relied on</span>
                        <div className="lens-strip">
                          {a.meta.lenses.map((l) => (
                            <span className="lens-tag" key={l}>
                              {l}
                            </span>
                          ))}
                        </div>
                      </div>
                    ) : null}
                  </>
                )}
              </div>
              <div className="agent-progress" style={{ width: `${p * 100}%` }} />
            </div>
          )
        })}
      </div>

      <div className="stage-actions">
        <button className="btn-quiet" onClick={() => dispatch({ type: 'GOTO', stage: 1 })}>
          ← Amend the record
        </button>
        <button
          className="btn"
          disabled={!done}
          onClick={() => dispatch({ type: 'GOTO', stage: 3 })}
        >
          Choose your side
          <MarkArrow className="ic" />
        </button>
      </div>
    </>
  )
}
