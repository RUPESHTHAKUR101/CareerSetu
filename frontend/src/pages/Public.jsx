import { Fragment, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { motion, useReducedMotion } from 'framer-motion'
import { ArrowRight, Play } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Button, ButtonLink, Card, checkboxClass, ErrorBox, Field, inputClass, linkClass, Notice, PageTitle } from '../components/ui'
import AssameseInput from '../components/AssameseInput'
import GoogleButton from '../components/GoogleButton'
import CareerJourney from '../components/CareerJourney'
import { scrollToId } from '../smoothScroll'
import { useHeroScroll } from '../useHeroScroll'

export function homeFor(user) {
  if (!user) return '/'
  if (user.email_verified === false) return '/verify-email'
  if (user.role !== 'student') return '/officer'
  return user.profile_completed ? '/dashboard' : '/start'
}

// The next section rises in as it scrolls into view. Opacity and movement only: they stay smooth, where blur would not.
const riseIn = {
  hidden: { opacity: 0, y: 30 },
  show: { opacity: 1, y: 0, transition: { type: 'spring', damping: 24, stiffness: 100 } },
}
const staggered = { hidden: {}, show: { transition: { staggerChildren: 0.1 } } }

function Reveal({ as = 'div', variants = riseIn, amount = 0.3, children, ...props }) {
  const reduce = useReducedMotion()
  const Tag = motion[as]
  return <Tag data-reveal initial={reduce ? false : 'hidden'} whileInView="show" viewport={{ once: true, amount }} variants={reduce ? undefined : variants} {...props}>{children}</Tag>
}

// Each word of the headline rises in turn. Splitting on spaces is safe in Assamese: conjuncts never contain one.
function HeroWords({ text, from = 0, className = '' }) {
  return text.split(' ').map((word, i) => (
    <Fragment key={word + i}>
      <span className={`hero-word ${className}`} style={{ '--d': `${100 + (from + i) * 50}ms` }}>{word}</span>{' '}
    </Fragment>
  ))
}

const FEATURE_ICONS = [
  <path key="1" d="M4 15a8 8 0 1 1 16 0M12 15l4-5" />,
  <path key="2" d="M4 5h9M8.5 3v2c0 4-2 7-4.5 8.5M6 9c1 2 3 3.5 6 4.5M13 21l4-9 4 9M14.5 18h5" />,
  <path key="3" d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z" />,
]

// Small previews built from the app's own styles, with sample values, one for each step.
function StepVisual({ n }) {
  const { t } = useTranslation()
  const shell = 'mt-3 rounded-lg border border-line bg-subtle p-3 text-xs text-muted'
  return (
    <div className={shell} aria-hidden="true">
      {n === 1 && <div className="flex items-center gap-2"><span className="rounded bg-accent px-1.5 py-0.5 font-semibold text-on-accent">PDF</span><span className="h-1.5 flex-1 rounded-full bg-tint"><span className="block h-1.5 w-2/3 rounded-full bg-accent" /></span></div>}
      {n === 2 && <div className="flex flex-wrap gap-1">{['Python', 'SQL', 'Excel'].map((x) => <span key={x} className="rounded-full border border-line bg-surface px-2 py-0.5 text-fg">{x}</span>)}</div>}
      {n === 3 && <div className="flex items-center gap-2"><svg viewBox="0 0 36 36" className="size-8 -rotate-90"><circle cx="18" cy="18" r="14" className="stroke-tint" strokeWidth="5" fill="none" /><circle cx="18" cy="18" r="14" className="stroke-accent" strokeWidth="5" fill="none" strokeDasharray="62 88" /></svg><span className="font-semibold tabular-nums text-fg">71/100</span></div>}
      {n === 4 && <div className="flex gap-1">{[1, 2, 3, 4].map((w) => <span key={w} className={`h-2 flex-1 rounded-full ${w === 1 ? 'bg-accent' : 'bg-tint'}`} />)}</div>}
      <p className="mt-1.5 opacity-80">{t('landing.sample')}</p>
    </div>
  )
}

