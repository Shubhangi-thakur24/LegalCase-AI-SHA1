import React, { createContext, useContext, useMemo, useReducer } from 'react'

const initialState = {
  stage: 1,
  caseData: null,
  caseKind: null,
  analysis: null,
  side: null,
  config: { rounds: 3, roundSeconds: 180, voiceEnabled: true, voiceURI: '', voiceRate: 0.95 },
  oath: { accepted: false, on: null, name: '' },
  session: {
    started: false,
    roundIndex: 1,
    results: [],
    transcript: [],
    finished: false,
    startedAt: null,
    endedAt: null,
  },
  recording: null,
  analysisVersion: 0,
}

function reducer(state, action) {
  switch (action.type) {
    case 'SET_CASE':
      return {
        ...state,
        caseData: action.caseData,
        caseKind: action.caseKind,
        analysis: null,
        session: initialState.session,
        oath: initialState.oath,
        recording: null,
        stage: 2,
      }

    case 'SET_ANALYSIS':
      return { ...state, analysis: action.analysis, analysisVersion: state.analysisVersion + 1 }

    case 'SET_SIDE':
      return { ...state, side: action.side }

    case 'SET_CONFIG':
      return { ...state, config: { ...state.config, ...action.patch } }

    case 'SET_OATH':
      return { ...state, oath: { ...state.oath, ...action.patch } }

    case 'START_SESSION':
      return {
        ...state,
        stage: 4,
        session: {
          ...initialState.session,
          started: true,
          startedAt: Date.now(),
          transcript: action.transcript || [],
        },
      }

    case 'ADD_ENTRIES':
      return {
        ...state,
        session: { ...state.session, transcript: [...state.session.transcript, ...action.entries] },
      }

    case 'SET_ROUND_RESULT': {
      const results = [...state.session.results]
      results[action.round - 1] = action.result
      return { ...state, session: { ...state.session, results } }
    }

    case 'NEXT_ROUND':
      return { ...state, session: { ...state.session, roundIndex: action.round } }

    case 'SET_RECORDING':
      return { ...state, recording: action.recording }

    case 'FINISH':
      return {
        ...state,
        stage: 5,
        session: { ...state.session, finished: true, endedAt: Date.now() },
      }

    case 'GOTO':
      return { ...state, stage: action.stage }

    case 'RESTART_HEARING':
      return {
        ...state,
        stage: 3,
        session: initialState.session,
        recording: null,
      }

    case 'NEW_MATTER':
      return { ...initialState }

    default:
      return state
  }
}

const StoreContext = createContext(null)

export function StoreProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initialState)
  const value = useMemo(() => ({ state, dispatch }), [state])
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}

export function useStore() {
  const ctx = useContext(StoreContext)
  if (!ctx) throw new Error('useStore must be used inside StoreProvider')
  return ctx
}

export const STAGES = [
  { n: 1, key: 'intake', label: 'Intake' },
  { n: 2, key: 'analysis', label: 'Analysis' },
  { n: 3, key: 'session', label: 'Role & Oath' },
  { n: 4, key: 'court', label: 'Courtroom' },
  { n: 5, key: 'report', label: 'Evaluation' },
]
