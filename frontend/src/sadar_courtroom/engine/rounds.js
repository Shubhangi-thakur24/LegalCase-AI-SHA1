// ---------------------------------------------------------------------------
// The hearing engine. Turns one written or dictated submission into a round of
// courtroom beats — bench questions, opposing counsel's answer, a line from the
// witness box and a procedural cue — and scores the submission as it goes.
// ---------------------------------------------------------------------------

import { analyzeSubmission, pullQuote, mulberry32, hashString, clamp } from './analyze.js'

export const ROUND_FOCUS = [
  {
    n: 1,
    title: 'Framing',
    subtitle: 'Threshold, jurisdiction and the shape of the case',
    brief: 'Open the matter. State what you want, why this forum can give it, and what your case is in one breath.',
  },
  {
    n: 2,
    title: 'Merits',
    subtitle: 'Statute, authority and the answer to the other side',
    brief: 'Now the substance. Take the Court to the provision, then to the document, then to the authority. Expect to be interrupted.',
  },
  {
    n: 3,
    title: 'Relief',
    subtitle: 'The order you ask for, and the order the Court can pass',
    brief: 'Close. Ask for a relief the Court can actually grant today, and say what you offer in return.',
  },
]

const pick = (arr, rand) => (arr && arr.length ? arr[Math.floor(rand() * arr.length)] : null)

/* --------------------------------------------------------------- scoring */

export function scoreSubmission(a, ctx = {}) {
  const notes = []
  const w = a.words

  // Structure -------------------------------------------------------------
  let structure = 34
  if (w >= 30) structure += 8
  if (w >= 70) structure += 6
  if (w > 320) {
    structure -= 10
    notes.push('Long submission. The Bench lost the thread somewhere in the middle — signpost it.')
  }
  if (a.signposts.length) structure += Math.min(18, a.signposts.length * 5)
  else notes.push('No signposting. "Firstly / secondly / accordingly" is not decoration; it is how a judge takes notes.')
  if (a.bullets) structure += 8
  if (a.reliefMarks) structure += 8
  if (a.submissions) structure += 6
  if (a.avgSentence > 0 && a.avgSentence <= 26) structure += 8
  if (a.avgSentence > 40) {
    structure -= 8
    notes.push('Very long sentences. A submission the Court cannot transcribe is a submission the Court will not use.')
  }
  if (w < 25) {
    structure -= 16
    notes.push('Too short to be a submission. An assertion without a reason is not argument.')
  }

  // Grounding -------------------------------------------------------------
  let grounding = 26
  const cites = a.authorityCount + a.sections.length + a.articles.length
  grounding += Math.min(34, cites * 9)
  if (!a.authorityCount) notes.push('No authority cited. The Bench will ask what you rely on beyond your own confidence.')
  if (!a.sections.length && !a.articles.length) notes.push('No statutory provision named. Ground the argument in a section or an article.')
  if (a.recordRefs.length) grounding += Math.min(22, a.recordRefs.length * 7)
  else notes.push('No reference to the record. "The document shows" is not a reference — give the exhibit mark.')
  if (a.topTerms.some((t) => /fact|date|record|document|exhibit|annexure/.test(t))) grounding += 5

  // Responsiveness --------------------------------------------------------
  let responsiveness = 40
  if (a.courtesy) responsiveness += Math.min(16, a.courtesy * 6)
  else notes.push('You never addressed the Court. "My Lord" or "Your Honour" is not flattery; it is the register of the forum.')
  if (w >= 40 && w <= 260) responsiveness += 12
  if (a.absolutes.length) {
    responsiveness -= Math.min(14, a.absolutes.length * 6)
    notes.push(`Overstatement flagged: ${a.absolutes.slice(0, 3).map((x) => `“${x}”`).join(', ')}. Qualify it and it survives cross-examination.`)
  }
  if (a.questions) responsiveness -= 4
  if (ctx.answeredBench) responsiveness += 10
  if (ctx.answeredBench === false) {
    responsiveness -= 12
    notes.push('You did not answer the question the Bench actually asked. Answer first, then expand.')
  }
  if (a.hedges > 3) responsiveness -= 6

  // Poise -----------------------------------------------------------------
  let poise = 58
  if (a.fillers === 0) poise += 12
  else {
    poise -= Math.min(18, a.fillers * 4)
    if (a.fillers > 2) notes.push(`${a.fillers} filler words. They read as hesitation in the transcript.`)
  }
  if (a.lexicalDensity > 0.52) poise += 10
  else if (a.lexicalDensity < 0.36) {
    poise -= 6
    notes.push('Heavy repetition. Say the point once, then stop.')
  }
  if (a.hedges > 2) poise -= Math.min(12, a.hedges * 3)
  if (a.absolutes.length > 2) poise -= 8
  if (a.words > 0 && a.words < 18) poise -= 8

  return {
    structure: clamp(Math.round(structure), 0, 100),
    grounding: clamp(Math.round(grounding), 0, 100),
    responsiveness: clamp(Math.round(responsiveness), 0, 100),
    poise: clamp(Math.round(poise), 0, 100),
    notes,
  }
}