// One career path at a time, under the headline. Stops on hover, and stays still for reduced motion.
const CAREERS = ['data', 'bank', 'apsc', 'tea', 'web', 'teacher']
function RotatingCareers() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  const [i, setI] = useState(0)
  const [paused, setPaused] = useState(false)
  useEffect(() => {
    if (reduce || paused) return undefined
    const id = setInterval(() => setI((x) => (x + 1) % CAREERS.length), 2600)
    return () => clearInterval(id)
  }, [reduce, paused])
  return (
    <p className="hero-rise mt-1 h-6 overflow-hidden text-sm font-semibold text-accent" onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <span key={CAREERS[i]} className="rotate-line">{t(`landing.career_${CAREERS[i]}`)}</span>
    </p>
  )
}

export function Landing() {
  const { t, i18n } = useTranslation()
  const { user, demo } = useAuth()
  const nav = useNavigate()
  const [demoBusy, setDemoBusy] = useState(false)
  const [demoErr, setDemoErr] = useState(null)
  const nextRef = useRef(null)
  const scroll = useHeroScroll(nextRef)
  const startTo = user ? homeFor(user) : '/language'
  // A private temporary student, so no demo password ships in this code and visitors never see each other's data.
  const startDemo = async () => {
    setDemoBusy(true); setDemoErr(null)
    try {
      await demo({ full_name: t('landing.demo_name'), preferred_lang: i18n.language })
      nav('/onboarding')
    } catch (ex) { setDemoErr(ex); setDemoBusy(false) }
  }
  // Scroll effects sit on the outer motion layers below. The entrance animations stay on the elements inside them.
  return (
    <div className={`relative overflow-x-clip ${scroll.quiet ? 'hero-quiet' : ''} ${scroll.covered ? 'hero-covered' : ''}`}>
      <section className="hero hero-pin relative flex min-h-screen flex-col overflow-hidden">
        <motion.div style={scroll.background} className="scroll-layer absolute inset-0" aria-hidden="true">
          <div className="hero-grid absolute inset-0" />
        </motion.div>
        <motion.div style={scroll.shade} className="scroll-layer pointer-events-none absolute inset-0 bg-hero-shade opacity-0" aria-hidden="true" />
        <div className="relative mx-auto flex w-full max-w-7xl flex-1 flex-col items-center px-6 pb-10 pt-28 text-center md:px-8 lg:px-12 lg:pt-32">
          <motion.div style={scroll.column} className="scroll-layer flex w-full flex-col items-center">
            <motion.div style={scroll.badge} className="scroll-layer">
              <a href="#how" onClick={(e) => { e.preventDefault(); scrollToId('how') }}
                className="hero-badge hero-rise group relative inline-flex h-8 items-center gap-2 rounded-full bg-tint px-3 text-on-tint">
                <span className="size-1.5 shrink-0 rounded-full bg-primary" aria-hidden="true" />
                {t('app.tagline')}
                <ArrowRight className="size-4 shrink-0 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden="true" />
              </a>
            </motion.div>
            <h1 className="hero-title mt-6 max-w-[880px] font-semibold text-fg">
              <motion.span style={scroll.line1} className="scroll-layer block"><HeroWords text={t('landing.title')} /></motion.span>
              <motion.span style={scroll.line2} className="scroll-layer block">
                <HeroWords text={t('landing.title_highlight')} from={t('landing.title').split(' ').length} className="hero-highlight" />
              </motion.span>
            </h1>
            <motion.div style={scroll.subtitle} className="scroll-layer">
              <p className="hero-subtitle hero-rise mt-5 max-w-[520px] text-muted" style={{ '--d': '500ms' }}>{t('landing.subtitle')}</p>
              <RotatingCareers />
            </motion.div>
            <motion.div style={scroll.actions} className="scroll-layer">
              <div className="hero-rise mt-1 flex flex-wrap justify-center gap-3" style={{ '--d': '650ms' }}>
                <ButtonLink to={startTo} className="hero-btn !h-12 !rounded-full px-6">
                  {t('landing.cta')}
                  <ArrowRight className="hero-btn-icon size-5" aria-hidden="true" />
                </ButtonLink>
                {!user && (
                  <Button variant="secondary" className="hero-btn !h-12 !rounded-full px-6" busy={demoBusy} onClick={startDemo}>
                    {!demoBusy && <Play className="hero-btn-play size-5 text-accent" aria-hidden="true" />}
                    {t('landing.demo')}
                  </Button>
                )}
              </div>
            </motion.div>
            {!user && (
              <motion.div style={scroll.note} className="scroll-layer">
                <div className="hero-note hero-rise mt-4 max-w-[720px] space-y-2" style={{ '--d': '800ms' }}>
                  <p className="text-muted">{t('landing.demo_hint')}</p>
                  <ErrorBox error={demoErr} />
                  <p><Link to="/login" className={linkClass}>{t('landing.have_account')}</Link></p>
                </div>
              </motion.div>
            )}
          </motion.div>
          {/* Sits in the space left between the text and the journey, on screens tall enough to have any. */}
          <div className="hero-indicator mt-auto hidden pt-6 lg:block">
            <motion.div style={scroll.indicator} className="scroll-layer">
              <button type="button" onClick={() => scrollToId('how')} className="hero-cue flex min-h-[44px] flex-col items-center gap-1 rounded-lg px-3 py-1 text-muted transition-colors hover:text-fg">
                <span className="flex h-9 w-5 justify-center rounded-full border border-current pt-1" aria-hidden="true">
                  <motion.span className="size-1 rounded-full bg-current" animate={scroll.reduce ? undefined : { y: [0, 12, 0], opacity: [1, 0.2, 1] }}
                    transition={{ repeat: Infinity, duration: 1.6, ease: 'easeInOut' }} />
                </span>
                <span className="text-[11px] uppercase tracking-[0.2em]">{t('landing.scroll')}</span>
              </button>
            </motion.div>
          </div>
          <motion.div style={scroll.scene} className="scroll-layer mt-auto w-full pt-8"><CareerJourney /></motion.div>
        </div>
      </section>

      <motion.div ref={nextRef} style={scroll.reduce ? undefined : scroll.card} className="scroll-layer relative z-20 origin-top rounded-t-[2.5rem] bg-canvas shadow-stack">
        <div className="mx-auto max-w-6xl space-y-14 px-4 pb-20 pt-12 sm:pt-16">
          <section id="how">
            <Reveal><h2 className="max-w-2xl text-2xl font-bold text-fg sm:text-3xl">{t('landing.how_title')}</h2></Reveal>
            <Reveal variants={staggered} amount={0.2} className="relative mt-8">
              <motion.div variants={{ hidden: { scaleX: 0 }, show: { scaleX: 1, transition: { duration: 1.2, ease: 'easeOut', delay: 0.2 } } }}
                className="absolute left-6 right-6 top-6 hidden h-0.5 origin-left bg-accent lg:block" aria-hidden="true" />
              <motion.div variants={{ hidden: { scaleY: 0 }, show: { scaleY: 1, transition: { duration: 1.2, ease: 'easeOut', delay: 0.2 } } }}
                className="absolute bottom-6 left-6 top-6 w-0.5 origin-top bg-accent sm:hidden" aria-hidden="true" />
              <ol className="relative grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
                {[1, 2, 3, 4].map((n) => (
                  <motion.li key={n} variants={riseIn} tabIndex={0} className="step-card group relative rounded-xl pl-16 outline-none transition-transform duration-200 hover:-translate-y-1 focus-visible:-translate-y-1 sm:pl-0">
                    <span className="absolute left-0 flex h-12 w-12 items-center justify-center rounded-full bg-accent text-xl font-bold text-on-accent sm:static" aria-hidden="true">{n}</span>
                    <h3 className="mt-3 text-xl font-semibold text-fg">{t(`landing.s${n}_title`)}</h3>
                    <p className="mt-1 text-muted">{t(`landing.s${n}_body`)}</p>
                    <StepVisual n={n} />
                  </motion.li>
                ))}
              </ol>
            </Reveal>
          </section>

          <Reveal id="features" variants={staggered} amount={0.2} className="grid gap-4 md:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <motion.div key={n} variants={riseIn}>
                <Card className="lift h-full">
                  <span className="mb-4 flex h-11 w-11 items-center justify-center rounded-lg bg-accent-soft text-accent" aria-hidden="true">
                    <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">{FEATURE_ICONS[n - 1]}</svg>
                  </span>
                  <h2 className="text-xl font-semibold text-fg">{t(`landing.f${n}_title`)}</h2>
                  <p className="mt-2 text-muted">{t(`landing.f${n}_body`)}</p>
                </Card>
              </motion.div>
            ))}
          </Reveal>

          <Reveal>
            <section className="flex flex-wrap items-center justify-between gap-5 rounded-xl bg-accent px-6 py-8 text-on-accent sm:px-10">
              <h2 className="text-2xl font-bold">{t('landing.band_title')}</h2>
              <Link to={startTo} className="inline-flex min-h-[44px] items-center rounded-lg bg-on-accent px-6 py-2 font-semibold text-accent transition-opacity hover:opacity-90 focus-visible:!shadow-[0_0_0_3px_var(--on-primary)]">{t('landing.cta')}</Link>
            </section>
          </Reveal>

          <p className="text-center text-sm text-muted">{t('landing.demo_note')}</p>
        </div>
      </motion.div>
    </div>
  )
}

