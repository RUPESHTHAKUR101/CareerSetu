import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Button, ButtonLink, Card, checkboxClass, ErrorBox, Field, inputClass, linkClass, PageTitle } from '../components/ui'
import AssameseInput from '../components/AssameseInput'
import BridgeScene from '../components/BridgeScene'

export function homeFor(user) {
  if (!user) return '/'
  return user.role === 'student' ? '/start' : '/officer'
}

const randomHex = (bytes) => Array.from(crypto.getRandomValues(new Uint8Array(bytes)), (b) => b.toString(16).padStart(2, '0')).join('')

// Fades its content in the first time it scrolls into view.
function Reveal({ className = '', delay = 0, children }) {
  const ref = useRef(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const seenNow = new IntersectionObserver(([e]) => { if (e.isIntersecting) setSeen(true) }, { rootMargin: '0px 0px -8% 0px' })
    seenNow.observe(ref.current)
    return () => seenNow.disconnect()
  }, [])
  return <div ref={ref} className={`reveal ${seen ? 'is-in' : ''} ${className}`} style={{ '--d': `${delay}ms` }}>{children}</div>
}

const FEATURE_ICONS = [
  <path key="1" d="M4 15a8 8 0 1 1 16 0M12 15l4-5" />,
  <path key="2" d="M4 5h9M8.5 3v2c0 4-2 7-4.5 8.5M6 9c1 2 3 3.5 6 4.5M13 21l4-9 4 9M14.5 18h5" />,
  <path key="3" d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z" />,
]

export function Landing() {
  const { t, i18n } = useTranslation()
  const { user, register } = useAuth()
  const nav = useNavigate()
  const [demoBusy, setDemoBusy] = useState(false)
  const [demoErr, setDemoErr] = useState(null)
  const startTo = user ? homeFor(user) : '/language'
  // A private temporary student, so no demo password ships in this code and visitors never see each other's data.
  const startDemo = async () => {
    setDemoBusy(true); setDemoErr(null)
    try {
      await register({ full_name: t('landing.demo_name'), email: `demo-${randomHex(8)}@demo.careersetu.in`, password: randomHex(16),
        preferred_lang: i18n.language, consent_ai_processing: true, consent_share_with_placement_cell: false })
      nav('/onboarding')
    } catch (ex) { setDemoErr(ex); setDemoBusy(false) }
  }
  return (
    <div className="overflow-x-clip">
      <section className="relative overflow-hidden border-b border-line">
        <div className="absolute inset-0" aria-hidden="true">
          <div className="hero-grid absolute inset-0" />
          <div className="hero-glow -right-40 -top-40 h-[42rem] w-[42rem]" />
          <div className="hero-glow hero-glow-alt -bottom-64 -left-40 h-[36rem] w-[36rem]" />
        </div>
        <div className="relative mx-auto grid max-w-6xl items-center gap-6 px-4 py-10 sm:py-14 lg:grid-cols-[1.1fr_1fr] lg:gap-10 lg:py-20">
          <div className="min-w-0">
            <p className="hero-rise mb-4 inline-block rounded-full border border-line bg-surface px-3 py-1 text-sm font-semibold text-accent">{t('app.tagline')}</p>
            <h1 className="hero-title hero-rise font-bold text-fg" style={{ '--d': '100ms' }}>
              {t('landing.title')} <span className="hero-highlight">{t('landing.title_highlight')}</span>
            </h1>
            <p className="hero-rise mt-5 max-w-xl text-muted" style={{ '--d': '200ms' }}>{t('landing.subtitle')}</p>
            <div className="hero-rise mt-7 flex flex-wrap gap-3" style={{ '--d': '300ms' }}>
              <ButtonLink to={startTo} className="px-6">
                {t('landing.cta')}
                <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6" /></svg>
              </ButtonLink>
              {!user && (
                <Button variant="secondary" className="px-6" busy={demoBusy} onClick={startDemo}>
                  {!demoBusy && <svg viewBox="0 0 24 24" className="h-5 w-5 text-accent" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l11-6.5a1 1 0 0 0 0-1.72l-11-6.5A1 1 0 0 0 8 5.5z" /></svg>}
                  {t('landing.demo')}
                </Button>
              )}
            </div>
            {!user && (
              <div className="hero-rise mt-4 space-y-3" style={{ '--d': '400ms' }}>
                <p className="max-w-xl text-sm text-muted">{t('landing.demo_hint')}</p>
                <ErrorBox error={demoErr} />
                <p><Link to="/login" className={linkClass}>{t('landing.have_account')}</Link></p>
              </div>
            )}
          </div>
          <BridgeScene />
        </div>
      </section>

      <div className="mx-auto max-w-6xl space-y-14 px-4 py-12 sm:py-16">
        <section>
          <Reveal><h2 className="max-w-2xl text-2xl font-bold text-fg sm:text-3xl">{t('landing.how_title')}</h2></Reveal>
          <Reveal className="relative mt-8">
            <div className="step-line absolute left-6 right-6 top-6 hidden h-0.5 bg-accent lg:block" aria-hidden="true" />
            <ol className="relative grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {[1, 2, 3, 4].map((n) => (
                <li key={n}>
                  <span className="flex h-12 w-12 items-center justify-center rounded-full bg-accent text-xl font-bold text-on-accent" aria-hidden="true">{n}</span>
                  <h3 className="mt-3 text-xl font-semibold text-fg">{t(`landing.s${n}_title`)}</h3>
                  <p className="mt-1 text-muted">{t(`landing.s${n}_body`)}</p>
                </li>
              ))}
            </ol>
          </Reveal>
        </section>

        <div className="grid gap-4 md:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <Reveal key={n} delay={(n - 1) * 100}>
              <Card className="lift h-full">
                <span className="mb-4 flex h-11 w-11 items-center justify-center rounded-lg bg-accent-soft text-accent" aria-hidden="true">
                  <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">{FEATURE_ICONS[n - 1]}</svg>
                </span>
                <h2 className="text-xl font-semibold text-fg">{t(`landing.f${n}_title`)}</h2>
                <p className="mt-2 text-muted">{t(`landing.f${n}_body`)}</p>
              </Card>
            </Reveal>
          ))}
        </div>

        <Reveal>
          <section className="flex flex-wrap items-center justify-between gap-5 rounded-xl bg-accent px-6 py-8 text-on-accent sm:px-10">
            <h2 className="text-2xl font-bold">{t('landing.band_title')}</h2>
            <Link to={startTo} className="inline-flex min-h-[44px] items-center rounded-lg bg-on-accent px-6 py-2 font-semibold text-accent transition-opacity hover:opacity-90 focus-visible:outline-on-accent">{t('landing.cta')}</Link>
          </section>
        </Reveal>

        <p className="text-center text-sm text-muted">{t('landing.demo_note')}</p>
      </div>
    </div>
  )
}

