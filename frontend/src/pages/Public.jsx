import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ArrowRight, BadgeCheck, Bot, Briefcase, CheckCircle2, Compass, Eye, FileSearch, Gauge, Languages, Lock, Map, PenLine,
  ShieldCheck, Sparkles, Target, UserRound,
} from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import AssameseInput from '../components/AssameseInput'
import { Badge, Button, Card, ErrorBox, Field, Input, Notice, Select, Toggle, cx } from '../components/ui'

export function homeFor(user) {
  if (!user) return '/'
  return user.role === 'student' ? '/dashboard' : '/officer'
}

// ── Landing ─────────────────────────────────────────────────────────────────
function ProductPreview() {
  const { t } = useTranslation()
  const r = 44
  const c = 2 * Math.PI * r
  return (
    <div className="relative mx-auto w-full max-w-md" aria-label={t('landing.preview_label')} role="img">
      <div className="rounded-card border border-white/15 bg-white p-4 text-body shadow-pop sm:p-5">
        <div className="flex items-center justify-between">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">{t('landing.preview_title')}</p>
          <Badge tone="muga">{t('landing.preview_sample')}</Badge>
        </div>
        <div className="mt-3 flex items-center gap-4">
          <svg viewBox="0 0 100 100" className="h-24 w-24 shrink-0 -rotate-90" aria-hidden="true">
            <circle cx="50" cy="50" r={r} stroke="rgb(var(--ink-50))" strokeWidth="9" fill="none" />
            <circle cx="50" cy="50" r={r} stroke="rgb(var(--muga-500))" strokeWidth="9" fill="none" strokeLinecap="round"
              strokeDasharray={c} strokeDashoffset={c * 0.36} />
          </svg>
          <div className="min-w-0">
            <p className="font-display text-3xl font-semibold tnum">64<span className="text-base text-muted">/100</span></p>
            <p className="text-sm text-muted">{t('landing.preview_role')}</p>
            <p className="mt-1 text-xs font-medium text-tea-700">{t('landing.preview_fix')}</p>
          </div>
        </div>
        <div className="mt-4 flex flex-wrap gap-1.5">
          {['SQL', 'Python', 'Excel'].map((s) => <Badge key={s} tone="tea" icon={CheckCircle2}>{s}</Badge>)}
          <Badge tone="gamosa">Power BI</Badge><Badge tone="muga">Tableau</Badge>
        </div>
        <div className="mt-4 grid grid-cols-4 gap-1.5" aria-hidden="true">
          {[1, 2, 3, 4].map((w) => (
            <div key={w} className={cx('rounded-lg px-2 py-1.5 text-[11px] font-semibold', w === 1 ? 'bg-tea-100 text-tea-700' : w === 2 ? 'bg-muga-100 text-muga-700' : 'bg-ink-50 text-muted')}>
              {t('roadmap.week', { n: w })}
            </div>
          ))}
        </div>
      </div>
      <div className="absolute -bottom-5 -left-3 hidden rounded-card border border-line bg-white px-3 py-2 text-sm shadow-lift sm:block" lang="as">
        <span className="font-semibold text-ink-800">ডাটা এনালিষ্ট</span><span className="ml-2 text-muted">· 8 সপ্তাহ</span>
      </div>
    </div>
  )
}

const STEPS = [
  { icon: UserRound, k: 's1' }, { icon: Gauge, k: 's2' }, { icon: Map, k: 's3' }, { icon: Briefcase, k: 's4' },
]
const FEATURES = [
  { icon: Eye, k: 'feat_score' }, { icon: Map, k: 'feat_roadmap' }, { icon: Bot, k: 'feat_counsellor' },
  { icon: PenLine, k: 'feat_drafts' }, { icon: Target, k: 'feat_jobs' },
]
const PATHS = ['path_apsc', 'path_oil', 'path_tea', 'path_bank', 'path_it', 'path_data']

