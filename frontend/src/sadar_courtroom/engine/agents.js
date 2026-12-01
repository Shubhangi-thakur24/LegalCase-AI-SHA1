// ---------------------------------------------------------------------------
// The five-agent panel.
//
// Each agent reads the same record through the same lens set, but reasons from
// a different institutional position. The output is a structured brief, not a
// chat reply — the analysis stage renders it as an editorial document.
// ---------------------------------------------------------------------------

import { selectLenses, hashString, buildHaystack } from './analyze.js'

export const AGENT_DEFS = [
  {
    id: 'petitioner',
    name: 'Petitioner Counsel',
    role: 'Counsel for the moving party',
    short: 'PC',
    stance: 'Advancing the case in chief',
    accent: 'paper',
  },
  {
    id: 'respondent',
    name: 'Respondent Counsel',
    role: 'Counsel for the answering party',
    short: 'RC',
    stance: 'Resisting and narrowing',
    accent: 'ink',
  },
  {
    id: 'judge',
    name: 'Presiding Judge',
    role: 'The Bench',
    short: 'BENCH',
    stance: 'Testing both sides',
    accent: 'brass',
  },
  {
    id: 'procedure',
    name: 'Hearing & Procedure',
    role: 'Court officer / Registrar',
    short: 'REG',
    stance: 'Guarding the process',
    accent: 'paper',
  },
  {
    id: 'witness',
    name: 'Witness',
    role: 'The person in the box',
    short: 'BOX',
    stance: 'Speaking to the record',
    accent: 'ink',
  },
]

/* --------------------------------------------------------------- utilities */

const dedupe = (arr, cap) => {
  const seen = new Set()
  const out = []
  for (const x of arr) {
    if (!x) continue
    const k = String(typeof x === 'string' ? x : x.h || x.q || x.name || '').toLowerCase().slice(0, 90)
    if (seen.has(k)) continue
    seen.add(k)
    out.push(x)
    if (cap && out.length >= cap) break
  }
  return out
}

export function detectProceeding(c) {
  const hay = buildHaystack(c).toLowerCase()
  if (/arbitrat|section 9|s\. 9/.test(hay)) {
    return {
      kind: 'application',
      label: 'Interlocutory application under s. 9, Arbitration and Conciliation Act, 1996',
      steps: [
        'Fresh application listed before the Commercial Court; caveat, if any, to be checked.',
        'Section 9(3) disclosure and the s. 21 notice verified against the file.',
        'Affidavit in reply by the respondent, ordinarily within two weeks.',
        'Rejoinder, if any, with an application for leave.',
        'Hearing on interim measures; order to record reasons and a returnable date.',
      ],
    }
  }
  if (/article 226|article 32|writ/.test(hay)) {
    return {
      kind: 'writ',
      label: 'Writ petition under Article 226 of the Constitution',
      steps: [
        'Petition presented at the filing counter; office objections, if any, to be cleared.',
        'Motion hearing for admission; notice to the respondents, or notice with stay.',
        'Return by the State with the affidavit of the competent authority.',
        'Rejoinder by the petitioner confined to the return.',
        'Final hearing on the vires and on the individual direction.',
      ],
    }
  }
  if (/order xxxix|o\. ?39|injunction/.test(hay) && /suit|plaint|civil judge|declaration/.test(hay)) {
    return {
      kind: 'suit',
      label: 'Civil suit with an application under Order XXXIX rules 1 and 2, CPC',
      steps: [
        'Plaint and injunction application presented; suit valuation and court fee to be checked.',
        'Order XXXIX rule 3 compliance — reasons recorded and service within a week.',
        'Written statement and reply to the injunction application.',
        'Framing of issues on the pleadings.',
        'Hearing on the injunction application; affidavit evidence with leave for cross-examination.',
      ],
    }
  }
  if (/fir|charge[- ]sheet|criminal|prosecut/.test(hay)) {
    return {
      kind: 'criminal',
      label: 'Criminal proceedings',
      steps: [
        'Registration of the FIR and its forwarding to the Magistrate.',
        'Consideration of anticipatory or regular bail, if moved.',
        'Petition for quashing, if the grounds are made out.',
        'Framing of charge and trial.',
      ],
    }
  }
  return {
    kind: 'general',
    label: 'Civil proceeding',
    steps: [
      'Institution and scrutiny of the pleading.',
      'Notice to the opposite party and service.',
      'Reply and rejoinder.',
      'Framing of issues and hearing.',
    ],
  }
}

