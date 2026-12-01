import React, { useEffect } from 'react'
import './styles/sadar.css'
import { StoreProvider, useStore } from './store.jsx'
import { AppBar, Footer } from './components/Chrome.jsx'
import Intake from './stages/Intake.jsx'
import Analysis from './stages/Analysis.jsx'
import Session from './stages/Session.jsx'
import Courtroom from './stages/Courtroom.jsx'
import Evaluation from './stages/Evaluation.jsx'

function Shell() {
  const { state } = useStore()
  const { stage, caseData, analysis, side } = state

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [stage])

  let view = null
  if (stage === 1 || !caseData) view = <Intake />
  else if (stage === 2) view = <Analysis />
  else if (stage === 3) view = analysis ? <Session /> : <Analysis />
  else if (stage === 4) view = analysis && side ? <Courtroom /> : analysis ? <Session /> : <Analysis />
  else if (stage === 5) view = <Evaluation />

  return (
    <div className={`sadar-root${stage === 4 ? ' in-court-shell' : ''}`}>
      <div className="app">
        {stage !== 4 ? <AppBar /> : null}
        <main className={`main${stage === 4 ? ' in-court' : ''}`}>{view}</main>
        {stage !== 4 ? <Footer /> : null}
      </div>
    </div>
  )
}

export default function App({ initialCaseId }) {
  return (
    <StoreProvider initialCaseId={initialCaseId}>
      <Shell />
    </StoreProvider>
  )
}
