import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AppShell, AuthLayout, PublicLayout } from './components/Shell'
import { RequireAuth } from './components/ui'
import Chat from './pages/Chat'
import { CareerDetail, Careers } from './pages/Careers'
import { Dashboard } from './pages/Dashboard'
import { Explore } from './pages/Explore'
import { ConfirmSkills, Onboarding, PickRole, Start } from './pages/Flow'
import { Applications, JobDetail, Jobs } from './pages/Jobs'
import { Drafts } from './pages/Drafts'
import { Interview } from './pages/Interview'
import { History, Settings } from './pages/Other'
import { Officer, OfficerOpenings, OfficerStudents } from './pages/Officer'
import { Progress } from './pages/Progress'
import { LanguagePick, Landing, Login, Signup } from './pages/Public'
import { Latest, Roadmap, Score } from './pages/Results'

const STUDENT = ['student']
const OFFICER = ['placement_officer', 'admin']

export default function App() {
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo({ top: 0, behavior: 'instant' }) }, [pathname])
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route path="/" element={<Landing />} />
      </Route>
      <Route element={<AuthLayout />}>
        <Route path="/language" element={<LanguagePick />} />
        <Route path="/signup" element={<Signup />} />
        <Route path="/login" element={<Login />} />
      </Route>
      <Route element={<RequireAuth><AppShell /></RequireAuth>}>
        <Route path="/start" element={<RequireAuth role={STUDENT}><Start /></RequireAuth>} />
        <Route path="/dashboard" element={<RequireAuth role={STUDENT}><Dashboard /></RequireAuth>} />
        <Route path="/onboarding" element={<RequireAuth role={STUDENT}><Onboarding /></RequireAuth>} />
        <Route path="/confirm" element={<RequireAuth role={STUDENT}><ConfirmSkills /></RequireAuth>} />
        <Route path="/role" element={<RequireAuth role={STUDENT}><PickRole /></RequireAuth>} />
        <Route path="/explore" element={<RequireAuth role={STUDENT}><Explore /></RequireAuth>} />
        <Route path="/careers" element={<RequireAuth role={STUDENT}><Careers /></RequireAuth>} />
        <Route path="/careers/:id" element={<RequireAuth role={STUDENT}><CareerDetail /></RequireAuth>} />
        <Route path="/progress" element={<RequireAuth role={STUDENT}><Progress /></RequireAuth>} />
        <Route path="/score" element={<RequireAuth role={STUDENT}><Latest kind="score" /></RequireAuth>} />
        <Route path="/score/:id" element={<RequireAuth role={STUDENT}><Score /></RequireAuth>} />
        <Route path="/roadmap" element={<RequireAuth role={STUDENT}><Latest kind="roadmap" /></RequireAuth>} />
        <Route path="/roadmap/:id" element={<RequireAuth role={STUDENT}><Roadmap /></RequireAuth>} />
        <Route path="/chat" element={<RequireAuth role={STUDENT}><Chat /></RequireAuth>} />
        <Route path="/interview" element={<RequireAuth role={STUDENT}><Interview /></RequireAuth>} />
        <Route path="/jobs" element={<RequireAuth role={STUDENT}><Jobs /></RequireAuth>} />
        <Route path="/jobs/:id" element={<RequireAuth role={STUDENT}><JobDetail /></RequireAuth>} />
        <Route path="/applications" element={<RequireAuth role={STUDENT}><Applications /></RequireAuth>} />
        <Route path="/drafts" element={<RequireAuth role={STUDENT}><Drafts /></RequireAuth>} />
        <Route path="/history" element={<RequireAuth role={STUDENT}><History /></RequireAuth>} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/officer" element={<RequireAuth role={OFFICER}><Officer /></RequireAuth>} />
        <Route path="/officer/openings" element={<RequireAuth role={OFFICER}><OfficerOpenings /></RequireAuth>} />
        <Route path="/officer/students" element={<RequireAuth role={OFFICER}><OfficerStudents /></RequireAuth>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