export function Landing() {
  const { t } = useTranslation()
  const { user } = useAuth()
  const start = user ? homeFor(user) : '/language'
  return (
    <div>
      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-br from-ink-900 via-ink-900 to-ink-800 text-white">
        <div className="jaapi-pattern absolute inset-0" aria-hidden="true" />
        <div className="relative mx-auto grid max-w-content items-center gap-12 px-4 pb-20 pt-14 lg:grid-cols-[1.1fr_1fr] lg:pb-24 lg:pt-20">
          <div>
            <p className="mb-4 inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-sm font-medium text-muga-300 ring-1 ring-white/15">
              <Languages className="h-4 w-4" aria-hidden="true" />{t('landing.eyebrow')}
            </p>
            <h1 className="font-display text-[2.1rem] font-semibold leading-[1.15] sm:text-5xl">{t('landing.title')}</h1>
            <p className="mt-5 max-w-xl text-lg text-ink-100/90">{t('landing.subtitle')}</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button as={Link} to={start} variant="gold" size="lg" iconRight={ArrowRight}>{t('landing.cta')}</Button>
              <Button as="a" href="#how" variant="onDark" size="lg">{t('landing.cta_secondary')}</Button>
            </div>
            {!user && <p className="mt-4 text-sm text-ink-100/80">{t('landing.have_account_q')} <Link to="/login" className="font-semibold text-white underline underline-offset-2">{t('nav.login')}</Link></p>}
          </div>
          <ProductPreview />
        </div>
        <div className="gamosa-stripe" aria-hidden="true" />
      </section>

      {/* Language showcase */}
      <section className="mx-auto max-w-content px-4 py-14">
        <div className="grid gap-4 md:grid-cols-2">
          <Card className="h-full"><p className="text-xs font-semibold uppercase tracking-wider text-muga-700">অসমীয়া</p>
            <p lang="as" className="mt-2 font-display text-xl">{t('landing.showcase_as')}</p></Card>
          <Card className="h-full"><p className="text-xs font-semibold uppercase tracking-wider text-muga-700">English</p>
            <p lang="en" className="mt-2 font-display text-xl">{t('landing.showcase_en')}</p></Card>
        </div>
        <p className="mt-4 flex items-start gap-2 text-sm text-muted"><Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-muga-600" aria-hidden="true" />{t('landing.showcase_note')}</p>
      </section>

      {/* How it works */}
      <section id="how" className="scroll-mt-20 border-y border-line bg-surface">
        <div className="mx-auto max-w-content px-4 py-16">
          <h2 className="font-display text-3xl font-semibold">{t('landing.how_title')}</h2>
          <p className="mt-2 max-w-2xl text-muted">{t('landing.how_sub')}</p>
          <ol className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map(({ icon: Icon, k }, i) => (
              <motion.li key={k} initial={{ opacity: 0, y: 10 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
                transition={{ delay: i * 0.06 }} className="relative">
                <span className="flex h-11 w-11 items-center justify-center rounded-ctl bg-ink-900 text-muga-300"><Icon className="h-5 w-5" aria-hidden="true" /></span>
                <p className="mt-4 text-xs font-semibold text-muga-700 tnum">0{i + 1}</p>
                <h3 className="mt-1 text-lg font-semibold">{t(`landing.${k}_title`)}</h3>
                <p className="mt-1 text-muted">{t(`landing.${k}_body`)}</p>
              </motion.li>
            ))}
          </ol>
        </div>
      </section>

      {/* Features, alternating */}
      <section id="features" className="mx-auto max-w-content scroll-mt-20 space-y-16 px-4 py-20">
        {FEATURES.map(({ icon: Icon, k }, i) => (
          <div key={k} className={cx('grid items-center gap-8 md:grid-cols-2', i % 2 && 'md:[&>*:first-child]:order-2')}>
            <div>
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-ctl bg-muga-100 text-muga-700"><Icon className="h-5 w-5" aria-hidden="true" /></span>
              <h3 className="mt-4 font-display text-2xl font-semibold">{t(`landing.${k}_title`)}</h3>
              <p className="mt-2 text-muted">{t(`landing.${k}_body`)}</p>
            </div>
            <FeatureVisual k={k} />
          </div>
        ))}
      </section>

      {/* Assam paths */}
      <section id="paths" className="scroll-mt-20 bg-ink-900 text-white">
        <div className="mx-auto max-w-content px-4 py-16">
          <h2 className="font-display text-3xl font-semibold">{t('landing.paths_title')}</h2>
          <p className="mt-2 max-w-2xl text-ink-100/85">{t('landing.paths_sub')}</p>
          <ul className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {PATHS.map((p) => (
              <li key={p} className="rounded-card border border-white/10 bg-white/5 p-4">
                <p className="font-semibold">{t(`landing.${p}`)}</p>
                <p className="mt-1 text-sm text-ink-100/80">{t(`landing.${p}_body`)}</p>
              </li>
            ))}
          </ul>
          <p className="mt-6 text-sm text-ink-100/75">{t('landing.paths_note')}</p>
        </div>
      </section>

      {/* Trust */}
      <section id="trust" className="mx-auto max-w-content scroll-mt-20 px-4 py-16">
        <h2 className="font-display text-3xl font-semibold">{t('landing.trust_title')}</h2>
        <ul className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[[Lock, 'trust_consent'], [ShieldCheck, 'trust_control'], [FileSearch, 'trust_sources'], [BadgeCheck, 'trust_real']].map(([Icon, k]) => (
            <li key={k}><Card className="h-full">
              <Icon className="h-6 w-6 text-tea-500" aria-hidden="true" />
              <p className="mt-3 font-semibold">{t(`landing.${k}_title`)}</p>
              <p className="mt-1 text-sm text-muted">{t(`landing.${k}_body`)}</p>
            </Card></li>
          ))}
        </ul>
        <div className="mt-12 flex flex-col items-start justify-between gap-4 rounded-card bg-muga-100 p-6 sm:flex-row sm:items-center">
          <div>
            <p className="font-display text-xl font-semibold text-ink-900">{t('landing.band_title')}</p>
            <p className="text-ink-800">{t('landing.band_sub')}</p>
          </div>
          <Button as={Link} to={start} iconRight={ArrowRight}>{t('landing.cta')}</Button>
        </div>
      </section>

      <footer className="border-t border-line bg-surface">
        <div className="mx-auto flex max-w-content flex-col gap-3 px-4 py-8 text-sm text-muted md:flex-row md:items-center md:justify-between">
          <p><span className="font-semibold text-body">{t('app.name')}</span> · {t('landing.footer_team')}</p>
          <p className="max-w-xl">{t('landing.demo_note')}</p>
        </div>
      </footer>
    </div>
  )
}

