import React, { useState } from 'react'
import { useStore } from '../store.jsx'
import { researchApi } from '@/api/research'
import { resolveLegalDocumentUrl } from '@/api/library'
import { IntegratedLegalReaderModal } from '@/components/research/IntegratedLegalReaderModal'
import { MarkArrow, MarkBook } from './Marks.jsx'

function stripHtmlTags(text) {
  return String(text || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
}

export default function ChambersResearchDrawer() {
  const { state, dispatch } = useStore()
  const { caseId, chambersOpen, chambersNotes, attachedReferences } = state

  const [query, setQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [results, setResults] = useState([])
  const [answer, setAnswer] = useState('')
  const [error, setError] = useState('')
  const [readerDocId, setReaderDocId] = useState(null)

  if (!chambersOpen) return null

  const runSearch = async (e) => {
    e?.preventDefault()
    const q = query.trim()
    if (!q || searching) return
    setSearching(true)
    setError('')
    try {
      const live = await researchApi.searchLive(q, caseId || undefined)
      setResults(live?.results || [])
      setAnswer(stripHtmlTags(live?.answer || ''))
      if ((!live?.results || !live.results.length) && caseId) {
        const res = await researchApi.researchCase(caseId, { query: q })
        setAnswer(stripHtmlTags(res?.answer || ''))
        setResults(
          (res?.sources || []).map((s) => ({
            id: s.id,
            title: s.title || s.label,
            source: s.kind,
            url: s.url,
            excerpt: stripHtmlTags(s.excerpt || ''),
            sourceKind: 'case_research',
          })),
        )
      }
    } catch (err) {
      setError(err?.message || 'Chambers research unavailable right now.')
    } finally {
      setSearching(false)
    }
  }

  const openDocument = async (item) => {
    setError('')
    try {
      if (item.docId) {
        setReaderDocId(item.docId)
        return
      }
      const targetUrl = item.url || item.sourceUrl
      if (targetUrl) {
        const resolved = await resolveLegalDocumentUrl(targetUrl, item.title)
        if (resolved?.doc_id) {
          setReaderDocId(resolved.doc_id)
          return
        }
      }
      setError('Original full text document ID could not be resolved for this result.')
    } catch (err) {
      setError(err?.message || 'Unable to open legal document.')
    }
  }

  const attachToRecord = (item) => {
    const id = String(item.docId || item.id || item.url || item.title)
    dispatch({
      type: 'ATTACH_REFERENCE',
      ref: {
        id,
        label: item.title || item.citation || 'Legal Authority',
        kind: item.sourceClassification || item.sourceKind || 'authority',
        documentId: item.docId || undefined,
        citation: item.citation || item.court || undefined,
        url: item.url || item.sourceUrl || undefined,
        retrievalMethod: 'chambers_research',
        status: item.verificationStatus || 'verified',
        supportStatus: 'attached',
      },
    })
  }

  return (
    <>
      <aside className="chambers-drawer" aria-label="Chambers Research Drawer">
        <div className="side-head">
          <div>
            <span className="eyebrow">Private Chambers · AI-Safe</span>
            <h3 style={{ marginTop: 2 }}>Chambers Research</h3>
          </div>
          <button
            className="btn-quiet"
            type="button"
            onClick={() => dispatch({ type: 'TOGGLE_CHAMBERS', open: false })}
          >
            Close ✕
          </button>
        </div>

        <div className="case-scroll">
          <form onSubmit={runSearch} className="row gap-8">
            <input
              className="input"
              placeholder="Search statutes, SC/HC judgments (e.g. Section 138 NI Act)…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button className="btn btn-sm" type="submit" disabled={searching || !query.trim()}>
              {searching ? '…' : 'Find'}
              <MarkArrow className="ic" />
            </button>
          </form>

          {error ? (
            <div className="notice mt-8">
              <span>!</span>
              <span>{error}</span>
            </div>
          ) : null}

          {answer ? (
            <div className="panel pad mt-16" style={{ padding: 10 }}>
              <span className="eyebrow">Briefing note</span>
              <p className="small mt-8">{answer}</p>
            </div>
          ) : null}

          <div className="mt-16">
            <span className="eyebrow" style={{ display: 'block', marginBottom: 6 }}>
              Retrieved Authorities ({results.length})
            </span>
            {results.length === 0 ? (
              <p className="tiny">
                Search Indian Kanoon, India Code, Supreme Court / High Court records without
                interrupting active court audio.
              </p>
            ) : (
              results.map((item, idx) => {
                const refId = String(item.docId || item.id || item.url || item.title)
                const alreadyAttached = attachedReferences.some((r) => r.id === refId)
                const cls = item.sourceClassification || item.sourceKind || ''
                return (
                  <div
                    key={refId || idx}
                    className="panel pad mb-8"
                    style={{ padding: 10, background: 'rgba(255,255,255,0.55)' }}
                  >
                    <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
                      <strong className="serif" style={{ fontSize: 13 }}>
                        {item.title}
                      </strong>
                      {cls ? <span className="badge-mini">{cls.replace(/_/g, ' ')}</span> : null}
                    </div>
                    {item.court || item.citation ? (
                      <div className="tiny mt-4">
                        {[item.court, item.citation].filter(Boolean).join(' · ')}
                      </div>
                    ) : null}
                    {item.excerpt ? (
                      <p className="small mt-8" style={{ fontSize: 12 }}>
                        {stripHtmlTags(item.excerpt).slice(0, 240)}
                      </p>
                    ) : null}
                    <div className="row gap-8 mt-8 wrap">
                      {(item.docId || item.url || item.sourceUrl) ? (
                        <button
                          className="icon-btn"
                          type="button"
                          onClick={() => openDocument(item)}
                        >
                          <MarkBook />
                          Read document
                        </button>
                      ) : null}
                      <button
                        className={`icon-btn${alreadyAttached ? ' on' : ''}`}
                        type="button"
                        onClick={() => attachToRecord(item)}
                      >
                        {alreadyAttached ? 'Attached ✓' : '+ Attach to submission'}
                      </button>
                    </div>
                  </div>
                )
              })
            )}
          </div>

          <div className="mt-16">
            <span className="eyebrow" style={{ display: 'block', marginBottom: 4 }}>
              Private counsel notes (not shared with Bench)
            </span>
            <textarea
              className="textarea"
              style={{ minHeight: 86, fontSize: 12.5 }}
              placeholder="Jot points for your next submission…"
              value={chambersNotes}
              onChange={(e) => dispatch({ type: 'SET_CHAMBERS_NOTES', notes: e.target.value })}
            />
          </div>
        </div>
      </aside>

      {readerDocId ? (
        <IntegratedLegalReaderModal
          docId={readerDocId}
          activeCaseId={caseId}
          onClose={() => setReaderDocId(null)}
        />
      ) : null}
    </>
  )
}
