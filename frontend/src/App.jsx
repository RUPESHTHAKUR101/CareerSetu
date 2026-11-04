import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import BackButton from './components/BackButton'
import Header from './components/Header'
import { RequireAuth } from './components/ui'
import { jumpToTop, scrollToId, startSmoothScroll } from './smoothScroll'
import Chat from './pages/Chat'
import { ConfirmSkills, Onboarding, PickRole, Start } from './pages/Flow'
import { Applications, JobDetail, Jobs } from './pages/Jobs'
import { Drafts } from './pages/Drafts'
import { Interview } from './pages/Interview'
import { History, Settings } from './pages/Other'
import { Officer, OfficerOpenings, OfficerStudents } from './pages/Officer'
import { Progress } from './pages/Progress'
import { LanguagePick, Landing, Login, Signup } from './pages/Public'
import { Latest, Roadmap, Score } from './pages/Results'

// The browser tab says which page this is. Matched on the first part of the path, so /jobs/123 counts as /jobs.
const TITLES = { language: 'pick.title', signup: 'auth.signup_title', login: 'auth.login_title', onboarding: 'onboarding.title', confirm: 'confirm.title',
  role: 'role.title', score: 'score.title', roadmap: 'roadmap.title', chat: 'chat.title', jobs: 'jobs.title', history: 'history.title', officer: 'officer.title' }

const student = (el) => <RequireAuth role={['student']}>{el}</RequireAuth>

export default function App() {
  const { pathname, hash } = useLocation()
  const { t, i18n } = useTranslation()
  useEffect(() => {
    const key = TITLES[pathname.split('/')[1]]
    document.title = key ? `${t(key)} · ${t('app.name')}` : t('app.name')
  }, [pathname, i18n.language, t])
  // A new page starts at the top; a link like /#how goes to its section instead.
  useEffect(() => startSmoothScroll(), [])
  useEffect(() => {
    if (hash) scrollToId(hash.slice(1))
    else jumpToTop()
  }, [pathname, hash])
  return (
<<<<<<< HEAD
    <div className="min-h-screen bg-canvas text-fg">
      <Header />
      {/* The opening page runs edge to edge under the floating nav pill (its height is pulled back here) and sets its own width. */}
      <main id="main" tabIndex={-1} className={pathname === '/' ? '-mt-[68px] focus:outline-none sm:-mt-20' : 'mx-auto max-w-6xl px-4 py-4 focus:outline-none sm:py-6'}>
        <BackButton />
        {/* The key restarts the fade each time the page changes. */}
        <div key={pathname} className="page-enter">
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
        </div>
      </main>
    </div>
=======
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
>>>>>>> parent of f7d4fd6 (Resume library, FreeHire live jobs, faster parsing and scoring, bug fixes)
  )
}
