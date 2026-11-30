// ---------------------------------------------------------------------------
// Post-session evaluation. Deterministic, rubric-driven, and written in the
// register of a moot court critique.
// ---------------------------------------------------------------------------

import { analyzeSubmission } from './analyze.js'
import { benchInclination } from './rounds.js'

const BANDS = [
  { min: 86, label: 'First class', note: 'Argued as counsel, not as a commentator.' },
  { min: 74, label: 'Commended', note: 'The shape and the substance are both present.' },
  { min: 62, label: 'Competent', note: 'The case is there. The discipline is not yet.' },
  { min: 48, label: 'Developing', note: 'Good instinct, insufficient foundation.' },
  { min: 0, label: 'Foundation needed', note: 'Rebuild from the statute outward.' },
]

export function band(score) {
  return BANDS.find((b) => score >= b.min) || BANDS[BANDS.length - 1]
}

const DIMENSIONS = [
  { key: 'structure', label: 'Structure & framing', weight: 1 },
  { key: 'grounding', label: 'Statutory & factual grounding', weight: 1.4 },
  { key: 'responsiveness', label: 'Bench responsiveness', weight: 1.2 },
  { key: 'poise', label: 'Advocacy poise', weight: 0.9 },
]

const COMMENT = {
  structure: {
    high: 'You framed, divided and closed. The Bench could take notes without asking you to repeat yourself.',
    mid: 'The bones are there but the joints are loose. Number your propositions and let each one end before the next begins.',
    low: 'The submission arrived as a paragraph rather than an argument. The Court is looking for issue, proposition, material, conclusion — in that order.',
  },
  grounding: {
    high: 'Statute, document and authority were all deployed, in that order. This is what a Bench means when it says it is assisted.',
    mid: 'You reached for authority, but not always the provision that carries it. Every submission needs a section number before it needs a citation.',
    low: 'Argument without provision is opinion. The Bench has three sources — the statute, the record and precedent — and you used none of them with discipline.',
  },
  responsiveness: {
    high: 'You answered the question asked, first and briefly. That is rarer than it sounds.',
    mid: 'You engaged the Bench, but often answered the question you had prepared for rather than the one put to you.',
    low: 'You argued past the Bench. When a court asks a question, the answer is the whole of the next sentence.',
  },
  poise: {
    high: 'Measured, courteous, and free of hedging. The register was right for the forum.',
    mid: 'Generally composed. Watch the fillers and the absolutes — both read as uncertainty in a transcript.',
    low: 'The delivery undercut the argument. Short sentences, no fillers, and let the point land before you move.',
  },
}

function perRound(rounds) {
  return rounds.map((r, i) => ({
    n: i + 1,
    words: r.analysis.words,
    scores: {
      structure: r.scores.structure,
      grounding: r.scores.grounding,
      responsiveness: r.scores.responsiveness,
      poise: r.scores.poise,
    },
    consolidated: r.consolidated,
  }))
}

function statuteCoverage(caseData, allText) {
  const cited = new Set()
  ;(caseData.statutes || []).forEach((s) => {
    const nums = s.match(/\d+(?:\(\d+\))?/g) || []
    const hit = nums.some((n) => new RegExp(`\\b${n.replace(/[()]/g, '\\$&')}\\b`).test(allText))
    const head = s.split('—')[0].trim().toLowerCase()
    const headHit = head.length > 8 && allText.includes(head.split(',')[0])
    if (hit || headHit) cited.add(s)
  })
  const total = (caseData.statutes || []).length
  return {
    touched: cited.size,
    total,
    untouched: (caseData.statutes || []).filter((s) => !cited.has(s)),
  }
}

