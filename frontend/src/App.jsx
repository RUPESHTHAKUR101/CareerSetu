import { lazy, Suspense, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import BackButton from './components/BackButton'
import Disha from './components/Disha'
import Footer from './components/Footer'
import Header from './components/Header'
import Stepper from './components/Stepper'
import { Loading, RequireAuth } from './components/ui'
import { useAuth } from './auth'
import { jumpToTop, scrollToId, startSmoothScroll } from './smoothScroll'
import { ConfirmSkills, Onboarding, PickRole, Start } from './pages/Flow'
import { ForgotPassword, LanguagePick, Landing, Login, ResetPassword, Signup, VerifyEmail } from './pages/Public'
import { Profile } from './pages/Profile'

// Loaded when first opened, so the first visit stays fast.
const page = (load, name) => lazy(() => load().then((m) => ({ default: m[name] })))
const Chat = lazy(() => import('./pages/Chat'))
const JobDetail = page(() => import('./pages/Jobs'), 'JobDetail')
const Jobs = page(() => import('./pages/Jobs'), 'Jobs')
const History = page(() => import('./pages/Other'), 'History')
const Officer = page(() => import('./pages/Other'), 'Officer')
const Dashboard = page(() => import('./pages/Dashboard'), 'Dashboard')
const Explore = page(() => import('./pages/Explore'), 'Explore')
const SkillGap = page(() => import('./pages/SkillGap'), 'SkillGap')
const SkillGapIndex = page(() => import('./pages/SkillGap'), 'SkillGapIndex')
const Latest = page(() => import('./pages/Results'), 'Latest')
const Roadmap = page(() => import('./pages/Results'), 'Roadmap')
const Score = page(() => import('./pages/Results'), 'Score')

// The browser tab says which page this is. Matched on the first part of the path, so /jobs/123 counts as /jobs.
const TITLES = { language: 'pick.title', signup: 'auth.signup_title', login: 'auth.login_title', onboarding: 'onboarding.title', confirm: 'confirm.title',
  role: 'role.title', score: 'score.title', roadmap: 'roadmap.title', chat: 'chat.title', jobs: 'jobs.title', history: 'history.title', officer: 'officer.title',
  'verify-email': 'auth.verify_title', 'forgot-password': 'auth.forgot_title', 'reset-password': 'auth.reset_title', dashboard: 'nav.dashboard',
  profile: 'pf.title', explore: 'explore.title', gap: 'nav.gap' }

const student = (el) => <RequireAuth role={['student']}>{el}</RequireAuth>

export default function App() {
  const { pathname, hash } = useLocation()
  const { t, i18n } = useTranslation()
  const { user } = useAuth()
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
    <div className="min-h-screen bg-canvas text-fg">
      <Header />
      {/* The opening page runs edge to edge under the floating nav pill (its height is pulled back here) and sets its own width. */}
      <main id="main" tabIndex={-1} className={pathname === '/' ? '-mt-[68px] focus:outline-none sm:-mt-20' : 'mx-auto max-w-6xl px-4 pb-20 pt-4 focus:outline-none sm:pt-6'}>
        <BackButton />
        {/* The key restarts the fade each time the page changes. */}
        {user?.role === 'student' && <Stepper />}
        <div key={pathname} className="page-enter">
        <Suspense fallback={<Loading />}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/language" element={<LanguagePick />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/login" element={<Login />} />
          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route path="/dashboard" element={student(<Dashboard />)} />
          <Route path="/profile" element={student(<Profile />)} />
          <Route path="/explore" element={student(<Explore />)} />
          <Route path="/gap" element={student(<SkillGapIndex />)} />
          <Route path="/gap/:roleId" element={student(<SkillGap />)} />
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
        </Suspense>
        </div>
      </main>
      {/* Once, in the root layout, so every page ends with it. Outside <main> and any overflow-hidden wrapper. */}
      <Footer ctaHref={user ? '/start' : '/signup'} />
      <Disha />
    </div>
  )
}