function FeatureVisual({ k }) {
  const { t } = useTranslation()
  const box = 'rounded-card border border-line bg-surface p-5 shadow-card'
  if (k === 'feat_score') {
    const rows = [['skill_coverage', 72, 35], ['evidence_strength', 60, 20], ['role_signals', 50, 10], ['completeness', 90, 10]]
    return (
      <div className={box} aria-hidden="true">
        {rows.map(([c, v, w]) => (
          <div key={c} className="mb-3 last:mb-0">
            <div className="flex justify-between text-sm"><span>{t(`components.${c}`)}</span><span className="tnum text-muted">{v} · {w}%</span></div>
            <div className="mt-1 h-2 rounded-full bg-ink-50"><div className="h-2 rounded-full bg-ink-700" style={{ width: `${v}%` }} /></div>
          </div>
        ))}
        <p className="mt-4 text-xs text-muted">{t('landing.sample_data')}</p>
      </div>
    )
  }
  if (k === 'feat_roadmap') {
    return (
      <div className={box} aria-hidden="true">
        {[1, 2, 3].map((w) => (
          <div key={w} className="flex gap-3 border-l-2 border-line pb-3 pl-4 last:pb-0">
            <div><p className="text-xs font-semibold text-muga-700">{t('roadmap.week', { n: w })}</p>
              <p className="text-sm">{t(`landing.rm_w${w}`)}</p></div>
          </div>
        ))}
        <p className="mt-3 text-xs text-muted">{t('landing.sample_data')}</p>
      </div>
    )
  }
  if (k === 'feat_counsellor') {
    return (
      <div className={cx(box, 'space-y-2')} aria-hidden="true">
        <p lang="as" className="ml-auto w-fit max-w-[85%] rounded-card rounded-br-md bg-ink-800 px-3 py-2 text-sm text-white">moi data analyst hobo bisaru</p>
        <p className="ml-auto w-fit text-xs text-muted" lang="as">এনেদৰে পঢ়া হ'ল: মই ডাটা এনালিষ্ট হ'ব বিচাৰো</p>
        <p lang="as" className="max-w-[90%] rounded-card rounded-bl-md bg-ink-50 px-3 py-2 text-sm">{t('landing.chat_sample')}</p>
      </div>
    )
  }
  if (k === 'feat_drafts') {
    return (
      <div className={box} aria-hidden="true">
        <p className="text-sm font-semibold">{t('job.claims')}</p>
        {['claim1', 'claim2'].map((c) => (
          <div key={c} className="mt-2 rounded-ctl bg-tea-100/60 p-2.5 text-sm"><p className="font-medium">{t(`landing.${c}`)}</p>
            <p className="text-xs text-tea-700">{t(`landing.${c}_line`)}</p></div>
        ))}
      </div>
    )
  }
  return (
    <div className={cx(box, 'space-y-2')} aria-hidden="true">
      {[['Graduate Trainee', 82], ['Junior Data Analyst', 71], ['Web Developer', 48]].map(([j, f]) => (
        <div key={j} className="flex items-center justify-between rounded-ctl border border-line px-3 py-2 text-sm">
          <span>{j}</span><span className={cx('tnum font-semibold', f >= 70 ? 'text-tea-700' : 'text-muga-700')}>{f}%</span>
        </div>
      ))}
      <p className="text-xs text-muted">{t('landing.sample_data')}</p>
    </div>
  )
}

