# Sadar Adalat — a 3D Indian courtroom simulator for argument practice

A rehearsal chamber. You take a brief, read five independent analyses of it, choose a side,
affirm on the Bhagavad Gītā, and then argue three rounds in a rendered courtroom while the
Bench, opposing counsel, a court officer and a witness answer you. Everything is recorded,
transcribed and marked.

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # production bundle in dist/
```

Node 20+. React 19 + three.js. No API keys, no backend, no network calls at runtime.

---

## The five stages

**1 · Case intake.** Three matters drawn from ordinary Indian court business —
a writ against a prior-sanction condition on publication (Art. 226, Part III),
a s. 9 application against a first-demand bank guarantee, and a title suit with an
O. XXXIX injunction application — plus a blank form for your own facts, forum, relief
and provisions. The right-hand panel is the file itself: parties, subject, numbered
facts, prayers, statutes, exhibit marks and witnesses.

**2 · Parallel agent analysis.** Five briefs are produced from the same record:

| Agent | Institutional position |
| --- | --- |
| Petitioner Counsel | Advancing the case in chief |
| Respondent Counsel | Resisting and narrowing |
| Presiding Judge | Testing both sides |
| Hearing & Procedure | Guarding the process |
| Witness | Speaking to the record |

Each returns key issues, submissions, risks and procedural/evidentiary notes. The
petitioner and the respondent are given the same facts and asked to reach opposite
conclusions — which is the only honest way to prepare.

**3 · Role, session and oath.** Choose petitioner or respondent (the machine takes the
other side), set one to three rounds and the time on your feet, and configure the browser
voice that will read the Bench and counsel aloud. Before entering, the sitting takes an
affirmation on the Bhagavad Gītā 17.15 — the verse on the austerity of speech: *speech
that does not agitate, that is truthful, agreeable and beneficial*.

**4 · Courtroom and recording.** A rendered chamber: dais and bench, bar tables, witness
box, the well of the court and the gallery. You move your advocate at the bar with WASD
or the on-screen pad, within chamber bounds. Each round you submit (type or dictate) an
argument; the Bench interrupts with questions aimed at what you actually wrote, opposing
counsel answers from its own brief, the procedure officer records the round and the
witness is examined. Capture runs on camera and microphone, degrading to audio-only and
then to a transcript-only sitting if permission is refused — never failing silently.

**5 · Evaluation.** A weighted rubric across structure and framing, statutory and factual
grounding, bench responsiveness, and advocacy poise; round-by-round scores; the Bench's
inclination; what to keep and what to lose; a five-part rehearsal plan; the full record;
and playback of the recording with download (or download of the transcript).

---

## How the reasoning works

There is no LLM call in this build. The analysis is a deterministic, on-device engine, and
it is worth being precise about what that means.

**The lens library** (`src/data/lenses.js`) holds 20 units of legal reasoning — free
expression, equality, proportionality, writ jurisdiction and alternative remedy,
arbitration and interim measures, the bank-guarantee fraud exception, breach and
causation, the three-fold injunction test, title and possession, adverse possession,
registration and stamping, service and eligibility, natural justice and reasoned orders,
and a base spine of maintainability, limitation, pleadings, evidence, relief and urgency.
Each lens carries content written from four institutional positions plus a witness note.

**Scoping.** The record is first classified — writ, arbitration application, civil suit or
criminal — and each lens declares the fields it belongs to (`domain`). A s. 9 application
therefore never receives argument about Art. 19(1)(a), and a writ petition never receives
the O. XXXIX rules. Inside its field, every lens is scored against the record by regex
weight and hit count; the top nine form the spine of the analysis.

**Divergence.** The two counsel briefs draw from the same lens set but take the
`petitioner` and `respondent` faces of each lens, so the arguments are genuinely opposed
rather than paraphrased.

**The hearing** (`src/engine/rounds.js`) parses each submission for citations, section and
article references, exhibit marks, signposting, absolutes, fillers, courtesy and length,
then chooses its questions from that parse: no provision named, no authority cited, no
reference to the record, an overstatement to be tested, or a quoted fragment of your own
sentence thrown back at you. Round three assumes you have won and asks for the smallest
order the Court can pass today.

**Swapping in a live model.** `buildAnalysis()` in `src/engine/agents.js` is the single
seam: it takes the case record and returns `{ agents, lenses, proceeding }`. Replace its
body with a call to your model and keep the shape, and every stage downstream — hearing,
evaluation, UI — works unchanged. The lens library doubles as a prompt skeleton.

---

## Media behaviour

| Capability | Preferred | Fallback |
| --- | --- | --- |
| Recording | camera + microphone (WebM/VP9, MP4 where offered) | microphone only → transcript-only sitting, with the reason stated in the panel and a retry |
| Voice | `speechSynthesis`, voice list filtered to en-IN / en-GB / en-US / hi-IN | silent hearing, transcript only |
| Dictation | `SpeechRecognition` continuous with interim results | typed submission, identical evaluation |

Nothing is uploaded. Recordings live in a blob URL for the session; download writes the file
to your machine.

---

## The chamber

`src/three/chamber.js` — one room, low-poly, drawn with hairline edges rather than texture:
oak-brown floor and rug, a raised dais with a hairline emblem, brass-topped bench, bar
tables, a balustraded witness box, gallery benches with seated silhouettes, pilasters,
pendant lamps and warm point lighting.

- **Move** — W A S D or arrow keys, or the on-screen pad. Clamped to the well of the court,
  with the tables and rostrum as obstacles.
- **Look** — drag to orbit, wheel to zoom, or take one of six fixed shots: Chamber, At the
  bar, The Bench, From the dais, Oblique, Plan.
- **Who is speaking** — a brass ring breathes under the counsel, the Bench or the witness as
  each beat lands.

---

## Design

Coffee brown `#2B1B12 / #3D271A / #5C3D28` against warm beige `#F6EFE4 / #EDE2D0 / #DFCBB0`,
with brass `#A98B5B` for rules and a single seal red `#8A2B1B` used only where something is
sworn, live or adverse.