export function evaluateSession({ caseData, side, rounds, oath, durationSec, recordingMode }) {
  const valid = rounds.filter((r) => r && r.analysis && r.analysis.words > 0)
  const n = Math.max(valid.length, 1)

  const dims = DIMENSIONS.map((d) => {
    const raw = valid.reduce((s, r) => s + r.scores[d.key], 0) / n
    const score = Math.round(raw)
    const c = COMMENT[d.key]
    const text = score >= 72 ? c.high : score >= 52 ? c.mid : c.low
    return { key: d.key, label: d.label, score, weight: d.weight, comment: text }
  })

  const weighted = dims.reduce((s, d) => s + d.score * d.weight, 0) / dims.reduce((s, d) => s + d.weight, 0)
  const overall = Math.round(weighted)
  const b = band(overall)

  const allText = valid.map((r) => r.analysis.raw).join('\n\n')
  const agg = analyzeSubmission(allText)
  const coverage = statuteCoverage(caseData, allText.toLowerCase())

  // consistency across rounds
  const cons = valid.map((r) => r.consolidated)
  const mean = cons.reduce((s, x) => s + x, 0) / Math.max(cons.length, 1)
  const variance = cons.reduce((s, x) => s + (x - mean) ** 2, 0) / Math.max(cons.length, 1)
  const consistency = Math.round(Math.max(0, 100 - Math.sqrt(variance) * 2.2))

  // strengths and improvements, drawn from strongest / weakest dimension
  const sorted = [...dims].sort((a, b2) => b2.score - a.score)
  const strengths = []
  const improvements = []

  sorted.forEach((d) => {
    if (d.score >= 68) strengths.push(`${d.label} — ${COMMENT[d.key].high}`)
  })
  if (!strengths.length) strengths.push('You stayed in the hearing to the end and put a case. Most candidates stop at the first interruption.')

  const weakest = sorted[sorted.length - 1]
  improvements.push(`${weakest.label} — ${weakest.comment}`)
  if (agg.authorityCount === 0) improvements.push('Not one authority was cited across the session. Carry three propositions with three case names into the next hearing.')
  if (agg.recordRefs.length === 0) improvements.push('The record was never opened. An exhibit mark in every other sentence is not pedantry; it is what distinguishes submission from speech.')
  if (coverage.untouched.length && coverage.total)
    improvements.push(`Provisions never touched: ${coverage.untouched.slice(0, 3).map((s) => s.split('—')[0].trim()).join('; ')}.`)
  if (!oath?.accepted) improvements.push('The oath was not recorded. In practice the affirmation is part of the discipline of the forum.')

  const drills = buildDrills({ dims, agg, coverage, caseData, side })
  const inclination = benchInclination(valid)

  const remark = buildRemark({ caseData, side, overall, b, agg, coverage, counts: valid.length, inclination })

  return {
    overall,
    band: b,
    dimensions: dims,
    perRound: perRound(valid),
    consistency,
    strengths,
    improvements,
    drills,
    coverage,
    inclination,
    remark,
    aggregate: {
      words: agg.words,
      authorities: agg.authorityCount,
      recordRefs: agg.recordRefs.length,
      caseNames: agg.caseNames,
      articles: agg.articles,
      sections: agg.sections,
    },
    meta: {
      rounds: valid.length,
      durationSec,
      recordingMode,
      oath: oath?.accepted ? oath.on : null,
      side,
    },
  }
}

function buildDrills({ dims, agg, coverage, caseData, side }) {
  const out = []
  const by = (k) => dims.find((d) => d.key === k)?.score ?? 0

  if (by('grounding') < 72) {
    out.push({
      title: 'Three-line provision drill',
      detail: `Take the ${caseData.statutes?.[0]?.split('—')[0] || 'principal statute'} and, for five provisions, write: what it says, what it does not say, and what follows. Do it before the next hearing, in writing.`,
    })
  }
  if (by('structure') < 72) {
    out.push({
      title: 'Minute-long opening',
      detail: 'Draft a sixty-second opening with exactly three propositions, numbered aloud. If you cannot state the case in three propositions, you do not yet have a case.',
    })
  }
  if (by('responsiveness') < 72) {
    out.push({
      title: 'Answer-first drill',
      detail: 'Record yourself answering ten hostile bench questions. The first sentence of each answer must be "Yes, My Lord", "No, My Lord", or "Not on this record". Nothing else.',
    })
  }
  if (by('poise') < 72) {
    out.push({
      title: 'Strike-out pass',
      detail: `Delete every "clearly", "obviously" and "undoubtedly" from your last submission${agg.absolutes?.length ? ` (${agg.absolutes.length} found)` : ''}. The argument will read stronger. It always does.`,
    })
  }
  if (coverage.untouched.length) {
    out.push({
      title: 'Adverse provision pass',
      detail: `Read the provisions you never mentioned — ${coverage.untouched.slice(0, 2).map((s) => s.split('—')[0].trim()).join(', ')} — and write one paragraph on why each does not defeat you.`,
    })
  }
  out.push({
    title: 'Playback review',
    detail: `Watch your recording once with the sound off, then once with the transcript closed. Note the two moments you over-explained. ${side === 'petitioner' ? 'The petitioner\u2019s weakness is length.' : 'The respondent\u2019s weakness is silence on the concession.'}`,
  })
  return out.slice(0, 5)
}

function buildRemark({ caseData, side, overall, b, agg, coverage, counts, inclination }) {
  const client = side === 'petitioner' ? caseData.parties?.petitioner?.name : caseData.parties?.respondent?.name
  const other = side === 'petitioner' ? caseData.parties?.respondent?.name : caseData.parties?.petitioner?.name
  const auth =
    agg.authorityCount === 0
      ? 'no authority'
      : agg.authorityCount === 1
        ? 'a single authority'
        : `${agg.authorityCount} authorities`
  return (
    `You appeared for ${client} against ${other} across ${counts} round${counts === 1 ? '' : 's'}, and you went to the statute with ${auth} and ${
      agg.recordRefs.length
    } reference${agg.recordRefs.length === 1 ? '' : 's'} to the record. ` +
    `The Court's assessment is ${overall} out of 100 — ${b.label.toLowerCase()}. ` +
    `${inclination.leaning === 'Persuaded on the material' ? 'On this showing, the Bench would have been prepared to grant you a hearing on your own terms.' : inclination.note}`
  )
}
