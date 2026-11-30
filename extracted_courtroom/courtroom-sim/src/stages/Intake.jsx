import React, { useMemo, useState } from 'react'
import { useStore } from '../store.jsx'
import { PRESETS, CUSTOM_TEMPLATE, FICTIONAL_NOTICE } from '../data/presets.js'
import { StageHead } from '../components/Chrome.jsx'
import { MarkArrow, MarkCheck } from '../components/Marks.jsx'

const EMPTY_CUSTOM = {
  title: '',
  petitioner: '',
  respondent: '',
  forum: '',
  facts: '',
  relief: '',
  statutes: '',
  documents: '',
}

function splitLines(v) {
  return String(v || '')
    .split(/\n+/)
    .map((s) => s.replace(/^[-•*]\s*/, '').trim())
    .filter(Boolean)
}

function CaseRecord({ c, action }) {
  return (
    <>
      <div className="record-head">
        <span className="eyebrow">On the file</span>
        <div className="record-title">{c.title}</div>
        <div className="tiny mt-8">{c.forum}</div>
        {action ? <div className="mt-16">{action}</div> : null}
      </div>
      <div className="record-body">
        <div className="record-section">
          <span className="k">Parties</span>
          <div className="v">
            <div style={{ display: 'flex', gap: 8, marginBottom: 4 }}>
              <span className="numeral">P</span>
              <span>{c.parties?.petitioner?.name}</span>
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <span className="numeral">R</span>
              <span>{c.parties?.respondent?.name}</span>
            </div>
          </div>
        </div>

        {c.subject ? (
          <div className="record-section">
            <span className="k">Subject</span>
            <div className="v">{c.subject}</div>
          </div>
        ) : null}

        {c.facts?.length ? (
          <div className="record-section">
            <span className="k">Facts</span>
            <ol className="record-facts">
              {c.facts.map((f, i) => (
                <li key={i}>{f}</li>
              ))}
            </ol>
          </div>
        ) : null}

        {c.relief?.length ? (
          <div className="record-section">
            <span className="k">Relief sought</span>
            <ol className="record-facts">
              {c.relief.map((f, i) => (
                <li key={i}>{f}</li>
              ))}
            </ol>
          </div>
        ) : null}

        {c.statutes?.length ? (
          <div className="record-section">
            <span className="k">Statutes on the file</span>
            <div className="chips">
              {c.statutes.map((s, i) => (
                <span className="chip" key={i}>
                  {s}
                </span>
              ))}
            </div>
          </div>
        ) : null}

        {c.documents?.length ? (
          <div className="record-section">
            <span className="k">Documents</span>
            <div className="v">
              {c.documents.map((d, i) => (
                <div key={i} style={{ display: 'flex', gap: 10, padding: '3px 0' }}>
                  <span className="mono" style={{ color: 'var(--brass-dim)', minWidth: 30 }}>
                    {d.mark}
                  </span>
                  <span className="small" style={{ fontSize: 12 }}>
                    {d.label}
                  </span>
                </div>
              ))}
            </div>
          </div>
        ) : null}

        {c.witnesses?.length ? (
          <div className="record-section">
            <span className="k">Witnesses</span>
            <div className="v">
              {c.witnesses.map((w, i) => (
                <div key={i} style={{ padding: '3px 0' }}>
                  <span className="mono" style={{ color: 'var(--brass-dim)', marginRight: 8 }}>
                    {w.id}
                  </span>
                  {w.name}
                  <div className="tiny">{w.role}</div>
                </div>
              ))}
            </div>
          </div>
        ) : null}

        {c.authorities?.length ? (
          <div className="record-section">
            <span className="k">Authorities in the brief</span>
            <div className="v">
              {c.authorities.map((a, i) => (
                <div key={i} className="small" style={{ padding: '2px 0' }}>
                  — {a}
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </div>
    </>
  )
}

export default function Intake() {
  const { dispatch } = useStore()
  const [sel, setSel] = useState(PRESETS[0].id)
  const [custom, setCustom] = useState(EMPTY_CUSTOM)

  const selected = PRESETS.find((p) => p.id === sel)
  const isCustom = sel === 'custom'

  const customCase = useMemo(() => {
    const facts = splitLines(custom.facts)
    return {
      ...CUSTOM_TEMPLATE,
      title: custom.title.trim() || (custom.petitioner.trim() && custom.respondent.trim()
        ? `${custom.petitioner.trim()} v. ${custom.respondent.trim()}`
        : 'Custom matter'),
      subject: facts[0] ? facts[0].slice(0, 240) : 'Custom matter entered at intake.',
      forum: custom.forum.trim() || 'Forum as entered at intake',
      jurisdiction: custom.forum.trim() || 'Jurisdiction as entered at intake',
      bench: 'Hon\u2019ble Bench',
      parties: {
        petitioner: { name: custom.petitioner.trim() || 'Petitioner', role: '' },
        respondent: { name: custom.respondent.trim() || 'Respondent', role: '' },
      },
      facts,
      relief: splitLines(custom.relief),
      statutes: splitLines(custom.statutes),
      documents: splitLines(custom.documents).map((label, i) => ({ mark: `D-${i + 1}`, label })),
      authorities: [],
      witnesses: [],
    }
  }, [custom])

  const customValid = custom.facts.trim().length >= 40

  const takeBrief = () => {
    if (isCustom) {
      if (!customValid) return
      dispatch({ type: 'SET_CASE', caseData: customCase, caseKind: 'custom' })
    } else if (selected) {
      dispatch({ type: 'SET_CASE', caseData: selected, caseKind: 'preset' })
    }
  }

  return (
    <>
      <StageHead
        n={1}
        kicker="Stage one"
        title="What is on the file?"
        note="Choose a matter from the docket or set out your own. Everything downstream — the agents, the Bench, the witness — reads only what you put on the record here."
      >
        <p className="lede mt-16" style={{ maxWidth: '62ch' }}>
          Three matters are drawn from the ordinary business of Indian courts: a writ against a
          restraint on publication, an interim application against a bank guarantee, and a title
          suit with an injunction application.
        </p>
      </StageHead>

      <div className="intake-grid">
        <div>
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: 12 }}>
            <span className="eyebrow">The docket</span>
            <span className="tiny">{PRESETS.length} matters · 1 custom</span>
          </div>

          <div className="preset-list">
            {PRESETS.map((p, i) => (
              <button
                key={p.id}
                className={`preset${sel === p.id ? ' active' : ''}`}
                onClick={() => setSel(p.id)}
              >
                <span className="preset-num">{String(i + 1).padStart(2, '0')}</span>
                <span className="preset-main">
                  <span className="preset-tag">{p.tag}</span>
                  <span className="preset-label">{p.label}</span>
                  <span className="preset-blurb">{p.blurb}</span>
                  <span className="preset-meta">
                    <span>{p.forum}</span>
                    <span>{p.statutes.length} provisions</span>
                    <span>{p.witnesses.length} witnesses</span>
                  </span>
                </span>
                {sel === p.id ? (
                  <MarkCheck className="preset-mark" />
                ) : (
                  <MarkArrow className="preset-mark" />
                )}
              </button>
            ))}

            <button
              className={`preset${isCustom ? ' active' : ''}`}
              onClick={() => setSel('custom')}
            >
              <span className="preset-num">04</span>
              <span className="preset-main">
                <span className="preset-tag">Custom</span>
                <span className="preset-label">Set out your own matter</span>
                <span className="preset-blurb">
                  Enter the facts, the forum, the relief and the provisions. The five agents will
                  build their analysis from nothing but your record.
                </span>
              </span>
              {isCustom ? <MarkCheck className="preset-mark" /> : <MarkArrow className="preset-mark" />}
            </button>
          </div>

          <p className="tiny mt-16" style={{ maxWidth: '70ch' }}>
            {FICTIONAL_NOTICE}
          </p>
        </div>

        <aside className="record">
          {isCustom ? (
            <div className="panel pad">
              <div className="panel-head">
                <h3>New matter</h3>
                <span className="tiny">{customValid ? 'Ready' : 'Facts required'}</span>
              </div>
              <div className="form-grid">
                <div className="two-col">
                  <div className="field">
                    <label htmlFor="p-name">Petitioner / plaintiff</label>
                    <input
                      id="p-name"
                      className="input"
                      placeholder="e.g. Asha Verma"
                      value={custom.petitioner}
                      onChange={(e) => setCustom({ ...custom, petitioner: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="r-name">Respondent / defendant</label>
                    <input
                      id="r-name"
                      className="input"
                      placeholder="e.g. Union of India"
                      value={custom.respondent}
                      onChange={(e) => setCustom({ ...custom, respondent: e.target.value })}
                    />
                  </div>
                </div>

                <div className="field">
                  <label htmlFor="forum">Court &amp; jurisdiction</label>
                  <input
                    id="forum"
                    className="input"
                    placeholder="e.g. High Court of Delhi — Article 226"
                    value={custom.forum}
                    onChange={(e) => setCustom({ ...custom, forum: e.target.value })}
                  />
                </div>

                <div className="field">
                  <label htmlFor="facts">Facts of the matter</label>
                  <textarea
                    id="facts"
                    className="textarea"
                    style={{ minHeight: 140 }}
                    placeholder="One fact per line. Give dates, documents and the act complained of."
                    value={custom.facts}
                    onChange={(e) => setCustom({ ...custom, facts: e.target.value })}
                  />
                  <span className="hint">
                    {custom.facts.trim().length} characters · the agents read this line by line
                  </span>
                </div>

                <div className="field">
                  <label htmlFor="relief">Relief sought</label>
                  <textarea
                    id="relief"
                    className="textarea"
                    placeholder="One prayer per line."
                    value={custom.relief}
                    onChange={(e) => setCustom({ ...custom, relief: e.target.value })}
                  />
                </div>

                <div className="field">
                  <label htmlFor="statutes">Statutes &amp; provisions</label>
                  <textarea
                    id="statutes"
                    className="textarea"
                    placeholder="One provision per line, e.g. Constitution of India — Art. 21"
                    value={custom.statutes}
                    onChange={(e) => setCustom({ ...custom, statutes: e.target.value })}
                  />
                </div>

                <div className="field">
                  <label htmlFor="documents">Documents on record</label>
                  <textarea
                    id="documents"
                    className="textarea"
                    style={{ minHeight: 70 }}
                    placeholder="One document per line."
                    value={custom.documents}
                    onChange={(e) => setCustom({ ...custom, documents: e.target.value })}
                  />
                </div>
              </div>

              <button className="btn mt-24" style={{ width: '100%' }} onClick={takeBrief} disabled={!customValid}>
                Take the brief
                <MarkArrow className="ic" />
              </button>
            </div>
          ) : (
            <CaseRecord
              c={selected}
              action={
                <button className="btn" style={{ width: '100%' }} onClick={takeBrief}>
                  Take the brief
                  <MarkArrow className="ic" />
                </button>
              }
            />
          )}
        </aside>
      </div>
    </>
  )
}