export function LanguagePick() {
  const { t } = useTranslation()
  const { setLang } = useAuth()
  const nav = useNavigate()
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
  if (f.password.length < 8) out.password = t('auth.password_short')
  return out
}

export function Signup() {
  const { t, i18n } = useTranslation()
  const { register } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState({ full_name: '', email: '', password: '', institution_id: '', ai: false, share: false })
  const [insts, setInsts] = useState([])
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const [consentMsg, setConsentMsg] = useState(false)
  const [fieldErrs, setFieldErrs] = useState({})
  useEffect(() => { api('/institutions').then(setInsts).catch(() => {}) }, [])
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
    try {
      await register({ full_name: f.full_name, email: f.email, password: f.password, preferred_lang: i18n.language,
        institution_id: f.institution_id || null, consent_ai_processing: f.ai, consent_share_with_placement_cell: f.share })
      nav('/onboarding')
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  return (
    <div className="mx-auto max-w-xl">
      <PageTitle title={t('auth.signup_title')} />
      <Card>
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
          <Field id="institution" label={t('auth.institution')}>
            <select id="institution" className={inputClass} value={f.institution_id} onChange={set('institution_id')}>
              <option value="">{t('auth.institution_none')}</option>
              {insts.map((i) => <option key={i.id} value={i.id}>{i18n.language === 'as' && i.name_as ? i.name_as : i.name_en}</option>)}
            </select>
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
          <Button type="submit" busy={busy} className="w-full">{t('auth.submit_signup')}</Button>
          <p className="text-center text-sm"><Link to="/login" className={linkClass}>{t('auth.have_account')}</Link></p>
        </form>
      </Card>
    </div>
  )
}

export function Login() {
  const { t } = useTranslation()
  const { login } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      const u = await login(email, password)
      nav(loc.state?.from || homeFor(u), { replace: true })
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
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
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} className="w-full">{t('auth.submit_login')}</Button>
          <p className="text-center text-sm"><Link to="/language" className={linkClass}>{t('auth.no_account')}</Link></p>
        </form>
      </Card>
    </div>
  )
}
