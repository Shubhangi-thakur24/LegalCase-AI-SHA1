import React, { createContext, useContext, useEffect, useMemo, useReducer } from 'react'
import { casesApi } from '@/api/cases'
import { documentsApi } from '@/api/documents'
import { courtroomApi } from '@/api/courtroom'
import { mapBackendCaseToSadar } from './lib/caseAdapter.js'

const DEFAULT_VOICE_PREFS = {
  languagePreference: 'auto',
  accent: 'en-IN',
  voiceGender: 'female',
  voiceStyle: 'formal',
  speakingRate: 1.0,
  agentVoiceVariation: true,
  cameraEnabled: false,
}

const DEFAULT_PARTICIPANTS = {
  judge: true,
  opposing_counsel: true,
  witness: true,
  legal_research: true,
  court_clerk: true,
}

const initialState = {
  stage: 1,
  caseId: null,
  caseData: null,
  caseKind: null,
  documents: [],
  analysis: null,
  side: null,
  config: { rounds: 3, roundSeconds: 180, voiceEnabled: true, voiceURI: '', voiceRate: 1.0 },
  voicePreferences: DEFAULT_VOICE_PREFS,
  voiceCapabilities: null,
  participants: DEFAULT_PARTICIPANTS,
  oath: { accepted: false, on: null, name: '', mode: 'skipped' },
  backendSession: null,
  sessionHistory: [],
  hearingState: 'IDLE',
  chambersOpen: false,
  chambersNotes: '',
  attachedReferences: [],
  audioMuted: false,
  cameraEnabled: false,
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
        caseId: action.caseId ?? action.caseData?.caseId ?? null,
        caseData: action.caseData,
        caseKind: action.caseKind || 'custom',
        documents: action.documents ?? action.caseData?.documents ?? [],
        analysis: null,
        backendSession: null,
        hearingState: 'IDLE',
        attachedReferences: [],
        session: initialState.session,
        oath: initialState.oath,
        recording: null,
        stage: action.stage ?? 2,
      }

    case 'SET_CASE_ID':
      return { ...state, caseId: action.caseId }

    case 'SET_DOCUMENTS':
      return {
        ...state,
        documents: action.documents || [],
        caseData: state.caseData ? { ...state.caseData, documents: action.documents || [] } : state.caseData,
      }

    case 'SET_ANALYSIS':
      return { ...state, analysis: action.analysis, analysisVersion: state.analysisVersion + 1 }

    case 'SET_SIDE':
      return { ...state, side: action.side }

    case 'SET_CONFIG':
      return { ...state, config: { ...state.config, ...action.patch } }

    case 'SET_VOICE_PREFS':
      return { ...state, voicePreferences: { ...state.voicePreferences, ...action.patch } }

    case 'SET_VOICE_CAPS':
      return { ...state, voiceCapabilities: action.caps }

    case 'SET_PARTICIPANTS':
      return { ...state, participants: { ...state.participants, ...action.patch } }

    case 'SET_OATH':
      return { ...state, oath: { ...state.oath, ...action.patch } }

    case 'SET_BACKEND_SESSION':
      return { ...state, backendSession: action.session }

    case 'SET_SESSION_HISTORY':
      return { ...state, sessionHistory: action.sessions || [] }

    case 'SET_HEARING_STATE':
      return { ...state, hearingState: action.hearingState }

    case 'TOGGLE_CHAMBERS':
      return { ...state, chambersOpen: action.open ?? !state.chambersOpen }

    case 'SET_CHAMBERS_NOTES':
      return { ...state, chambersNotes: action.notes }

    case 'ATTACH_REFERENCE': {
      const ref = action.ref
      if (!ref?.id) return state
      const exists = state.attachedReferences.some((r) => r.id === ref.id)
      return {
        ...state,
        attachedReferences: exists ? state.attachedReferences : [...state.attachedReferences, ref],
      }
    }

    case 'REMOVE_REFERENCE':
      return {
        ...state,
        attachedReferences: state.attachedReferences.filter((r) => r.id !== action.id),
      }

    case 'SET_AUDIO_MUTED':
      return { ...state, audioMuted: !!action.muted }

    case 'SET_CAMERA_ENABLED':
      return { ...state, cameraEnabled: !!action.enabled }

    case 'START_SESSION':
      return {
        ...state,
        stage: 4,
        hearingState: action.hearingState || 'YOUR_TURN',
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

    case 'UPSERT_ENTRY': {
      const entry = action.entry
      if (!entry) return state
      const key = entry.messageId || entry.id
      const list = state.session.transcript
      const idx = list.findIndex((item) => (key && (item.messageId === key || item.id === key)))
      if (idx === -1) {
        return {
          ...state,
          session: { ...state.session, transcript: [...list, entry] },
        }
      }
      const next = [...list]
      next[idx] = {
        ...next[idx],
        ...entry,
        text: action.append ? `${next[idx].text || ''}${entry.text || ''}` : (entry.text ?? next[idx].text),
      }
      return { ...state, session: { ...state.session, transcript: next } }
    }

    case 'MARK_INTERRUPTED': {
      const targetId = action.messageId || action.turnId
      return {
        ...state,
        session: {
          ...state.session,
          transcript: state.session.transcript.map((item) => {
            if (targetId && (item.messageId === targetId || item.turnId === targetId)) {
              return { ...item, streaming: false, interrupted: true }
            }
            if (!targetId && item.streaming) {
              return { ...item, streaming: false, interrupted: true }
            }
            return item
          }),
        },
      }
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
        hearingState: 'ENDED',
        chambersOpen: false,
        backendSession: action.backendSession ?? state.backendSession,
        session: { ...state.session, finished: true, endedAt: Date.now() },
      }

    case 'GOTO':
      return { ...state, stage: action.stage }

    case 'RESTART_HEARING':
      return {
        ...state,
        stage: 3,
        backendSession: null,
        hearingState: 'IDLE',
        session: initialState.session,
        recording: null,
      }

    case 'NEW_MATTER':
      return {
        ...initialState,
        voicePreferences: state.voicePreferences,
        voiceCapabilities: state.voiceCapabilities,
      }

    default:
      return state
  }
}

const StoreContext = createContext(null)

export function StoreProvider({ initialCaseId, children }) {
  const [state, dispatch] = useReducer(reducer, { ...initialState, caseId: initialCaseId || null })

  useEffect(() => {
    let active = true
    courtroomApi
      .getVoiceStatus()
      .then((caps) => {
        if (!active || !caps) return
        dispatch({ type: 'SET_VOICE_CAPS', caps })
        if (caps.savedPreferences) {
          dispatch({ type: 'SET_VOICE_PREFS', patch: caps.savedPreferences })
        }
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!initialCaseId) return
    let active = true
    Promise.all([
      casesApi.get(initialCaseId),
      documentsApi.list(initialCaseId).catch(() => []),
      courtroomApi.listSessions(initialCaseId).catch(() => []),
    ])
      .then(([c, docs, sessions]) => {
        if (!active || !c) return
        const mapped = mapBackendCaseToSadar(c, docs)
        dispatch({
          type: 'SET_CASE',
          caseId: c.id,
          caseData: mapped,
          caseKind: 'backend',
          documents: mapped.documents,
          stage: 2,
        })
        dispatch({ type: 'SET_SESSION_HISTORY', sessions })
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [initialCaseId])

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
  { n: 3, key: 'session', label: 'Role & Voice' },
  { n: 4, key: 'court', label: 'Courtroom' },
  { n: 5, key: 'report', label: 'Evaluation' },
]
