// ---------------------------------------------------------------------------
// Text and record analysis primitives shared by the agents, the bench and the
// evaluator. Everything runs on the device; no network calls are made.
// ---------------------------------------------------------------------------

import { ALL_LENSES } from '../data/lenses.js'

const STOPWORDS = new Set(
  `a an the and or but if then than that this these those of in on at to for from by with without under over into upon
  is are was were be been being has have had do does did not no nor so as it its his her their our your my we they he she
  which who whom whose what when where why how all any both each few more most other some such only own same very can
  will just should now shall may might must would could also there here between during before after above below up down out
  off again further once because while about against during i you`
    .split(/\s+/)
    .filter(Boolean),
)

export function words(text) {
  return (text || '')
    .toLowerCase()
    .replace(/[^a-z0-9\u0900-\u097F\s.()/-]/g, ' ')
    .split(/\s+/)
    .filter(Boolean)
}

export function tokenize(text) {
  return words(text).filter((w) => w.length > 3 && !STOPWORDS.has(w))
}

export function sentenceSplit(text) {
  return (text || '')
    .replace(/\s+/g, ' ')
    .split(/(?<=[.!?])\s+(?=[A-Z(“"])/)
    .map((s) => s.trim())
    .filter((s) => s.length > 1)
}

export function clamp(n, a, b) {
  return Math.max(a, Math.min(b, n))
}

export function mulberry32(seed) {
  let a = seed >>> 0
  return function () {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

export function hashString(str) {
  let h = 2166136261
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

/** Flatten any case record (preset or custom) into one searchable string. */
/** Coarse proceeding type, used to keep the lens set inside its own field. */
export function detectKind(c) {
  const hay = buildHaystack(c).toLowerCase()
  if (/arbitrat|section 9\b|s\. 9\b|arbitral award/.test(hay)) return 'application'
  if (/article 226|article 32|\bwrit\b/.test(hay)) return 'writ'
  if (/order xxxix|o\. ?39|injunction/.test(hay) && /suit|plaint|civil judge|declaration/.test(hay)) return 'suit'
  if (/\bfir\b|charge[- ]sheet|criminal|prosecut/.test(hay)) return 'criminal'
  return 'general'
}

export function buildHaystack(c) {
  if (!c) return ''
  const parts = [
    c.title,
    c.subject,
    c.forum,
    c.jurisdiction,
    c.bench,
    ...(c.facts || []),
    ...(c.relief || []),
    ...(c.statutes || []),
    ...(c.authorities || []),
    ...(c.issuesSeed || []),
    ...(c.documents || []).map((d) => `${d.mark} ${d.label}`),
    ...(c.witnesses || []).map((w) => `${w.id} ${w.name} ${w.role} ${(w.lines || []).join(' ')}`),
    c.parties?.petitioner?.name,
    c.parties?.petitioner?.role,
    c.parties?.respondent?.name,
    c.parties?.respondent?.role,
    c.customFacts,
  ]
  return parts.filter(Boolean).join(' \n ')
}

/** Rank the lens library against the record. Base lenses always survive. */
export function rankLenses(caseData, extraText = '') {
  const hay = buildHaystack(caseData) + ' ' + extraText
  const kind = detectKind(caseData)
  const scored = ALL_LENSES.map((lens) => {
    const m = hay.match(new RegExp(lens.test.source, 'gi'))
    const hits = m ? m.length : 0
    const inField = !lens.domain || kind === 'general' || lens.domain.includes(kind)
    if (!inField) return { lens, hits: 0, score: -1 }
    const score = (lens.base || 0) + (lens.weight || 0) * Math.min(hits, 6) * 0.16 + (hits > 0 ? 3 : 0)
    return { lens, hits, score }
  })
  scored.sort((a, b) => b.score - a.score)
  return scored
}

/** Top lenses with a floor so every analysis has a spine. */
export function selectLenses(caseData, extraText = '', limit = 7) {
  const ranked = rankLenses(caseData, extraText)
  const chosen = ranked.filter((r) => r.hits > 0 || r.lens.base).slice(0, limit)
  const ids = new Set(chosen.map((c) => c.lens.id))
  for (const r of ranked) {
    if (chosen.length >= 5) break
    if (!ids.has(r.lens.id)) {
      chosen.push(r)
      ids.add(r.lens.id)
    }
  }
  return chosen.map((c) => ({ ...c.lens, hits: c.hits, score: c.score }))
}

/* ---------------------------------------------------------- submission scan */

const RE_CASE =
  /([A-Z][A-Za-z.&'()\-\s]{2,70}?\s+v\.?\s+[A-Z][A-Za-z.&'()\-\s]{2,70}?)(?=\s*[,(;]|\s+(?:and|whereas|but|the Court|which|holds|lays)\b|\s*$)/g
const RE_REPORT = /\((\d{4})\)\s*\d+\s*SCC\s*\d+|AIR\s*\d{4}\s*SC\s*\d+|\(\d{4}\)\s*\d+\s*SCC\s*OnLine/i
const RE_ARTICLE = /\b(?:Articles?|Arts?\.)\s*(\d+[A-Z]?(?:\s*\(\d+\))?(?:\s*\([a-z]\))?)/gi
const RE_SECTION = /\b(?:sections?|ss?\.)\s*(\d+[A-Z]?(?:\(\d+\))?(?:\s*\([a-z]\))?)/gi
const RE_RECORD = /\b(?:Exhibit|Ex\.|Annexure|Annex\.?|P-\d+|A-\d+|R-\d+|D-\d+|PW-?\d+|RW-?\d+|DW-?\d+|para(?:graph)?\.?\s*\d+)\b/gi
const RE_SIGNPOST = /\b(first(?:ly)?|second(?:ly)?|third(?:ly)?|to begin with|in the alternative|alternatively|therefore|thus|accordingly|in conclusion|to conclude|finally|by way of reply|in sum|to summarise|to summarize|lastly|on the other hand)\b/gi
const RE_ABSOLUTE = /\b(clearly|obviously|undoubtedly|beyond doubt|no doubt|undeniably|unquestionably|per se|absolutely|never|always|certainly)\b/gi
const RE_FILLER = /\b(um+|uh+|err+|basically|actually|sort of|kind of|you know|i mean|like)\b/gi
const RE_COURTESY = /\b(my lord|my lady|lordship|ladyship|your honour|your honor|the court|with respect|respectfully|may it please|if the court pleases|your honour'?s?)\b/gi
const RE_HEDGE = /\b(perhaps|maybe|possibly|i think|i believe|it seems|arguably|somewhat|rather|probably)\b/gi
const RE_RELIEF = /\b(may (?:it )?please|pray|i seek|we seek|direction|order|injunction|stay|quash|declare|set aside|relief|prayer)\b/gi
const RE_SUBMISSION = /\b(i submit|we submit|it is submitted|the submission is|it is humbly submitted)\b/gi

export function analyzeSubmission(text) {
  const raw = text || ''
  const w = words(raw)
  const sents = sentenceSplit(raw)

  const articles = [...new Set((raw.match(RE_ARTICLE) || []).map((s) => s.trim()))]
  const sections = [...new Set((raw.match(RE_SECTION) || []).map((s) => s.trim()))]
  const caseNames = []
  let m
  RE_CASE.lastIndex = 0
  while ((m = RE_CASE.exec(raw))) {
    const name = m[1].trim()
    if (!/^(In|The|This|It|If|But|And|So|Therefore|Accordingly|Admittedly)\b/.test(name) && name.length > 8) {
      caseNames.push(name)
    }
  }
  const reports = raw.match(new RegExp(RE_REPORT.source, 'gi')) || []
  const recordRefs = [...new Set((raw.match(RE_RECORD) || []).map((s) => s.trim()))]
  const signposts = raw.match(RE_SIGNPOST) || []
  const absolutes = raw.match(RE_ABSOLUTE) || []
  const fillers = raw.match(RE_FILLER) || []
  const courtesy = raw.match(RE_COURTESY) || []
  const hedges = raw.match(RE_HEDGE) || []
  const reliefMarks = raw.match(RE_RELIEF) || []
  const submissions = raw.match(RE_SUBMISSION) || []
  const questions = (raw.match(/\?/g) || []).length
  const bullets = (raw.match(/^[\s]*([-•*]|\d+[.)])\s/gm) || []).length
  const avgSentence = sents.length ? w.length / sents.length : 0
  const unique = new Set(w)
  const lexicalDensity = w.length ? unique.size / w.length : 0

  const uniqueCaseNames = [...new Set(caseNames)].slice(0, 6)
  const authorityCount = uniqueCaseNames.length + new Set(reports.map((r) => r.toLowerCase())).size

  return {
    raw,
    words: w.length,
    sentences: sents.length,
    avgSentence,
    lexicalDensity,
    articles,
    sections,
    caseNames: uniqueCaseNames,
    reports: [...new Set(reports.map((r) => r.trim()))],
    authorityCount,
    recordRefs,
    signposts: [...new Set(signposts.map((s) => s.toLowerCase()))],
    absolutes: [...new Set(absolutes.map((s) => s.toLowerCase()))],
    fillers: fillers.length,
    courtesy: courtesy.length,
    hedges: hedges.length,
    reliefMarks: reliefMarks.length,
    submissions: submissions.length,
    questions,
    bullets,
    topTerms: [...new Set(tokenize(raw))].slice(0, 24),
  }
}

/** A five-word-ish quotation for the bench to throw back at counsel. */
export function pullQuote(text, max = 14) {
  const sents = sentenceSplit(text)
  if (!sents.length) return ''
  const scored = sents
    .map((s) => ({ s, n: words(s).length }))
    .filter((x) => x.n >= 4)
    .sort((a, b) => b.n - a.n)
  const pick = (scored[0] || { s: sents[0] }).s
  const wl = pick.split(/\s+/)
  const out = wl.slice(0, max).join(' ')
  return out.replace(/[.;:,]+$/, '')
}