// ── Auth pages ──────────────────────────────────────────────────────────────
function BrandPanel() {
  const { t } = useTranslation()
  return (
    <aside className="relative hidden overflow-hidden rounded-card bg-ink-900 p-8 text-white lg:block">
      <div className="jaapi-pattern absolute inset-0" aria-hidden="true" />
      <div className="relative">
        <p className="font-display text-2xl font-semibold" lang="as">দক্ষতাৰ পৰা চাকৰিলৈ আপোনাৰ সেতু</p>
        <p className="mt-2 text-ink-100/85" lang="en">Your bridge from skills to jobs, in Assamese and English.</p>
        <ul className="mt-8 space-y-3 text-sm">
          {['brand_1', 'brand_2', 'brand_3'].map((k) => (
            <li key={k} className="flex gap-2"><CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-muga-300" aria-hidden="true" />{t(`auth.${k}`)}</li>
          ))}
        </ul>
      </div>
      <div className="gamosa-stripe absolute inset-x-0 bottom-0" aria-hidden="true" />
    </aside>
  )
}

export function LanguagePick() {
  const { t } = useTranslation()
  const { setLang } = useAuth()
  const nav = useNavigate()
  const pick = async (l) => { await setLang(l); nav('/signup') }
  return (
    <div className="mx-auto max-w-2xl text-center">
      <Compass className="mx-auto h-10 w-10 text-muga-600" aria-hidden="true" />
      <h1 className="mt-4 font-display text-3xl font-semibold">{t('pick.title')}</h1>
      <p className="mt-2 text-muted">{t('pick.subtitle')}</p>
      <div className="mt-8 grid gap-4 text-left sm:grid-cols-2">
        {[['as', 'অসমীয়া', t('pick.as_hint'), 'পঢ়ক, লিখক আৰু উত্তৰ পাওক অসমীয়াত।'], ['en', 'English', t('pick.en_hint'), 'Read, write and get answers in English.']].map(([l, label, hint, line]) => (
          <button key={l} type="button" lang={l} onClick={() => pick(l)}
            className="group rounded-card border border-line bg-surface p-6 text-left shadow-card transition hover:border-muga-500 hover:shadow-lift focus-visible:outline focus-visible:outline-2 focus-visible:outline-muga-500">
            <span className="block font-display text-3xl font-semibold text-ink-900">{label}</span>
            <span className="mt-1 block text-sm text-muted">{hint}</span>
            <span className="mt-4 block text-sm text-body">{line}</span>
            <span className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-ink-700 group-hover:text-ink-900" aria-hidden="true">→</span>
          </button>
        ))}
      </div>
    </div>
  )
}

function strength(pw) {
  let s = 0
  if (pw.length >= 8) s++
  if (pw.length >= 12) s++
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) s++
  if (/\d/.test(pw) && /[^A-Za-z0-9]/.test(pw)) s++
  return s
}