/* ------------------------------------------------------------ bench voice */

function benchBeats({ round, side, text, a, lenses, scores, rand, caseData, isLast }) {
  const beats = []
  const quote = pullQuote(text, 13)
  const other = side === 'petitioner' ? 'respondent' : 'petitioner'
  const benchLens = lenses.find((l) => l.id === (round === 1 ? 'maintainability' : round === 2 ? 'relief' : 'urgency')) || lenses[0]

  const shuffle = (arr) => arr.slice().sort(() => rand() - 0.5)
  const lensQs = shuffle(lenses.flatMap((l) => l.judge?.questions || []))

  if (round === 1) {
    if (!a.articles.length && !a.sections.length) {
      beats.push({
        actor: 'bench',
        kind: 'question',
        text: 'Before you develop that — which provision of law am I being asked to apply? Name it, and then tell me what it says.',
      })
    } else if (quote) {
      beats.push({
        actor: 'bench',
        kind: 'question',
        text: `You open with “${quote}”. I want the foundation for that, not the conclusion. Where in the record does it begin?`,
      })
    }
    beats.push({
      actor: 'bench',
      kind: 'question',
      text: lensQs[0] || 'Learned counsel, what is the source of the right you assert, and where does the cause of action arise?',
    })
  }

  if (round === 2) {
    if (!a.authorityCount) {
      beats.push({
        actor: 'bench',
        kind: 'question',
        text: 'You have given me principle without a single authority. Mr. Counsel, this Court does not decide on the strength of conviction. What do you rely on?',
      })
    } else {
      const name = a.caseNames[0] || a.reports[0] || 'that decision'
      beats.push({
        actor: 'bench',
        kind: 'question',
        text: `You cite ${name}. State the proposition in one sentence, and then tell me why it applies to these facts rather than to some other set.`,
      })
    }
    if (!a.recordRefs.length) {
      beats.push({
        actor: 'bench',
        kind: 'question',
        text: 'Take me to the document. Not to your note on the document — to the exhibit, and to the page.',
      })
    }
    beats.push({
      actor: 'bench',
      kind: 'question',
      text: lensQs[1] || 'Is there any disputed question of fact that would require evidence? If so, this is not the stage for it.',
    })
  }

  if (round === 3) {
    beats.push({
      actor: 'bench',
      kind: 'question',
      text: 'Assume I am with you on the merits. What is the smallest order I can pass today that preserves the position until the final hearing — and what do you offer in return?',
    })
    beats.push({
      actor: 'bench',
      kind: 'question',
      text:
        scores.responsiveness < 55
          ? 'You have been arguing for three rounds. You have not yet told me what relief you want in words I can put in an operative paragraph.'
          : 'Put your prayer in a form I can dictate. One sentence, capable of being obeyed.',
    })
  }

  // The Bench's reaction to the quality of the submission, placed last so it
  // reads as the closing observation of the round.
  let reaction
  if (scores.grounding < 45) {
    reaction = isLast
      ? `For the record: the submission of the ${side} is noted, but it is not anchored to the statute or to the record. An argument of that quality does not carry an interim order.`
      : `For the record: the submission of the ${side} is noted, but it is not yet anchored to the statute or to the record. I will hear you on that in the next round.`
  } else if (scores.structure < 50) {
    reaction = 'I have the substance. I do not have the shape. Take the point, support it, stop — and do that three times rather than once at length.'
  } else if (scores.responsiveness > 75 && scores.grounding > 70) {
    reaction = `That was a proper submission. It answered the question that was asked. ${!isLast ? 'Continue, and keep the record references coming.' : 'The Court has your prayer.'}`
  } else {
    reaction = `Noted. ${benchLens?.label ? `The Court is mindful of the ${benchLens.label.toLowerCase()} question.` : ''} Proceed.`.trim()
  }
  beats.push({ actor: 'bench', kind: 'note', text: reaction })

  return beats
}

