import React from 'react'
import { STAGES, useStore } from '../store.jsx'
import { ScalesMark } from './Marks.jsx'

export function AppBar() {
  const { state, dispatch } = useStore()
  const { stage, caseData, side, analysis, session, config } = state

  const reachable = (n) => {
    if (n === 1) return true
    if (n === 2) return !!caseData
    if (n === 3) return !!analysis
    if (n === 4) return !!analysis && !!side
    if (n === 5) return session.results.filter(Boolean).length >= 1
    return false
  }

  return (
    <header className="appbar">
      <div className="brand">
        <ScalesMark className="brand-mark" />
        <div className="brand-text">
          <div className="brand-name">Sadar Adalat</div>
          <div className="brand-sub">Chamber of Argument</div>
        </div>
      </div>

      <nav className="rail" aria-label="Stages">
        {STAGES.map((s) => {
          const done = stage > s.n && reachable(s.n)
          const active = stage === s.n
          return (
            <button
              key={s.key}
              className={`rail-step${active ? ' active' : ''}${done ? ' done' : ''}`}
              onClick={() => reachable(s.n) && dispatch({ type: 'GOTO', stage: s.n })}
              disabled={!reachable(s.n)}
              aria-current={active ? 'step' : undefined}
              title={s.label}
            >
              <span className="rail-num">{s.n}</span>
              <span className="rail-label">{s.label}</span>
            </button>
          )
        })}
      </nav>

      <div className="appbar-meta">
        <div className="meta-chip">
          <span className="k">Matter</span>
          <span className="v">{caseData ? caseData.title : stage === 1 ? 'Prepared brief preview' : 'Not yet on the file'}</span>
        </div>
        <div className="meta-chip">
          <span className="k">Appearing for</span>
          <span className="v">
            {side === 'petitioner' ? 'Petitioner' : side === 'respondent' ? 'Respondent' : '—'}
          </span>
        </div>
        {stage === 4 ? (
          <div className="meta-chip">
            <span className="k">Round</span>
            <span className="v">
              {Math.min(session.roundIndex, config.rounds)} of {config.rounds}
            </span>
          </div>
        ) : null}
      </div>
    </header>
  )
}

export function StageHead({ n, kicker, title, note, children }) {
  return (
    <div className="stage-head">
      <div>
        <div className="idx">
          <span className="n">{String(n).padStart(2, '0')}</span>
          <span className="t">{kicker}</span>
        </div>
        <h1>{title}</h1>
        {children}
      </div>
      {note ? <div className="side-note">{note}</div> : null}
    </div>
  )
}

export function Footer() {
  return (
    <footer className="footer">
      <div className="l">
        <ScalesMark style={{ width: 14, height: 14, opacity: 0.5 }} />
        <span>Sadar Adalat · a rehearsal chamber for Indian court craft</span>
      </div>
      <div className="l">
        <span>Illustrative matters. Fictional parties. Not legal advice.</span>
        <span style={{ opacity: 0.5 }}>·</span>
        <span>v1.0</span>
      </div>
    </footer>
  )
}