Typography is editorial: a serif for headings, judgments and quotations; a sans at 10px with
0.2em tracking for the labels that act as marginalia. Numbers are set as `01`, `02` in the
margins of lists, facts and drills.

Icons are drawn as single-weight hairlines (`src/components/Marks.jsx`) — the scales, the
bench, the docket, the witness, the microphone — so the chrome reads like a drafted plate
rather than a set of app glyphs. A faint paper grain is generated inline as an SVG data URI,
so it survives a sandboxed frame.

---

## File map

```
src/
  App.jsx                 stage switch and shell
  store.jsx               reducer, session state, stage list
  data/presets.js         three matters + the custom template
  data/lenses.js          the lens library (analysis content)
  engine/analyze.js       haystacking, lens ranking, submission parsing
  engine/agents.js        the five briefs, proceeding detection
  engine/rounds.js        hearing beats and per-submission scoring
  engine/evaluate.js      rubric, banding, rehearsal plan
  lib/speech.js           speech synthesis and dictation
  lib/recorder.js         MediaRecorder with graceful fallbacks
  three/chamber.js        the 3D courtroom
  stages/                 Intake, Analysis, Session, Courtroom, Evaluation
  components/             Chrome (appbar, rail, footer), Marks (hairline icons)
  styles/global.css       the design system
```

---

## Two honest notes

The matters are illustrative exercises. Parties, statutes marked *[illustrative]* and
proceedings are fictional, even where they follow the form of real Indian pleading. Nothing
here is legal advice, and no simulated order binds anyone.

The evaluation measures the transcript, not you. It rewards provisions named, exhibits
cited, questions answered and sentences kept short — which is what a Bench rewards too, but
a high score here is a rehearsal note, not a certificate.