export function LanguagePick() {
  const { t } = useTranslation()
  const { user, setLang } = useAuth()
  const nav = useNavigate()
  if (user) return <Navigate to={homeFor(user)} replace />
  const pick = async (l) => { await setLang(l); nav('/signup') }
  const option = 'rounded-xl border border-line-strong bg-surface p-6 text-left shadow-card transition-colors hover:border-accent hover:bg-accent-soft'
  return (
    <div className="mx-auto max-w-xl">
      <PageTitle title={t('pick.title')} subtitle={t('pick.subtitle')} />
      <div className="grid gap-4 sm:grid-cols-2">
        <button lang="as" onClick={() => pick('as')} className={option}>
          <span className="block font-as text-2xl font-bold text-fg">অসমীয়া</span>
          <span className="mt-1 block text-muted">{t('pick.as_hint')}</span>
        </button>
        <button lang="en" onClick={() => pick('en')} className={option}>
          <span className="block text-2xl font-bold text-fg">English</span>
          <span className="mt-1 block font-as text-muted">{t('pick.en_hint')}</span>
        </button>
      </div>
    </div>
  )
}

// The same limits the API enforces, checked first so each field can say what is wrong with it.
const signupErrors = (f, t) => {
  const out = {}
  if (!f.full_name.trim()) out.full_name = t('auth.name_required')
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email.trim())) out.email = t('auth.email_invalid')
  if (f.password.length < 8 || !/[A-Za-z]/.test(f.password) || !/\d/.test(f.password)) out.password = t('auth.password_short')
  else if (f.confirm !== f.password) out.confirm = t('auth.err_confirm')
  return out
}