function opposingBeats({ side, text, lenses, rand, caseData }) {
  const other = side === 'petitioner' ? 'respondent' : 'petitioner'
  const pool = lenses.filter((l) => l[other]?.arguments?.length)
  const lens = pick(pool, rand) || lenses[0]
  const arg = pick(lens?.[other]?.arguments || [], rand)
  const quote = pullQuote(text, 11)

  const openers = [
    'With respect, my learned friend\u2019s submission assumes the very fact in issue.',
    'My learned friend has argued policy. The Court is concerned with power.',
    'If I may take the shortest route through what has just been said —',
    'I do not propose to repeat myself. One point only, and it is dispositive.',
    'The submission is eloquent. It is also unsupported by the document it invokes.',
  ]
  const opener = pick(openers, rand)
  const tie = quote ? ` On “${quote}” — the record says otherwise.` : ''
  const text2 = arg ? `${opener} ${arg.h}: ${arg.t}${tie}` : `${opener}${tie} The burden rests where the statute placed it.`
  return [{ actor: 'opposing', kind: 'rebuttal', text: text2 }]
}

function witnessBeats({ caseData, lenses, rand, round }) {
  const panel = caseData?.witnesses || []
  const w = panel.length ? panel[(round - 1) % panel.length] : null
  const lens = lenses[Math.floor(rand() * Math.max(1, lenses.length))] || lenses[0]
  if (w && w.lines?.length) {
    const line = w.lines[Math.min(round - 1, w.lines.length - 1)]
    return [
      {
        actor: 'witness',
        kind: 'testimony',
        text: `“${line}”`,
        witnessId: w.id,
        witnessName: w.name,
      },
    ]
  }
  return [
    {
      actor: 'witness',
      kind: 'testimony',
      text: `“${lens?.witness?.notes?.[0] || 'I can speak only to what I have seen and recorded.'}”`,
      witnessName: 'PW-1 — deponent',
    },
  ]
}

function procedureBeats({ round, side, a, lenses, scores, elapsed, isLast }) {
  const notes = lenses.flatMap((l) => l.procedure?.notes || [])
  const note = notes[(round * 2) % Math.max(1, notes.length)] || 'The file is in order for this round.'
  const cues = [
    `For the record — ${side} counsel, round ${round} of 3, concluded at ${elapsed}. ${note}`,
    `The Court officer notes that ${side === 'petitioner' ? 'the petition' : 'the reply'} is complete for this stage. ${note}`,
    `Round ${round} closed. ${note}`,
  ]
  const reserve =
    scores.grounding < 55
      ? isLast
        ? 'Counsel is invited to place the statutory provision and the exhibit marks on an additional affidavit before the matter is taken up further.'
        : 'Counsel is invited to place the statutory provision and the exhibit marks on an additional affidavit before the next round.'
      : 'No office objection is recorded.'
  return [{ actor: 'procedure', kind: 'cue', text: `${cues[Math.min(round - 1, 2)]} ${reserve}` }]
}

