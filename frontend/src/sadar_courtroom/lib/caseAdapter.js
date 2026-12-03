// Normalizes LegalCase backend cases/documents into Sadar Adalat matter records
// and provides lightweight Indian language / audio-blob helpers.

import { CUSTOM_TEMPLATE } from '../data/presets.js'

const DEVANAGARI_RE = /[\u0900-\u097F]/
const LATIN_RE = /[A-Za-z]/
const HINGLISH_HINT_RE =
  /\b(dhara|nyayalaya|adalat|mahoday|huzoor|my lord|vakil|mukadma|gawah|saboot|arzi|yachika|prativadi|vadi|zamanat|faisla|adesh|kanoon|ka|ki|ke|hai|hain|nahi|kya|kyunki|par|aur|mein|se|ko|kripya)\b/i

export function detectIndianScript(text) {
  const s = String(text || '').trim()
  if (!s) return 'unknown'
  const hasDeva = DEVANAGARI_RE.test(s)
  const hasLat = LATIN_RE.test(s)
  if (hasDeva && hasLat) return 'mixed'
  if (hasDeva) return 'hi'
  if (hasLat && HINGLISH_HINT_RE.test(s)) return 'mixed'
  if (hasLat) return 'en'
  return 'unknown'
}

export function splitLines(v) {
  return String(v || '')
    .split(/\n+/)
    .map((s) => s.replace(/^[-•*\d.)]+\s*/, '').trim())
    .filter(Boolean)
}

export function mapBackendCaseToSadar(c, docs = []) {
  const parties = Array.isArray(c?.parties) ? c.parties : []
  const rawPartiesText =
    typeof c?.partiesText === 'string'
      ? c.partiesText
      : typeof c?.parties === 'string'
        ? c.parties
        : ''
  const parsedLines = splitLines(rawPartiesText)
  const petFromText = parsedLines.find((l) => /pet|plain|app/i.test(l))?.replace(/^[^:]+:\s*/, '') || parsedLines[0]
  const resFromText = parsedLines.find((l) => /resp|def|state|opp/i.test(l))?.replace(/^[^:]+:\s*/, '') || parsedLines[1]

  const pet =
    parties.find((p) => /pet|plain|app|complain/i.test(p?.role || '')) || parties[0] || { name: petFromText }
  const res =
    parties.find((p) => /resp|def|accused|state|opposite/i.test(p?.role || '')) || parties[1] || { name: resFromText }

  const factsText = c?.facts || c?.description || ''
  const facts = splitLines(factsText)
  const issues = splitLines(c?.legalIssues || c?.legal_issues || '')
  const mappedDocs = (docs || []).map((d, i) => ({
    id: d.id,
    documentId: d.id,
    mark: `Exh. ${i + 1}`,
    label: d.name || d.filename || d.title || `Document ${i + 1}`,
    category: d.type || d.category || d.documentType || 'Record',
    status: d.status || d.processingStatus || 'uploaded',
    sizeBytes: d.sizeBytes || d.fileSize || null,
    pageCount: d.pages || d.pageCount || null,
    summary: d.summary || d.excerpt || '',
  }))

  return {
    ...CUSTOM_TEMPLATE,
    id: c?.id || CUSTOM_TEMPLATE.id,
    caseId: c?.id || null,
    caseNumber: c?.caseNumber || c?.case_number || null,
    tag: c?.caseType || c?.case_type || 'Active Case',
    label: c?.title || 'Untitled Matter',
    title: c?.title || 'Untitled Matter',
    subject:
      (c?.description || '').trim() ||
      facts[0] ||
      'Active LegalCase matter.',
    forum: c?.courtName || c?.court || 'High Court — Original / Writ Jurisdiction',
    jurisdiction: c?.courtName || c?.court || 'Indian Judicial Forum',
    bench: "Hon'ble Bench",
    parties: {
      petitioner: {
        name: pet?.name || 'Petitioner / Plaintiff',
        role: pet?.role || 'Petitioner',
      },
      respondent: {
        name: res?.name || 'Respondent / Defendant',
        role: res?.role || 'Respondent',
      },
    },
    facts: facts.length ? facts : [c?.description || 'Matter facts loaded from active case workspace.'],
    issues,
    relief: c?.relief ? splitLines(c.relief) : ['Appropriate relief on record'],
    statutes: issues.length ? issues : [],
    documents: mappedDocs,
    authorities: [],
    witnesses: [],
  }
}

export function buildCreateCasePayload(caseData) {
  const petName = caseData?.parties?.petitioner?.name || 'Petitioner'
  const resName = caseData?.parties?.respondent?.name || 'Respondent'
  const factsStr = (caseData?.facts || []).join('\n') || caseData?.subject || caseData?.title
  const issuesStr = [
    ...(caseData?.issues || []),
    ...(caseData?.statutes || []),
  ]
    .filter(Boolean)
    .join('\n')

  return {
    title: caseData?.title || `${petName} v. ${resName}`,
    court: caseData?.forum || 'High Court of Judicature',
    caseType: caseData?.tag || 'Civil / Writ',
    description: caseData?.subject || factsStr.slice(0, 400),
    facts: factsStr,
    legalIssues: issuesStr || 'Maintainability, statutory compliance, and interim relief.',
    language: 'en',
    parties: [
      { name: petName, role: caseData?.parties?.petitioner?.role || 'Petitioner' },
      { name: resName, role: caseData?.parties?.respondent?.role || 'Respondent' },
    ],
  }
}

export function base64AudioToBlobUrl(audioBase64, mimeType = 'audio/wav') {
  const raw = window.atob(audioBase64)
  const len = raw.length
  const bytes = new Uint8Array(len)
  for (let i = 0; i < len; i++) bytes[i] = raw.charCodeAt(i)
  const blob = new Blob([bytes], { type: mimeType || 'audio/wav' })
  return { blob, url: URL.createObjectURL(blob) }
}
