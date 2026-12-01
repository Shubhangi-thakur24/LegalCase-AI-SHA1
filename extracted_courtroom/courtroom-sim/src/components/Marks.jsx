// ---------------------------------------------------------------------------
// Hairline marks. Every icon is drawn with a single-weight stroke so the
// interface reads like a drafted plate rather than a set of app glyphs.
// ---------------------------------------------------------------------------

const base = {
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.2,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
  'aria-hidden': true,
}

export const ScalesMark = (p) => (
  <svg {...base} {...p}>
    <path d="M12 3.2v16.4M7.6 20h8.8" />
    <path d="M4 6.6h16" />
    <circle cx="12" cy="4.4" r="1.3" />
    <path d="M4 6.6 1.9 11.4a2.4 2.4 0 0 0 4.2 0L4 6.6ZM20 6.6l-2.1 4.8a2.4 2.4 0 0 0 4.2 0L20 6.6Z" />
    <path d="M1.9 11.4h4.2M17.9 11.4h4.2" />
  </svg>
)

export const MarkPetitioner = (p) => (
  <svg {...base} {...p}>
    <path d="M5 19.5h14" />
    <path d="M7.5 19.5V9l4.5-4 4.5 4v10.5" />
    <path d="M10.4 13.2h3.2M10.4 16.2h3.2" />
  </svg>
)

export const MarkRespondent = (p) => (
  <svg {...base} {...p}>
    <path d="M4 5h16" />
    <path d="M6.5 5v14.5h11V5" />
    <path d="M9.4 9.2h5.2M9.4 12.6h5.2M9.4 16h3.2" />
  </svg>
)

export const MarkBench = (p) => (
  <svg {...base} {...p}>
    <path d="M3.4 9.6h17.2" />
    <path d="M4.8 9.6V20M19.2 9.6V20" />
    <path d="m10.2 6.4 3.8-1.6 1.5 3.5-3.8 1.6z" />
    <path d="M13.6 8.1 9 4.9" />
    <path d="M6.4 12.6h11.2" />
  </svg>
)

export const MarkProcedure = (p) => (
  <svg {...base} {...p}>
    <path d="M6 3.4h8.4L18 7v13.6H6z" />
    <path d="M14 3.6V7.4h3.8" />
    <path d="M8.8 11h6.2M8.8 14h6.2M8.8 17h3.4" />
  </svg>
)

export const MarkWitness = (p) => (
  <svg {...base} {...p}>
    <circle cx="12" cy="7.4" r="2.7" />
    <path d="M6.6 20.2c0-3.1 2.4-5.4 5.4-5.4s5.4 2.3 5.4 5.4" />
    <path d="M4 12.4c1.4-1 1.4-3 1.4-3M20 12.4c-1.4-1-1.4-3-1.4-3" />
  </svg>
)

export const MarkMic = (p) => (
  <svg {...base} {...p}>
    <rect x="9.2" y="3" width="5.6" height="10" rx="2.8" />
    <path d="M5.6 11.4a6.4 6.4 0 0 0 12.8 0M12 17.8V21M9 21h6" />
  </svg>
)

export const MarkMicOff = (p) => (
  <svg {...base} {...p}>
    <path d="M9.2 5.4a2.8 2.8 0 0 1 5.6.4v4M9.2 9.4v.8a2.8 2.8 0 0 0 4.6 2.2" />
    <path d="M5.6 11.4a6.4 6.4 0 0 0 9.6 5.5M12 17.8V21M9 21h6" />
    <path d="m3.6 3.6 16.8 16.8" />
  </svg>
)

export const MarkRec = (p) => (
  <svg {...base} {...p}>
    <rect x="2.8" y="6.4" width="12.4" height="11.2" rx="1.4" />
    <path d="m15.2 11 5.2-2.8v7.6L15.2 13z" />
    <circle cx="9" cy="12" r="3.1" />
  </svg>
)

export const MarkStop = (p) => (
  <svg {...base} {...p}>
    <rect x="5.4" y="5.4" width="13.2" height="13.2" rx="1.2" />
  </svg>
)

export const MarkPlay = (p) => (
  <svg {...base} {...p}>
    <path d="M8 5.4 18.4 12 8 18.6z" />
  </svg>
)

export const MarkDownload = (p) => (
  <svg {...base} {...p}>
    <path d="M12 3.6v11.2M7.6 10.8 12 15.2l4.4-4.4" />
    <path d="M4.6 18.4v1.4h14.8v-1.4" />
  </svg>
)

export const MarkClock = (p) => (
  <svg {...base} {...p}>
    <circle cx="12" cy="12" r="8.4" />
    <path d="M12 7.4V12l3.4 2" />
  </svg>
)

export const MarkBook = (p) => (
  <svg {...base} {...p}>
    <path d="M4 4.6h6.2A2 2 0 0 1 12 6.4v13a2 2 0 0 0-1.8-1.2H4z" />
    <path d="M20 4.6h-6.2A2 2 0 0 0 12 6.4v13a2 2 0 0 1 1.8-1.2H20z" />
  </svg>
)

export const MarkCheck = (p) => (
  <svg {...base} {...p}>
    <path d="m4.6 12.6 4.8 4.8L19.4 7" />
  </svg>
)

export const MarkCross = (p) => (
  <svg {...base} {...p}>
    <path d="m6 6 12 12M18 6 6 18" />
  </svg>
)

export const MarkArrow = (p) => (
  <svg {...base} {...p}>
    <path d="M4.6 12h14.2M13.4 6.6 18.8 12l-5.4 5.4" />
  </svg>
)

export const MarkBack = (p) => (
  <svg {...base} {...p}>
    <path d="M19.4 12H5.2M10.6 6.6 5.2 12l5.4 5.4" />
  </svg>
)

export const MarkGavel = (p) => (
  <svg {...base} {...p}>
    <path d="m4.4 19.6 8.2-8.2" />
    <path d="m10.2 4.6 7.2 7.2M8.6 6.2l7.2 7.2" />
    <path d="m7.8 8.4 3.4-3.4 6.2 6.2-3.4 3.4z" />
  </svg>
)

export const MarkExpand = (p) => (
  <svg {...base} {...p}>
    <path d="M9 3.6H3.6V9M15 3.6h5.4V9M9 20.4H3.6V15M15 20.4h5.4V15" />
  </svg>
)

export const MarkSound = (p) => (
  <svg {...base} {...p}>
    <path d="M4 9.4h3.4L12 5.6v12.8L7.4 14.6H4z" />
    <path d="M15.4 9.2a4 4 0 0 1 0 5.6M18 6.6a7.6 7.6 0 0 1 0 10.8" />
  </svg>
)

export const MarkSoundOff = (p) => (
  <svg {...base} {...p}>
    <path d="M4 9.4h3.4L12 5.6v12.8L7.4 14.6H4z" />
    <path d="m15.6 9.8 5 4.4M20.6 9.8l-5 4.4" />
  </svg>
)

export const AGENT_MARKS = {
  petitioner: MarkPetitioner,
  respondent: MarkRespondent,
  judge: MarkBench,
  procedure: MarkProcedure,
  witness: MarkWitness,
}