/* ------------------------------------------------------------- public API */

export function runRound({ round, side, text, caseData, lenses, elapsedLabel = 'the appointed hour', prevBench = '', rounds = 3 }) {
  const isLast = round >= rounds
  const a = analyzeSubmission(text)
  const rand = mulberry32(hashString(text + round + side))

  // Did counsel answer the question the Bench actually asked last round?
  let answeredBench
  if (prevBench) {
    const qTerms = new Set(prevBench.toLowerCase().match(/[a-z]{5,}/g) || [])
    const overlap = a.topTerms.filter((t) => qTerms.has(t)).length
    answeredBench = overlap > 0
  }

  const scores = scoreSubmission(a, { answeredBench })
  const beats = [
    ...benchBeats({ round, side, text, a, lenses, scores, rand, caseData, isLast }),
    ...opposingBeats({ side, text, lenses, rand, caseData }),
    ...witnessBeats({ caseData, lenses, rand, round }),
    ...procedureBeats({ round, side, a, lenses, scores, elapsed: elapsedLabel, isLast }),
  ]

  const consolidated = ['structure', 'grounding', 'responsiveness', 'poise'].reduce((acc, k) => acc + scores[k], 0) / 4

  return {
    beats,
    scores,
    analysis: a,
    consolidated: Math.round(consolidated),
    summary: buildSummary({ round, side, scores, a, rand }),
  }
}

function buildSummary({ round, side, scores, a, rand }) {
  const best = Object.entries(scores)
    .filter(([k]) => k !== 'notes')
    .sort((x, y) => y[1] - x[1])[0]
  const worst = Object.entries(scores)
    .filter(([k]) => k !== 'notes')
    .sort((x, y) => x[1] - y[1])[0]
  const label = { structure: 'structure', grounding: 'grounding', responsiveness: 'responsiveness', poise: 'poise' }
  const obs = [
    `Strongest in ${label[best[0]]} (${best[1]}).`,
    `Weakest in ${label[worst[0]]} (${worst[1]}).`,
    a.authorityCount ? `${a.authorityCount} authorit${a.authorityCount === 1 ? 'y' : 'ies'} deployed.` : 'No authority deployed.',
    a.recordRefs.length ? `${a.recordRefs.length} reference${a.recordRefs.length === 1 ? '' : 's'} to the record.` : 'No reference to the record.',
  ]
  return obs.join(' ')
}

/* --------------------------------------------------- the Court's inclination */

export function benchInclination(roundResults) {
  const all = roundResults.filter(Boolean)
  if (!all.length) return { leaning: 'Undecided', note: 'The Bench has not yet heard argument.' }
  const avg = all.reduce((s, r) => s + r.consolidated, 0) / all.length
  const g = all.reduce((s, r) => s + r.scores.grounding, 0) / all.length
  const rs = all.reduce((s, r) => s + r.scores.responsiveness, 0) / all.length
  if (avg >= 76 && g >= 70)
    return {
      leaning: 'Persuaded on the material',
      note: 'The Bench has the provision, the document and the answer. If the prayer is properly framed, an order in your terms is arguable.',
    }
  if (avg >= 62)
    return {
      leaning: 'Open, but unfinished',
      note: 'The Court is with you on one limb and against you on another. Identify which, and argue that one properly.',
    }
  if (rs < 50)
    return {
      leaning: 'Not engaged',
      note: 'The Bench is not refusing you; it is not following you. Rebuild the submission around the question actually asked.',
    }
  return {
    leaning: 'Presently unpersuaded',
    note: 'Principle without provision rarely moves a court. Return to the statute and to the record, and drop everything that is not load-bearing.',
  }
}