export function Signup() {
  const { t, i18n } = useTranslation()
  const { user, register, google } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const submitting = useRef(false)
  const [googleBusy, setGoogleBusy] = useState(false)
  const [f, setF] = useState({ full_name: '', email: '', password: '', confirm: '', ai: false, share: false })
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const [consentMsg, setConsentMsg] = useState(false)
  const [fieldErrs, setFieldErrs] = useState({})
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? (v.target.type === 'checkbox' ? v.target.checked : v.target.value) : v }))
  const submit = async (e) => {
    e.preventDefault()
    const bad = signupErrors(f, t)
    setFieldErrs(bad)
    if (!f.ai) setConsentMsg(true)
    const first = Object.keys(bad)[0]
    if (first) document.getElementById(first)?.focus()
    if (first || !f.ai) return
    setBusy(true); setErr(null)
    submitting.current = true
    try {
      await register({ full_name: f.full_name, email: f.email, password: f.password, confirm_password: f.confirm,
        preferred_lang: i18n.language, consent_ai_processing: f.ai, consent_share_with_placement_cell: f.share })
      nav('/verify-email')
    } catch (ex) { setErr(ex); submitting.current = false } finally { setBusy(false) }
  }
  const withGoogle = async () => {
    if (!f.ai) { setConsentMsg(true); return }
    setGoogleBusy(true); setErr(null)
    submitting.current = true
    try {
      const u = await google({ preferred_lang: i18n.language, consent_ai_processing: f.ai, consent_share_with_placement_cell: f.share })
      if (u) nav(homeFor(u), { replace: true })
      else submitting.current = false
    } catch (ex) { setErr(ex); submitting.current = false } finally { setGoogleBusy(false) }
  }
  if (user && !submitting.current) return <Navigate to={homeFor(user)} replace />
  return (
    <div className="mx-auto max-w-xl">
      <PageTitle title={t('auth.signup_title')} />
      <Card>
        {loc.state?.googleNew && <div className="mb-4"><Notice>{t('auth.google_signup_note')}</Notice></div>}
        <form onSubmit={submit} className="space-y-4" noValidate>
          <Field id="full_name" label={t('auth.full_name')} hint={t('auth.full_name_hint')} error={fieldErrs.full_name} required>
            <AssameseInput id="full_name" value={f.full_name} onChange={set('full_name')} required autoComplete="name"
              describedBy={fieldErrs.full_name ? 'full_name-hint full_name-error' : 'full_name-hint'} aria-invalid={!!fieldErrs.full_name} />
          </Field>
          <Field id="email" label={t('auth.email')} error={fieldErrs.email} required>
            <input id="email" type="email" className={inputClass} value={f.email} onChange={set('email')} required autoComplete="email"
              aria-invalid={!!fieldErrs.email} aria-describedby={fieldErrs.email ? 'email-error' : undefined} />
          </Field>
          <Field id="password" label={t('auth.password')} hint={t('auth.password_hint')} error={fieldErrs.password} required>
            <input id="password" type="password" minLength={8} className={inputClass} value={f.password} onChange={set('password')}
              required autoComplete="new-password" aria-invalid={!!fieldErrs.password}
              aria-describedby={fieldErrs.password ? 'password-hint password-error' : 'password-hint'} />
          </Field>
          <Field id="confirm" label={t('auth.confirm_password')} error={fieldErrs.confirm} required>
            <input id="confirm" type="password" className={inputClass} value={f.confirm} onChange={set('confirm')} required
              autoComplete="new-password" aria-invalid={!!fieldErrs.confirm} aria-describedby={fieldErrs.confirm ? 'confirm-error' : undefined} />
          </Field>
          <fieldset className="space-y-3 rounded-lg bg-subtle p-4">
            <legend className="float-left mb-3 w-full font-semibold text-fg">{t('auth.consent_title')}</legend>
            <p className="clear-both text-sm text-muted">{t('auth.consent_intro')}</p>
            <label className="flex gap-3"><input type="checkbox" className={`mt-0.5 ${checkboxClass}`} checked={f.ai} onChange={set('ai')} />
              <span>{t('auth.consent_ai')}</span></label>
            <label className="flex gap-3"><input type="checkbox" className={`mt-0.5 ${checkboxClass}`} checked={f.share} onChange={set('share')} />
              <span>{t('auth.consent_share')}</span></label>
            <p className="text-sm text-muted">{t('auth.policy')}</p>
            {consentMsg && !f.ai && <p className="text-sm text-danger" role="alert">{t('auth.consent_required')}</p>}
          </fieldset>
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} disabled={googleBusy} className="w-full">{t('auth.submit_signup')}</Button>
          <GoogleButton busy={googleBusy} disabled={busy} onClick={withGoogle} />
          <p className="text-center text-sm"><Link to="/login" className={`inline-block py-3 ${linkClass}`}>{t('auth.have_account')}</Link></p>
        </form>
      </Card>
    </div>
  )
}