/* ------------------------------------------------------------------ agents */

function counselBrief(side, c, lenses) {
  const other = side === 'petitioner' ? 'respondent' : 'petitioner'
  const mine = lenses.filter((l) => l[side])
  const issues = dedupe(
    [
      ...(c.issuesSeed || []).filter((_, i) => (side === 'petitioner' ? i % 2 === 0 : i % 2 === 1)),
      ...mine.flatMap((l) => l[side].issues || []),
    ],
    5,
  )
  const arguments_ = dedupe(mine.flatMap((l) => (l[side].arguments || []).map((a) => ({ ...a }))), 6)
  const risks = dedupe(
    [
      ...mine.flatMap((l) => l[side].risks || []),
      ...(side === 'petitioner'
        ? ['Do not argue the final standard at an interlocutory stage; the Bench will notice the overreach immediately.']
        : ['Concede what cannot be defended, early and in one sentence. A defended indefensible point costs credibility on every other point.']),
    ],
    4,
  )
  const notes = dedupe(mine.flatMap((l) => (l[side].notes || []).slice(0, 1)), 3)
  const authorities = dedupe(c.authorities || [], 5)

  const heading =
    side === 'petitioner'
      ? `The case for ${c.parties?.petitioner?.name || 'the petitioner'} runs on ${Math.min(3, arguments_.length)} load-bearing propositions.`
      : `The answer for ${c.parties?.respondent?.name || 'the respondent'} is to narrow the record first and argue the merits second.`

  return {
    id: side,
    headline: heading,
    blocks: [
      { key: 'issues', label: side === 'petitioner' ? 'Issues I must win' : 'Issues I must meet', kind: 'list', items: issues },
      { key: 'arguments', label: side === 'petitioner' ? 'Submissions in chief' : 'Answer and narrowing', kind: 'pairs', items: arguments_ },
      { key: 'authorities', label: 'Authorities to have at hand', kind: 'list', items: authorities },
      { key: 'risks', label: 'Risks & exposure', kind: 'list', tone: 'risk', items: risks },
      { key: 'notes', label: 'Notes from the back of the brief', kind: 'list', items: notes },
    ].filter((b) => b.items.length),
    meta: {
      lenses: mine.map((l) => l.label).slice(0, 5),
      statutes: (c.statutes || []).length,
      recordRefs: (c.documents || []).length,
    },
  }
}

function judgeBrief(c, lenses) {
  const questions = dedupe(lenses.flatMap((l) => l.judge?.questions || []), 6)
  const concerns = dedupe(lenses.flatMap((l) => l.judge?.concerns || []), 4)
  const seeded = c.issuesSeed || []
  const determination = dedupe(
    seeded.length ? [...seeded, ...lenses.flatMap((l) => l.judge?.issues || []).slice(0, 1)] : lenses.flatMap((l) => l.judge?.issues || []),
    6,
  )

  const first = determination[0] || 'the threshold question of maintainability'
  const posture = `The Court will decide ${determination.length - 1} questions, but it will open with ${
    first.charAt(0).toLowerCase() + first.slice(1).replace(/\.$/, '')
  }. If that is answered against the moving party, the rest is not reached. I will ask for the record before I ask for the law.`

  return {
    id: 'judge',
    headline: 'The Bench is not persuaded by adjectives. It is persuaded by the record, then by the statute, then by authority.',
    blocks: [
      { key: 'determination', label: 'Points for determination', kind: 'list', items: determination },
      { key: 'questions', label: 'Questions the Bench will put', kind: 'quotes', items: questions },
      { key: 'concerns', label: 'What the Court is watchful for', kind: 'list', items: concerns },
      { key: 'posture', label: 'Dispositional instinct', kind: 'text', text: posture },
    ].filter((b) => (b.items && b.items.length) || b.text),
    meta: { lenses: lenses.slice(0, 5).map((l) => l.label) },
  }
}

