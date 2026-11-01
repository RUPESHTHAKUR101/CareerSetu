import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Button, Card, ErrorBox, Field, inputClass, PageTitle } from '../components/ui'
import AssameseInput from '../components/AssameseInput'

export function homeFor(user) {
  if (!user) return '/'
  return user.role === 'student' ? '/start' : '/officer'
}

export function Landing() {
  const { t } = useTranslation()
  const { user } = useAuth()
  return (
    <div className="space-y-8">
      <section className="rounded-3xl bg-gradient-to-br from-brand-700 to-brand-900 px-5 py-10 text-white sm:px-10">
        <p className="mb-2 font-semibold text-accent-400">{t('app.tagline')}</p>
        <h1 className="max-w-3xl text-3xl font-bold leading-tight sm:text-4xl">{t('landing.title')}</h1>
        <p className="mt-4 max-w-2xl text-brand-50">{t('landing.subtitle')}</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link to={user ? homeFor(user) : '/language'}
            className="rounded-xl bg-accent-400 px-5 py-3 font-semibold text-brand-900 hover:bg-accent-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
            {t('landing.cta')}
          </Link>
          {!user && <Link to="/login" className="rounded-xl px-5 py-3 font-semibold text-white ring-1 ring-white/50 hover:bg-white/10">{t('landing.have_account')}</Link>}
        </div>
      </section>
      <div className="grid gap-4 md:grid-cols-3">
        {[1, 2, 3].map((n) => (
          <Card key={n}>
            <h2 className="text-lg font-semibold text-brand-800">{t(`landing.f${n}_title`)}</h2>
            <p className="mt-2 text-slate-700">{t(`landing.f${n}_body`)}</p>
          </Card>
        ))}
      </div>
      <p className="text-center text-sm text-slate-500">{t('landing.demo_note')}</p>
    </div>
  )
}

export function LanguagePick() {
  const { t } = useTranslation()
  const { setLang } = useAuth()
  const nav = useNavigate()
  const pick = async (l) => { await setLang(l); nav('/signup') }
  return (
    <div className="mx-auto max-w-xl">
      <PageTitle title={t('pick.title')} subtitle={t('pick.subtitle')} />
      <div className="grid gap-4 sm:grid-cols-2">
        <button lang="as" onClick={() => pick('as')}
          className="rounded-2xl bg-white p-6 text-left shadow-sm ring-2 ring-brand-200 hover:ring-brand-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-500">
          <span className="block font-as text-3xl font-bold text-brand-800">অসমীয়া</span>
          <span className="mt-1 block text-slate-600">{t('pick.as_hint')}</span>
        </button>
        <button lang="en" onClick={() => pick('en')}
          className="rounded-2xl bg-white p-6 text-left shadow-sm ring-2 ring-brand-200 hover:ring-brand-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-500">
          <span className="block text-3xl font-bold text-brand-800">English</span>
          <span className="mt-1 block font-as text-slate-600">{t('pick.en_hint')}</span>
        </button>
      </div>
    </div>
  )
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
  useEffect(() => { api('/institutions').then(setInsts).catch(() => {}) }, [])
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? (v.target.type === 'checkbox' ? v.target.checked : v.target.value) : v }))
  const submit = async (e) => {
    e.preventDefault()
    if (!f.ai) { setConsentMsg(true); return }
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
          <Field id="full_name" label={t('auth.full_name')} hint={t('auth.full_name_hint')} required>
            <AssameseInput id="full_name" value={f.full_name} onChange={set('full_name')} required autoComplete="name" describedBy="full_name-hint" />
          </Field>
          <Field id="email" label={t('auth.email')} required>
            <input id="email" type="email" className={inputClass} value={f.email} onChange={set('email')} required autoComplete="email" />
          </Field>
          <Field id="password" label={t('auth.password')} hint={t('auth.password_hint')} required>
            <input id="password" type="password" minLength={8} className={inputClass} value={f.password} onChange={set('password')}
              required autoComplete="new-password" aria-describedby="password-hint" />
          </Field>
          <Field id="institution" label={t('auth.institution')}>
            <select id="institution" className={inputClass} value={f.institution_id} onChange={set('institution_id')}>
              <option value="">{t('auth.institution_none')}</option>
              {insts.map((i) => <option key={i.id} value={i.id}>{i18n.language === 'as' && i.name_as ? i.name_as : i.name_en}</option>)}
            </select>
          </Field>
          <fieldset className="space-y-3 rounded-xl bg-brand-50 p-4">
            <legend className="px-1 font-semibold text-brand-900">{t('auth.consent_title')}</legend>
            <p className="text-sm text-slate-700">{t('auth.consent_intro')}</p>
            <label className="flex gap-3"><input type="checkbox" className="mt-1 h-5 w-5 accent-brand-700" checked={f.ai} onChange={set('ai')} />
              <span>{t('auth.consent_ai')}</span></label>
            <label className="flex gap-3"><input type="checkbox" className="mt-1 h-5 w-5 accent-brand-700" checked={f.share} onChange={set('share')} />
              <span>{t('auth.consent_share')}</span></label>
            <p className="text-xs text-slate-500">{t('auth.policy')}</p>
            {consentMsg && !f.ai && <p className="text-sm text-red-700" role="alert">{t('auth.consent_required')}</p>}
          </fieldset>
          <ErrorBox error={err} />
          <Button type="submit" busy={busy} className="w-full">{t('auth.submit_signup')}</Button>
          <p className="text-center text-sm"><Link to="/login" className="font-medium text-brand-800 underline">{t('auth.have_account')}</Link></p>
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
          <p className="text-center text-sm"><Link to="/language" className="font-medium text-brand-800 underline">{t('auth.no_account')}</Link></p>
        </form>
      </Card>
    </div>
  )
}
