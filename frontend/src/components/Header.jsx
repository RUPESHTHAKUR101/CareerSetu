import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { useTheme } from '../theme'

const barButton = 'rounded-lg font-semibold text-muted transition-colors hover:bg-subtle hover:text-fg'

export function LanguageToggle() {
  const { t, i18n } = useTranslation()
  const { setLang } = useAuth()
  const current = i18n.language
  return (
    <div role="group" aria-label={t('lang.switch_to')} className="inline-flex rounded-lg bg-subtle p-0.5">
      {['as', 'en'].map((l) => (
        <button
          key={l}
          type="button"
          lang={l}
          aria-pressed={current === l}
          onClick={() => setLang(l)}
          className={`min-h-[36px] rounded-md px-2.5 text-sm font-semibold transition-colors ${
            current === l ? 'border border-line bg-surface text-fg shadow-card' : 'text-muted hover:text-fg'
          }`}
        >
          {l === 'as' ? 'অসমীয়া' : 'English'}
        </button>
      ))}
    </div>
  )
}

export function ThemeToggle() {
  const { t } = useTranslation()
  const { theme, toggle } = useTheme()
  const label = t(theme === 'dark' ? 'theme.to_light' : 'theme.to_dark')
  return (
    <button type="button" onClick={toggle} aria-label={label} title={label}
      className={`flex h-10 w-10 shrink-0 items-center justify-center ${barButton}`}>
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {theme === 'dark'
          ? <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>
          : <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />}
      </svg>
    </button>
  )
}

export default function Header() {
  const { t } = useTranslation()
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const { pathname } = useLocation()
  useEffect(() => { setOpen(false) }, [pathname])
  const links = !user ? [] : user.role === 'student'
    ? [['/score', 'nav.score'], ['/roadmap', 'nav.roadmap'], ['/chat', 'nav.chat'], ['/jobs', 'nav.jobs'], ['/history', 'nav.history']]
    : [['/officer', 'nav.dashboard']]
  const linkCls = ({ isActive }) =>
    `block whitespace-nowrap rounded-lg px-3 py-2 font-semibold transition-colors ${isActive ? 'bg-accent-soft text-accent' : 'text-muted hover:bg-subtle hover:text-fg'}`
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-surface" onKeyDown={(e) => { if (e.key === 'Escape') setOpen(false) }}>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-30 focus:rounded-lg focus:bg-accent focus:px-3 focus:py-2 focus:text-on-accent">
        {t('app.skip')}
      </a>
      <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-2.5">
        <Link to="/" className="flex shrink-0 items-center gap-2 rounded-lg font-bold" aria-label={t('app.name')}>
          <img src="/favicon.svg" alt="" className="h-8 w-8" />
          <span className="hidden whitespace-nowrap min-[480px]:inline">{t('app.name')}</span>
        </Link>
        <nav className="ml-3 hidden items-center gap-1 lg:flex" aria-label={t('nav.menu')}>
          {links.map(([to, key]) => <NavLink key={to} to={to} className={linkCls}>{t(key)}</NavLink>)}
        </nav>
        <div className="ml-auto flex items-center gap-1 sm:gap-2">
          <LanguageToggle />
          <ThemeToggle />
          {user ? (
            <button type="button" className={`hidden whitespace-nowrap px-3 py-2 lg:block ${barButton}`}
              onClick={() => { logout(); nav('/') }}>{t('nav.logout')}</button>
          ) : (
            <Link to="/login" className={`whitespace-nowrap px-2 py-2 sm:px-3 ${barButton}`}>{t('nav.login')}</Link>
          )}
          {user && (
            <button type="button" className={`flex h-10 w-10 shrink-0 items-center justify-center lg:hidden ${barButton}`} aria-expanded={open} aria-controls="mobile-nav"
              aria-label={t('nav.menu')} onClick={() => setOpen((o) => !o)}>
              <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden="true"><path d={open ? 'M6 6l12 12M18 6L6 18' : 'M4 6h16M4 12h16M4 18h16'} stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
            </button>
          )}
        </div>
      </div>
      {user && open && (
        <nav id="mobile-nav" className="space-y-1 border-t border-line px-4 pb-3 pt-2 lg:hidden" aria-label={t('nav.menu')}>
          {links.map(([to, key]) => <NavLink key={to} to={to} className={linkCls} onClick={() => setOpen(false)}>{t(key)}</NavLink>)}
          <button type="button" className={`block w-full px-3 py-2 text-left ${barButton}`}
            onClick={() => { setOpen(false); logout(); nav('/') }}>{t('nav.logout')}</button>
        </nav>
      )}
    </header>
  )
}