function procedureBrief(c, lenses) {
  const proc = detectProceeding(c)
  const notes = dedupe(lenses.flatMap((l) => l.procedure?.notes || []), 6)
  const checklist = [
    'Vakalatnama / authorisation on record and signed on every page.',
    'Pleadings paginated; index matched to page numbers; synopsis and list of dates filed.',
    'Affidavit properly sworn before an authorised officer; no blanks.',
    'Court fee computed on the relief actually sought.',
    'Proof of service or an application for substituted service.',
    'Compilation of documents confined to what is pleaded and marked.',
  ]
  const cautions = [
    'An oral submission that is not in the pleading will be met with the observation that no foundation has been laid.',
    'Any document produced for the first time at the hearing requires an application and notice.',
    proc.kind === 'writ'
      ? 'Interim protection in a writ petition does not travel beyond the petitioner unless the order says so.'
      : proc.kind === 'application'
        ? 'Failure to disclose pending proceedings under s. 9(3) is a ground to vacate relief without more.'
        : 'Relief not prayed for cannot be granted; amend before the hearing, not after.',
  ]

  return {
    id: 'procedure',
    headline: `Posture: ${proc.label}. The file, the service and the affidavit will be tested before the argument is heard.`,
    blocks: [
      {
        key: 'timeline',
        label: 'Hearing sequence',
        kind: 'timeline',
        items: proc.steps.map((s, i) => ({ n: i + 1, text: s })),
      },
      { key: 'checklist', label: 'Checklist before you rise', kind: 'list', items: checklist },
      { key: 'notes', label: 'Procedure & evidence flags', kind: 'list', items: notes },
      { key: 'cautions', label: 'Where advocates lose the point without arguing it', kind: 'list', tone: 'risk', items: cautions },
    ].filter((b) => b.items.length),
    meta: { proceeding: proc.label },
  }
}

function witnessBrief(c, lenses) {
  const panel = (c.witnesses || []).map((w) => ({ name: `${w.id} — ${w.name}`, role: w.role, lines: w.lines || [] }))
  const notes = dedupe(lenses.flatMap((l) => l.witness?.notes || []), 4)
  const fallback = [
    {
      name: 'PW-1 — deponent',
      role: 'The witness actually available in the box',
      lines: [
        'I speak to what I saw and did, not to what I was told by the lawyers.',
        'The documents I refer to are the ones filed with my affidavit; I have seen them before today.',
      ],
    },
  ]
  const usePanel = panel.length ? panel : fallback
  const testimony = dedupe(
    usePanel.flatMap((w) => (w.lines || []).map((line) => ({ h: w.name, t: line }))),
    6,
  )
  const exposure = dedupe(
    [
      ...notes,
      'Ask for dates. A witness who is confident on principle and vague on dates can be taken apart without a single document.',
      'Distinguish what the witness knows from what the witness was told; the second is hearsay dressed as memory.',
    ],
    4,
  )

  return {
    id: 'witness',
    headline: `${usePanel.length} ${usePanel.length === 1 ? 'person is' : 'persons are'} available on this record. Their answers, not their sympathies, will decide the interim stage.`,
    blocks: [
      { key: 'panel', label: 'In the box', kind: 'panel', items: usePanel },
      { key: 'testimony', label: 'What they will say', kind: 'pairs', items: testimony },
      { key: 'exposure', label: 'Where they can be shaken', kind: 'list', tone: 'risk', items: exposure },
    ].filter((b) => b.items.length),
    meta: { witnesses: usePanel.length },
  }
}

export function buildAnalysis(caseData) {
  const lenses = selectLenses(caseData, '', 9)
  const seed = hashString(buildHaystack(caseData).slice(0, 400))

  const briefs = {
    petitioner: counselBrief('petitioner', caseData, lenses),
    respondent: counselBrief('respondent', caseData, lenses),
    judge: judgeBrief(caseData, lenses),
    procedure: procedureBrief(caseData, lenses),
    witness: witnessBrief(caseData, lenses),
  }

  const agents = AGENT_DEFS.map((def, i) => {
    const b = briefs[def.id]
    return {
      ...def,
      ...b,
      latency: 900 + ((seed >> (i * 3)) % 1500),
      findings: (b.blocks || []).reduce((n, bl) => n + (bl.items?.length || 1), 0),
    }
  })

  return {
    lenses: lenses.map((l) => ({ id: l.id, label: l.label, hits: l.hits })),
    agents,
    proceeding: detectProceeding(caseData),
  }
}