export function Login() {
  const { t, i18n } = useTranslation()
  const { user, login, google } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const submitting = useRef(false)
  const [googleBusy, setGoogleBusy] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    submitting.current = true
    try {
      const u = await login(email, password)
      nav(loc.state?.from || homeFor(u), { replace: true })
    } catch (ex) { setErr(ex); submitting.current = false } finally { setBusy(false) }
  }
  const withGoogle = async () => {
    setGoogleBusy(true); setErr(null)
    submitting.current = true
    try {
      const u = await google({ preferred_lang: i18n.language })
      if (u) nav(loc.state?.from || homeFor(u), { replace: true })
      else submitting.current = false
    } catch (ex) {
      submitting.current = false
      if (ex.code === 'google_signup_needed') nav('/signup', { state: { googleNew: true } })
      else setErr(ex)
    } finally { setGoogleBusy(false) }
  }
  if (user && !submitting.current) return <Navigate to={loc.state?.from || homeFor(user)} replace />
  return (
    <div className="mx-auto max-w-md">
      <PageTitle title={t('auth.login_title')} />
      <Card>
        <form onSubmit={submit} className="space-y-4">
          <Field id="email" label={t('auth.email')}>
            <input id="email" type="email" className={inputClass} value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </Field>
          <Field id="password" label={t('auth.password')}>
            <input id="password" type="password" className={inputClass} value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
          </Field>
          <p className="-mt-1 text-right text-sm"><Link to="/forgot-password" className={`inline-block py-2 ${linkClass}`}>{t('auth.forgot')}</Link></p>
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} disabled={googleBusy} className="w-full">{t('auth.submit_login')}</Button>
          <GoogleButton busy={googleBusy} disabled={busy} onClick={withGoogle} />
          <p className="text-center text-sm"><Link to="/language" className={`inline-block py-3 ${linkClass}`}>{t('auth.no_account')}</Link></p>
        </form>
      </Card>
    </div>
  )
}

