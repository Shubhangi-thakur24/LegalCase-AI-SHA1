import React, { useEffect, useMemo, useState } from 'react'
import { LoaderCircle } from 'lucide-react'
import { useStore } from '../store.jsx'
import { PRESETS, CUSTOM_TEMPLATE, FICTIONAL_NOTICE } from '../data/presets.js'
import { casesApi } from '@/api/cases'
import { documentsApi } from '@/api/documents'
import { courtroomApi } from '@/api/courtroom'
import { StageHead } from '../components/Chrome.jsx'
import { MarkArrow, MarkCheck } from '../components/Marks.jsx'
import {
  buildCreateCasePayload,
  mapBackendCaseToSadar,
  splitLines,
} from '../lib/caseAdapter.js'

const EMPTY_CUSTOM = {
  title: '',
  caseNumber: '',
  petitioner: '',
  respondent: '',
  forum: '',
  facts: '',
  relief: '',
  statutes: '',
  documents: '',
}

function CaseRecord({ c, action, errorMsg }) {
  if (!c) return null
  return (
    <>
      <div className="record-head">
        <span className="eyebrow">
          On the file{c.caseNumber ? ` · ${c.caseNumber}` : ''}
        </span>
        <div className="record-title">{c.title}</div>
        <div className="tiny mt-8">{c.forum}</div>
        {errorMsg ? (
          <div className="notice mt-16" style={{ fontSize: 12 }}>
            <span>!</span>
            <span>{errorMsg}</span>
          </div>
        ) : null}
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
            <span className="k">Statutes &amp; issues on the file</span>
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
            <span className="k">Documents &amp; Exhibits</span>
            <div className="v">
              {c.documents.map((d, i) => (
                <div key={d.id || i} style={{ display: 'flex', gap: 10, padding: '3px 0' }}>
                  <span className="mono" style={{ color: 'var(--brass-dim)', minWidth: 38 }}>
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
  const { state, dispatch } = useStore()
  const [sel, setSel] = useState(state.caseId ? `case:${state.caseId}` : PRESETS[0].id)
  const [custom, setCustom] = useState(EMPTY_CUSTOM)
  const [files, setFiles] = useState([])
  const [existingCases, setExistingCases] = useState([])
  const [loadingCases, setLoadingCases] = useState(true)
  const [loadedCaseDetail, setLoadedCaseDetail] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')

  useEffect(() => {
    let active = true
    casesApi
      .listAll()
      .then((list) => {
        if (!active) return
        setExistingCases(Array.isArray(list) ? list : [])
      })
      .catch(() => {
        if (active) setExistingCases([])
      })
      .finally(() => {
        if (active) setLoadingCases(false)
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!sel.startsWith('case:')) {
      setLoadedCaseDetail(null)
      return
    }
    const id = sel.slice(5)
    let active = true
    Promise.all([
      casesApi.get(id).catch(() => existingCases.find((x) => x.id === id) || null),
      documentsApi.list(id).catch(() => []),
      courtroomApi.listSessions(id).catch(() => []),
    ]).then(([detail, docs, sessions]) => {
      if (!active || !detail) return
      setLoadedCaseDetail({
        mapped: mapBackendCaseToSadar(detail, docs),
        sessions,
      })
    })
    return () => {
      active = false
    }
  }, [sel, existingCases])

  const selectedPreset = PRESETS.find((p) => p.id === sel)
  const isCustom = sel === 'custom'
  const isBackendCase = sel.startsWith('case:')

  const customCase = useMemo(() => {
    const facts = splitLines(custom.facts)
    return {
      ...CUSTOM_TEMPLATE,
      caseNumber: custom.caseNumber.trim() || null,
      title:
        custom.title.trim() ||
        (custom.petitioner.trim() && custom.respondent.trim()
          ? `${custom.petitioner.trim()} v. ${custom.respondent.trim()}`
          : 'Custom matter'),
      subject: facts[0] ? facts[0].slice(0, 240) : 'Custom matter entered at intake.',
      forum: custom.forum.trim() || 'High Court — Original Jurisdiction',
      jurisdiction: custom.forum.trim() || 'Indian Court',
      bench: "Hon'ble Bench",
      parties: {
        petitioner: { name: custom.petitioner.trim() || 'Petitioner', role: 'Petitioner' },
        respondent: { name: custom.respondent.trim() || 'Respondent', role: 'Respondent' },
      },
      facts,
      relief: splitLines(custom.relief),
      statutes: splitLines(custom.statutes),
      issues: splitLines(custom.statutes),
      documents: [
        ...splitLines(custom.documents).map((label, i) => ({ mark: `D-${i + 1}`, label })),
        ...files.map((f, i) => ({ mark: `F-${i + 1}`, label: f.name })),
      ],
      authorities: [],
      witnesses: [],
    }
  }, [custom, files])

  const customValid = custom.facts.trim().length >= 25 && (custom.title.trim() || custom.petitioner.trim())

  const takeBrief = async () => {
    setErrorMsg('')
    if (isBackendCase && loadedCaseDetail?.mapped) {
      dispatch({ type: 'SET_SESSION_HISTORY', sessions: loadedCaseDetail.sessions || [] })
      dispatch({
        type: 'SET_CASE',
        caseId: loadedCaseDetail.mapped.caseId,
        caseData: loadedCaseDetail.mapped,
        caseKind: 'backend',
        documents: loadedCaseDetail.mapped.documents,
      })
      return
    }

    const baseCase = isCustom ? customCase : selectedPreset
    if (!baseCase) return
    if (isCustom && !customValid) return

    setSubmitting(true)
    try {
      const payload = buildCreateCasePayload(baseCase)
      if (custom.caseNumber.trim() && isCustom) payload.caseNumber = custom.caseNumber.trim()
      const created = await casesApi.create(payload)
      const uploadedDocs = []
      if (isCustom && files.length) {
        for (const f of files) {
          try {
            const doc = await documentsApi.upload(created.id, f)
            uploadedDocs.push(doc)
          } catch {
            /* preserve remaining uploads */
          }
        }
      }
      const mapped = mapBackendCaseToSadar(created, uploadedDocs)
      const finalCase = {
        ...baseCase,
        ...mapped,
        witnesses: baseCase.witnesses || [],
        authorities: baseCase.authorities || [],
        statutes: baseCase.statutes?.length ? baseCase.statutes : mapped.statutes,
        documents: mapped.documents?.length ? mapped.documents : baseCase.documents,
      }
      dispatch({
        type: 'SET_CASE',
        caseId: created.id,
        caseData: finalCase,
        caseKind: isCustom ? 'custom' : 'preset',
        documents: finalCase.documents,
      })
    } catch (err) {
      setErrorMsg(
        err?.message
          ? `Saved locally for rehearsal (${err.message}).`
          : 'Backend case sync unavailable — continuing with local chamber record.',
      )
      dispatch({
        type: 'SET_CASE',
        caseId: null,
        caseData: baseCase,
        caseKind: isCustom ? 'custom' : 'preset',
        documents: baseCase.documents || [],
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <StageHead
        n={1}
        kicker="Stage one"
        title="What is on the file?"
        note="Select an existing LegalCase matter, pick a prepared chamber brief, or file a new matter with supporting documents."
      >
        <p className="lede mt-16" style={{ maxWidth: '64ch' }}>
          Your uploaded documents, pleadings, and statutory provisions remain accessible in the left
          chamber panel throughout the hearing.
        </p>
      </StageHead>

      <div className="intake-grid">
        <div>
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: 12 }}>
            <span className="eyebrow">
              Case files &amp; prepared briefs
              {existingCases.length ? ` · ${existingCases.length} case files` : ''}
            </span>
            <span className="tiny">
              {loadingCases ? <span className="inline-flex items-center gap-1.5"><LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden />Loading case files…</span> : `${existingCases.length} active · ${PRESETS.length} briefs · 1 custom`}
            </span>
          </div>

          <div className="preset-list">
            {existingCases.slice(0, 6).map((c, i) => {
              const key = `case:${c.id}`
              return (
                <button
                  key={c.id}
                  className={`preset${sel === key ? ' active' : ''}`}
                  onClick={() => setSel(key)}
                >
                  <span className="preset-num">C{i + 1}</span>
                  <span className="preset-main">
                    <span className="preset-tag">
                      {c.caseNumber ? `${c.caseNumber} · ` : ''}
                      {c.caseType || 'Case File'}
                    </span>
                    <span className="preset-label">{c.title}</span>
                    <span className="preset-blurb">
                      {c.description || 'Existing matter from your LegalCase workspace.'}
                    </span>
                    <span className="preset-meta">
                      <span>{c.court || 'Court on record'}</span>
                      <span>{c.documentCount ?? 0} documents</span>
                      <span>{c.status || 'Active'}</span>
                    </span>
                  </span>
                  {sel === key ? (
                    <MarkCheck className="preset-mark" />
                  ) : (
                    <MarkArrow className="preset-mark" />
                  )}
                </button>
              )
            })}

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
              <span className="preset-num">+</span>
              <span className="preset-main">
                <span className="preset-tag">Manual Intake</span>
                <span className="preset-label">Create a new courtroom matter</span>
                <span className="preset-blurb">
                  Enter parties, case number, facts, provisions, and upload case documents into the
                  live courtroom record.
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
                <span className="tiny">{customValid ? 'Ready' : 'Title & facts required'}</span>
              </div>
              <div className="form-grid">
                <div className="two-col">
                  <div className="field">
                    <label htmlFor="c-title">Case title</label>
                    <input
                      id="c-title"
                      className="input"
                      placeholder="e.g. Sharma Exports v. Metro Bank"
                      value={custom.title}
                      onChange={(e) => setCustom({ ...custom, title: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="c-num">Case number (optional)</label>
                    <input
                      id="c-num"
                      className="input"
                      placeholder="e.g. W.P.(C) 4120/2025"
                      value={custom.caseNumber}
                      onChange={(e) => setCustom({ ...custom, caseNumber: e.target.value })}
                    />
                  </div>
                </div>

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
                  <label htmlFor="facts">Facts &amp; narrative</label>
                  <textarea
                    id="facts"
                    className="textarea"
                    style={{ minHeight: 120 }}
                    placeholder="One fact per line. Give dates, notices, orders, and events."
                    value={custom.facts}
                    onChange={(e) => setCustom({ ...custom, facts: e.target.value })}
                  />
                  <span className="hint">{custom.facts.trim().length} characters</span>
                </div>

                <div className="field">
                  <label htmlFor="statutes">Statutes, issues &amp; provisions</label>
                  <textarea
                    id="statutes"
                    className="textarea"
                    placeholder="One provision per line, e.g. Negotiable Instruments Act — Section 138"
                    value={custom.statutes}
                    onChange={(e) => setCustom({ ...custom, statutes: e.target.value })}
                  />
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
                  <label htmlFor="case-files">Upload case documents (PDF / TXT / DOCX)</label>
                  <input
                    id="case-files"
                    type="file"
                    multiple
                    accept=".pdf,.txt,.md,.doc,.docx"
                    className="input"
                    onChange={(e) => setFiles(Array.from(e.target.files || []))}
                  />
                  {files.length ? (
                    <span className="hint">{files.length} file(s) queued for case workspace</span>
                  ) : null}
                </div>
              </div>

              <button
                className="btn mt-24"
                style={{ width: '100%' }}
                onClick={takeBrief}
                disabled={!customValid || submitting}
                aria-busy={submitting || undefined}
                data-loop-loader={submitting ? 'true' : undefined}
              >
                {submitting ? 'Filing matter…' : 'Take the brief'}
                <MarkArrow className="ic" />
              </button>
            </div>
          ) : (
            <CaseRecord
              c={isBackendCase ? loadedCaseDetail?.mapped : selectedPreset}
              errorMsg={errorMsg}
              action={
                <button
                  className="btn"
                  style={{ width: '100%' }}
                  onClick={takeBrief}
                  disabled={submitting || (isBackendCase && !loadedCaseDetail?.mapped)}
                  aria-busy={submitting || undefined}
                  data-loop-loader={submitting ? 'true' : undefined}
                >
                  {submitting ? 'Preparing chamber record…' : 'Take the brief'}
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
