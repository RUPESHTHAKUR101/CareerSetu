import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'

export function LanguageToggle() {
  const { t, i18n } = useTranslation()
  const { setLang } = useAuth()
  const current = i18n.language
  return (
    <div role="group" aria-label={t('lang.switch_to')} className="inline-flex rounded-xl bg-brand-900/30 p-0.5">
      {['as', 'en'].map((l) => (
        <button
          key={l}
          type="button"
          lang={l}
          aria-pressed={current === l}
          onClick={() => setLang(l)}
          className={`min-h-[40px] rounded-lg px-3 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-400 ${
            current === l ? 'bg-white text-brand-800' : 'text-white hover:bg-white/10'
          }`}
        >
          {l === 'as' ? 'অসমীয়া' : 'English'}
        </button>
      ))}
    </div>
  )
}

export default function Header() {
  const { t } = useTranslation()
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const links = !user ? [] : user.role === 'student'
    ? [['/score', 'nav.score'], ['/roadmap', 'nav.roadmap'], ['/chat', 'nav.chat'], ['/jobs', 'nav.jobs'], ['/history', 'nav.history']]
    : [['/officer', 'nav.dashboard']]
  const linkCls = ({ isActive }) =>
    `block rounded-lg px-3 py-2 font-medium ${isActive ? 'bg-white/15 text-white' : 'text-brand-50 hover:bg-white/10'}`
  return (
    <header className="sticky top-0 z-20 bg-brand-800 text-white shadow">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:px-3 focus:py-2 focus:text-brand-900">
        {t('app.skip')}
      </a>
      <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-2.5">
        <Link to="/" className="flex items-center gap-2 font-bold" aria-label={t('app.name')}>
          <img src="/favicon.svg" alt="" className="h-8 w-8" />
          <span className="text-lg">{t('app.name')}</span>
        </Link>
        <nav className="ml-4 hidden items-center gap-1 lg:flex" aria-label="Main">
          {links.map(([to, key]) => <NavLink key={to} to={to} className={linkCls}>{t(key)}</NavLink>)}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <LanguageToggle />
          {user ? (
            <button className="hidden rounded-lg px-3 py-2 text-sm font-medium hover:bg-white/10 lg:block"
              onClick={() => { logout(); nav('/') }}>{t('nav.logout')}</button>
          ) : (
            <Link to="/login" className="hidden rounded-lg px-3 py-2 text-sm font-medium hover:bg-white/10 sm:block">{t('nav.login')}</Link>
          )}
          {user && (
            <button className="rounded-lg p-2 hover:bg-white/10 lg:hidden" aria-expanded={open} aria-controls="mobile-nav"
              aria-label={t('nav.menu')} onClick={() => setOpen((o) => !o)}>
              <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
            </button>
          )}
        </div>
      </div>
      {user && open && (
        <nav id="mobile-nav" className="space-y-1 border-t border-white/10 px-4 pb-3 pt-2 lg:hidden" aria-label="Main">
          {links.map(([to, key]) => <NavLink key={to} to={to} className={linkCls} onClick={() => setOpen(false)}>{t(key)}</NavLink>)}
          <button className="block w-full rounded-lg px-3 py-2 text-left font-medium text-brand-50 hover:bg-white/10"
            onClick={() => { setOpen(false); logout(); nav('/') }}>{t('nav.logout')}</button>
        </nav>
      )}
    </header>
  )
}