// A 6-digit code from the email: digits only, large and spaced for reading off a phone.
function CodeInput({ id = 'code', value, onChange }) {
  return (
    <input id={id} inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={value} placeholder="••••••"
      onChange={(e) => onChange(e.target.value.replace(/\D/g, '').slice(0, 6))}
      className={`${inputClass} text-center font-mono text-2xl tracking-[0.5em]`} />
  )
}

// Only development servers return the code (EMAIL_DEV_ECHO); production sends it by email only.
function DevCode({ code }) {
  const { t } = useTranslation()
  return code ? <Notice tone="info">{t('auth.dev_code', { code })}</Notice> : null
}

export function VerifyEmail() {
  const { t } = useTranslation()
  const { user, ready, setUser, logout } = useAuth()
  const nav = useNavigate()
  const [code, setCode] = useState('')
  const [err, setErr] = useState(null)
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const [sending, setSending] = useState(false)
  const [dev, setDev] = useState(() => { try { return sessionStorage.getItem('cs_dev_code') } catch { return null } })
  if (!ready) return null
  if (!user) return <Navigate to="/login" replace />
  if (user.email_verified !== false) return <Navigate to={homeFor(user)} replace />
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      const u = await api('/auth/verify-email', { method: 'POST', body: { code } })
      try { sessionStorage.removeItem('cs_dev_code') } catch { /* ignore */ }
      setUser(u)
      nav('/profile', { replace: true })
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const resend = async () => {
    setSending(true); setErr(null); setMsg(null)
    try {
      const r = await api('/auth/resend-verification', { method: 'POST' })
      if (r.dev_code) setDev(r.dev_code)
      setMsg(t('auth.code_sent'))
    } catch (ex) { setErr(ex) } finally { setSending(false) }
  }
  return (
    <div className="mx-auto max-w-md">
      <PageTitle title={t('auth.verify_title')} subtitle={t('auth.verify_sub', { email: user.email })} />
      <Card>
        <form onSubmit={submit} className="space-y-4">
          <Field id="code" label={t('auth.code')} hint={t('auth.code_hint')}><CodeInput value={code} onChange={setCode} /></Field>
          <DevCode code={dev} />
          {msg && <Notice tone="success">{msg}</Notice>}
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} disabled={code.length !== 6} className="w-full">{t('auth.verify')}</Button>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <button type="button" className={`py-2 ${linkClass}`} onClick={resend} disabled={sending}>{t('auth.resend')}</button>
            <button type="button" className="py-2 text-muted underline underline-offset-2" onClick={() => { logout(); nav('/login') }}>{t('auth.other_account')}</button>
          </div>
        </form>
      </Card>
    </div>
  )
}