export function Signup() {
  const { t, i18n } = useTranslation()
  const { register } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState({ full_name: '', email: '', password: '', institution_id: '', ai: false, share: false })
  const [insts, setInsts] = useState([])
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const [tried, setTried] = useState(false)
  useEffect(() => { api('/institutions').then(setInsts).catch(() => {}) }, [])
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? (v.target.type === 'checkbox' ? v.target.checked : v.target.value) : v }))
  const errors = useMemo(() => ({
    full_name: !f.full_name.trim() ? t('auth.err_name') : null,
    email: !/^\S+@\S+\.\S+$/.test(f.email) ? t('auth.err_email') : null,
    password: f.password.length < 8 ? t('auth.password_hint') : null,
    ai: !f.ai ? t('auth.consent_required') : null,
  }), [f, t])
  const pw = strength(f.password)
  const submit = async (e) => {
    e.preventDefault()
    setTried(true)
    if (Object.values(errors).some(Boolean)) return
    setBusy(true); setErr(null)
    try {
      await register({ full_name: f.full_name, email: f.email, password: f.password, preferred_lang: i18n.language,
        institution_id: f.institution_id || null, consent_ai_processing: f.ai, consent_share_with_placement_cell: f.share })
      nav('/onboarding')
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const show = (k) => (tried ? errors[k] : null)
  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_420px]">
      <div className="mx-auto w-full max-w-xl">
        <h1 className="font-display text-3xl font-semibold">{t('auth.signup_title')}</h1>
        <p className="mt-1 text-muted">{t('auth.signup_sub')}</p>
        <form onSubmit={submit} className="mt-6 space-y-5" noValidate>
          <Field id="full_name" label={t('auth.full_name')} hint={t('auth.full_name_hint')} error={show('full_name')} required>
            <AssameseInput id="full_name" value={f.full_name} onChange={set('full_name')} required autoComplete="name" describedBy="full_name-hint"
              aria-invalid={!!show('full_name')} />
          </Field>
          <Field id="email" label={t('auth.email')} error={show('email')} required>
            <Input id="email" type="email" value={f.email} onChange={set('email')} required autoComplete="email" aria-invalid={!!show('email')} />
          </Field>
          <Field id="password" label={t('auth.password')} error={show('password')} required>
            <Input id="password" type="password" minLength={8} value={f.password} onChange={set('password')}
              required autoComplete="new-password" aria-describedby="pw-strength" aria-invalid={!!show('password')} />
            <div id="pw-strength" className="flex items-center gap-2 pt-1" aria-live="polite">
              <div className="flex flex-1 gap-1" aria-hidden="true">
                {[0, 1, 2, 3].map((i) => <span key={i} className={cx('h-1.5 flex-1 rounded-full', i < pw ? (pw >= 3 ? 'bg-tea-500' : 'bg-muga-500') : 'bg-line')} />)}
              </div>
              <span className="text-xs text-muted">{f.password ? t(`auth.pw_${Math.max(1, pw)}`) : t('auth.password_hint')}</span>
            </div>
          </Field>
          <Field id="institution" label={t('auth.institution')}>
            <Select id="institution" value={f.institution_id} onChange={set('institution_id')}>
              <option value="">{t('auth.institution_none')}</option>
              {insts.map((i) => <option key={i.id} value={i.id}>{i18n.language === 'as' && i.name_as ? i.name_as : i.name_en}</option>)}
            </Select>
          </Field>
          <fieldset className="space-y-3 rounded-card border border-line bg-surface p-4">
            <legend className="px-1 font-semibold">{t('auth.consent_title')}</legend>
            <p className="text-sm text-muted">{t('auth.consent_intro')}</p>
            <Toggle id="consent-ai" checked={f.ai} onChange={set('ai')} label={t('auth.consent_ai_label')} description={t('auth.consent_ai')} />
            <Toggle id="consent-share" checked={f.share} onChange={set('share')} label={t('auth.consent_share_label')} description={t('auth.consent_share')} />
            <p className="text-xs text-muted">{t('auth.policy')}</p>
            {show('ai') && <p className="text-sm font-medium text-gamosa-700" role="alert">{errors.ai}</p>}
          </fieldset>
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} size="lg" className="w-full">{t('auth.submit_signup')}</Button>
          <p className="text-center text-sm text-muted">{t('auth.have_account_q')} <Link to="/login" className="font-semibold text-ink-800 underline underline-offset-2">{t('nav.login')}</Link></p>
        </form>
      </div>
      <BrandPanel />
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
    <div className="grid gap-8 lg:grid-cols-[1fr_420px]">
      <div className="mx-auto w-full max-w-md lg:pt-8">
        <h1 className="font-display text-3xl font-semibold">{t('auth.login_title')}</h1>
        <p className="mt-1 text-muted">{t('auth.login_sub')}</p>
        <form onSubmit={submit} className="mt-6 space-y-5">
          <Field id="email" label={t('auth.email')}>
            <Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </Field>
          <Field id="password" label={t('auth.password')}>
            <Input id="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
          </Field>
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} size="lg" className="w-full">{t('auth.submit_login')}</Button>
          <p className="text-center text-sm text-muted">{t('auth.new_q')} <Link to="/language" className="font-semibold text-ink-800 underline underline-offset-2">{t('auth.create')}</Link></p>
          <Notice tone="ink">{t('auth.demo_hint')}</Notice>
        </form>
      </div>
      <BrandPanel />
    </div>
  )
}
