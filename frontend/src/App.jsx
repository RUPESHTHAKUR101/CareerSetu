import { Navigate, Route, Routes } from 'react-router-dom'
import Header from './components/Header'
import { RequireAuth } from './components/ui'
import Chat from './pages/Chat'
import { ConfirmSkills, Onboarding, PickRole, Start } from './pages/Flow'
import { JobDetail, Jobs } from './pages/Jobs'
import { History, Officer } from './pages/Other'
import { LanguagePick, Landing, Login, Signup } from './pages/Public'
import { Latest, Roadmap, Score } from './pages/Results'

const student = (el) => <RequireAuth role={['student']}>{el}</RequireAuth>

export default function App() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Header />
      <main id="main" className="mx-auto max-w-6xl px-4 py-6 sm:py-8">
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/language" element={<LanguagePick />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/login" element={<Login />} />
          <Route path="/start" element={student(<Start />)} />
          <Route path="/onboarding" element={student(<Onboarding />)} />
          <Route path="/confirm" element={student(<ConfirmSkills />)} />
          <Route path="/role" element={student(<PickRole />)} />
          <Route path="/score" element={student(<Latest kind="score" />)} />
          <Route path="/score/:id" element={student(<Score />)} />
          <Route path="/roadmap" element={student(<Latest kind="roadmap" />)} />
          <Route path="/roadmap/:id" element={student(<Roadmap />)} />
          <Route path="/chat" element={student(<Chat />)} />
          <Route path="/jobs" element={student(<Jobs />)} />
          <Route path="/jobs/:id" element={student(<JobDetail />)} />
          <Route path="/history" element={student(<History />)} />
          <Route path="/officer" element={<RequireAuth role={['placement_officer', 'admin']}><Officer /></RequireAuth>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  )
}