export function ForgotPassword() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const [email, setEmail] = useState('')
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      const r = await api('/auth/forgot-password', { method: 'POST', body: { email } })
      nav('/reset-password', { state: { email, dev: r.dev_code } })
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  return (
    <div className="mx-auto max-w-md">
      <PageTitle title={t('auth.forgot_title')} subtitle={t('auth.forgot_sub')} />
      <Card>
        <form onSubmit={submit} className="space-y-4">
          <Field id="email" label={t('auth.email')}>
            <input id="email" type="email" className={inputClass} value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </Field>
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} className="w-full">{t('auth.send_code')}</Button>
          <p className="text-center text-sm"><Link to="/login" className={`inline-block py-3 ${linkClass}`}>{t('auth.back_login')}</Link></p>
        </form>
      </Card>
    </div>
  )
}

export function ResetPassword() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const loc = useLocation()
  const [f, setF] = useState({ email: loc.state?.email || '', code: '', pw: '', confirm: '' })
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? v.target.value : v }))
  const mismatch = f.confirm.length > 0 && f.pw !== f.confirm
  const submit = async (e) => {
    e.preventDefault()
    if (mismatch) return
    setBusy(true); setErr(null)
    try {
      await api('/auth/reset-password', { method: 'POST', body: { email: f.email, code: f.code, new_password: f.pw, confirm_password: f.confirm } })
      setDone(true)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  if (done) {
    return (
      <div className="mx-auto max-w-md">
        <PageTitle title={t('auth.reset_title')} />
        <Card className="space-y-4"><Notice tone="success">{t('auth.reset_done')}</Notice>
          <Button className="w-full" onClick={() => nav('/login', { replace: true })}>{t('auth.submit_login')}</Button></Card>
      </div>
    )
  }
  return (
    <div className="mx-auto max-w-md">
      <PageTitle title={t('auth.reset_title')} subtitle={t('auth.reset_sub')} />
      <Card>
        <form onSubmit={submit} className="space-y-4">
          <Field id="email" label={t('auth.email')}><input id="email" type="email" className={inputClass} value={f.email} onChange={set('email')} required autoComplete="email" /></Field>
          <Field id="code" label={t('auth.code')}><CodeInput value={f.code} onChange={set('code')} /></Field>
          <DevCode code={loc.state?.dev} />
          <Field id="pw" label={t('auth.new_password')} hint={t('auth.password_hint')}>
            <input id="pw" type="password" className={inputClass} value={f.pw} onChange={set('pw')} required minLength={8} autoComplete="new-password" />
          </Field>
          <Field id="confirm" label={t('auth.confirm_password')} error={mismatch ? t('auth.err_confirm') : null}>
            <input id="confirm" type="password" className={inputClass} value={f.confirm} onChange={set('confirm')} required autoComplete="new-password" aria-invalid={mismatch} />
          </Field>
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} disabled={f.code.length !== 6 || f.pw.length < 8} className="w-full">{t('auth.reset')}</Button>
        </form>
      </Card>
    </div>
  )
}
