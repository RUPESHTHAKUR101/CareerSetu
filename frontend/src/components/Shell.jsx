// App shell: public top bar, signed-in sidebar + slim top bar, and a bottom tab bar with a "More" sheet on mobile.
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  BarChart3, Bot, Briefcase, ClipboardList, Compass, FileText, History, LayoutDashboard, LogOut, Map, Menu,
  Moon, MoreHorizontal, PanelLeftClose, PanelLeftOpen, PenLine, Settings, Sun, Target, TrendingUp, Users, X,
} from 'lucide-react'
import { useAuth } from '../auth'
import { useTheme } from '../theme'
import BackButton from './BackButton'
import { Avatar, Button, cx, IconButton, Modal } from './ui'
import { StatusDot } from './StatusDot'

export function Logo({ dark = false, compact = false }) {
  const { t } = useTranslation()
  return (
    <Link to="/" className="flex items-center gap-2.5 rounded-ctl" aria-label={t('app.name')}>
      <img src="/favicon.svg" alt="" className="h-8 w-8" />
      {!compact && (
        <span className="hidden leading-tight min-[480px]:block">
          <span className={cx('block font-display text-[1.15rem] font-semibold', dark ? 'text-white' : 'text-ink-900')}>{t('app.name')}</span>
          <span className={cx('block text-[11px] font-medium', dark ? 'text-muga-300' : 'text-muga-700')} lang="as">কেৰিয়াৰ সেতু</span>
        </span>
      )}
    </Link>
  )
}

// "অসমীয়া | English", one tap away everywhere; switching keeps page state (no reload, no logout).
export function LanguageToggle({ dark = false }) {
  const { t, i18n } = useTranslation()
  const { setLang } = useAuth()
  return (
    <div role="group" aria-label={t('lang.switch_to')}
      className={cx('inline-flex rounded-ctl p-0.5', dark ? 'bg-white/10 ring-1 ring-white/20' : 'border border-line bg-ink-50')}>
      {['as', 'en'].map((l) => (
        <button key={l} type="button" lang={l} aria-pressed={i18n.language === l} onClick={() => setLang(l)}
          className={cx('min-h-[36px] rounded-lg px-3 text-sm font-semibold transition-colors',
            i18n.language === l ? (dark ? 'bg-white text-ink-900' : 'bg-surface text-ink-900 shadow-card')
              : (dark ? 'text-white/85 hover:text-white' : 'text-muted hover:text-ink-800'))}>
          {l === 'as' ? 'অসমীয়া' : 'English'}
        </button>
      ))}
    </div>
  )
}

export function ThemeToggle() {
  const { t } = useTranslation()
  const { theme, toggle } = useTheme()
  return <IconButton label={t(theme === 'dark' ? 'theme.to_light' : 'theme.to_dark')} icon={theme === 'dark' ? Sun : Moon} onClick={toggle} />
}

function SkipLink() {
  const { t } = useTranslation()
  return (
    <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[70] focus:rounded-ctl focus:bg-surface focus:px-4 focus:py-2 focus:text-ink-900 focus:shadow-pop">
      {t('app.skip')}
    </a>
  )
}

// ── Logged-out ──────────────────────────────────────────────────────────────
export function PublicLayout() {
  const { t } = useTranslation()
  const { user } = useAuth()
  const [open, setOpen] = useState(false)
  const loc = useLocation()
  useEffect(() => setOpen(false), [loc.pathname])
  const home = user ? (user.role === 'student' ? '/dashboard' : '/officer') : null
  const links = [['/#how', 'landing.nav_how'], ['/#features', 'landing.nav_features'], ['/#paths', 'landing.nav_paths'], ['/#trust', 'landing.nav_trust']]
  return (
    <div className="relative min-h-screen overflow-x-clip bg-page">
      <SkipLink />
      <header className="sticky top-0 z-30 border-b border-line/70 bg-page/85 backdrop-blur">
        <div className="mx-auto flex max-w-content items-center gap-3 px-4 py-3">
          <Logo />
          <nav className="ml-6 hidden items-center gap-1 lg:flex" aria-label={t('nav.main')}>
            {links.map(([to, k]) => <a key={to} href={to} className="rounded-ctl px-3 py-2 text-sm font-medium text-muted hover:text-ink-900">{t(k)}</a>)}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <LanguageToggle />
            <ThemeToggle />
            {home ? (
              <Button as={Link} to={home} size="sm" className="hidden sm:inline-flex">{t('nav.open_app')}</Button>
            ) : (<>
              <Link to="/login" className="hidden rounded-ctl px-3 py-2 text-sm font-semibold text-ink-800 hover:bg-ink-50 sm:block">{t('nav.login')}</Link>
              <Button as={Link} to="/language" size="sm" className="hidden sm:inline-flex">{t('landing.cta')}</Button>
            </>)}
            <button type="button" className="inline-flex h-11 w-11 items-center justify-center rounded-ctl hover:bg-ink-50 lg:hidden"
              aria-expanded={open} aria-controls="public-menu" aria-label={t('nav.menu')} onClick={() => setOpen((o) => !o)}>
              {open ? <X className="h-5 w-5" aria-hidden="true" /> : <Menu className="h-5 w-5" aria-hidden="true" />}
            </button>
          </div>
        </div>
        {open && (
          <nav id="public-menu" className="space-y-1 border-t border-line px-4 pb-4 pt-2 lg:hidden" aria-label={t('nav.main')}>
            {links.map(([to, k]) => <a key={to} href={to} onClick={() => setOpen(false)} className="block rounded-ctl px-3 py-2.5 font-medium text-body hover:bg-ink-50">{t(k)}</a>)}
            <div className="flex gap-2 pt-2">
              {home ? <Button as={Link} to={home} className="flex-1">{t('nav.open_app')}</Button> : (<>
                <Button as={Link} to="/login" variant="secondary" className="flex-1">{t('nav.login')}</Button>
                <Button as={Link} to="/language" className="flex-1">{t('landing.cta')}</Button>
              </>)}
            </div>
          </nav>
        )}
      </header>
      <main id="main" tabIndex={-1} className="focus:outline-none"><Outlet /></main>
    </div>
  )
}

// Centered auth pages (language pick, signup, login) use the public top bar without the marketing links.
export function AuthLayout() {
  return (
    <div className="min-h-screen bg-page">
      <SkipLink />
      <header className="border-b border-line/70 bg-page">
        <div className="mx-auto flex max-w-content items-center justify-between gap-3 px-4 py-3">
          <Logo />
          <div className="flex items-center gap-2"><LanguageToggle /><ThemeToggle /></div>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="mx-auto max-w-content px-4 py-4 focus:outline-none sm:py-8"><BackButton /><Outlet /></main>
    </div>
  )
}

// ── Logged-in ───────────────────────────────────────────────────────────────
export const STUDENT_NAV = [
  { to: '/dashboard', key: 'nav.dashboard', icon: LayoutDashboard, mobile: true },
  { to: '/confirm', key: 'nav.resume', icon: FileText },
  { to: '/careers', key: 'nav.careers', icon: Compass, also: ['/explore'] },
  { to: '/score', key: 'nav.score', icon: Target, mobile: true },
  { to: '/roadmap', key: 'nav.roadmap', icon: Map, mobile: true },
  { to: '/progress', key: 'nav.progress', icon: TrendingUp },
  { to: '/chat', key: 'nav.chat', icon: Bot, mobile: true },
  { to: '/jobs', key: 'nav.jobs', icon: Briefcase },
  { to: '/applications', key: 'nav.applications', icon: ClipboardList },
  { to: '/drafts', key: 'nav.drafts', icon: PenLine },
  { to: '/history', key: 'nav.history', icon: History },
  { to: '/settings', key: 'nav.settings', icon: Settings },
]
export const OFFICER_NAV = [
  { to: '/officer', key: 'nav.cohort', icon: BarChart3, mobile: true, end: true },
  { to: '/officer/openings', key: 'nav.openings', icon: Briefcase, mobile: true },
  { to: '/officer/students', key: 'nav.students', icon: Users, mobile: true },
  { to: '/settings', key: 'nav.settings', icon: Settings, mobile: true },
]

const COLLAPSE = 'cs_sidebar_collapsed'

export function AppShell() {
  const { t, i18n } = useTranslation()
  const { user, logout } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const items = user?.role === 'student' ? STUDENT_NAV : OFFICER_NAV
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem(COLLAPSE) === '1' } catch { return false } })
  const [more, setMore] = useState(false)
  const [menu, setMenu] = useState(false)
  useEffect(() => { try { localStorage.setItem(COLLAPSE, collapsed ? '1' : '0') } catch { /* ignore */ } }, [collapsed])
  useEffect(() => { setMore(false); setMenu(false) }, [loc.pathname])
  const current = items.find((i) => (i.end ? loc.pathname === i.to : [i.to, ...(i.also || [])].some((p) => loc.pathname.startsWith(p))))
  const doLogout = () => { logout(); nav('/') }
  const mobileItems = items.filter((i) => i.mobile)
  const isStudent = user?.role === 'student'

  const linkCls = ({ isActive }) => cx('group relative flex min-h-[42px] items-center gap-3 rounded-ctl px-3 text-[0.94rem] font-medium transition-colors',
    isActive ? 'bg-white/10 text-white' : 'text-ink-100/80 hover:bg-white/5 hover:text-white', collapsed && 'justify-center px-0')

  return (
    <div className="relative min-h-screen overflow-x-clip bg-page lg:flex">
      <SkipLink />
      {/* Sidebar (desktop) */}
      <div className={cx('hidden shrink-0 bg-ink-900 lg:block', collapsed ? 'w-[76px]' : 'w-64')}>
      <aside className="sticky top-0 flex h-screen flex-col text-white" aria-label={t('nav.main')}>
        <div className={cx('flex items-center gap-2 px-4 py-4', collapsed && 'justify-center px-2')}>
          <Logo dark compact={collapsed} />
        </div>
        <div className="gamosa-stripe mx-4 opacity-80" aria-hidden="true" />
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-4 scrollbar-thin">
          {items.map(({ to, key, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={linkCls} title={collapsed ? t(key) : undefined}>
              {({ isActive }) => (<>
                {isActive && <span className="absolute left-0 top-2 bottom-2 w-[3px] rounded-r bg-muga-500" aria-hidden="true" />}
                <Icon className={cx('h-[18px] w-[18px] shrink-0', isActive ? 'text-muga-300' : '')} aria-hidden="true" />
                {!collapsed && <span className="truncate">{t(key)}</span>}
                {collapsed && <span className="sr-only">{t(key)}</span>}
              </>)}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-white/10 p-3">
          <button type="button" onClick={() => setCollapsed((c) => !c)}
            className={cx('flex min-h-[40px] w-full items-center gap-3 rounded-ctl px-3 text-sm text-ink-100/80 hover:bg-white/5 hover:text-white', collapsed && 'justify-center px-0')}
            aria-label={collapsed ? t('nav.expand') : t('nav.collapse')}>
            {collapsed ? <PanelLeftOpen className="h-[18px] w-[18px]" aria-hidden="true" /> : <PanelLeftClose className="h-[18px] w-[18px]" aria-hidden="true" />}
            {!collapsed && t('nav.collapse')}
          </button>
        </div>
      </aside>
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Slim top bar */}
        <header className="sticky top-0 z-30 border-b border-line/70 bg-page/90 backdrop-blur">
          <div className="mx-auto flex max-w-content items-center gap-3 px-4 py-2.5">
            <div className="lg:hidden"><Logo compact /></div>
            <p className="min-w-0 flex-1 truncate font-semibold text-body">{current ? t(current.key) : ''}</p>
            {!isStudent && <StatusDot />}
            <LanguageToggle />
            <ThemeToggle />
            <div className="relative">
              <button type="button" aria-haspopup="menu" aria-expanded={menu} onClick={() => setMenu((m) => !m)}
                className="flex h-11 items-center gap-2 rounded-ctl px-1.5 hover:bg-ink-50" aria-label={t('nav.account')}>
                <Avatar name={user?.full_name} />
              </button>
              {menu && (
                <div role="menu" className="absolute right-0 top-12 z-40 w-60 rounded-card border border-line bg-surface p-1.5 shadow-pop">
                  <div className="px-3 py-2">
                    <p className="truncate font-semibold" lang={i18n.language}>{user?.full_name}</p>
                    <p className="truncate text-xs text-muted">{user?.email}</p>
                  </div>
                  <Link role="menuitem" to="/settings" className="flex min-h-[40px] items-center gap-2 rounded-lg px-3 text-sm hover:bg-ink-50">
                    <Settings className="h-4 w-4" aria-hidden="true" />{t('nav.settings')}</Link>
                  <button role="menuitem" type="button" onClick={doLogout} className="flex min-h-[40px] w-full items-center gap-2 rounded-lg px-3 text-sm text-gamosa-700 hover:bg-gamosa-100/60">
                    <LogOut className="h-4 w-4" aria-hidden="true" />{t('nav.logout')}</button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main id="main" tabIndex={-1} className="mx-auto w-full min-w-0 max-w-content flex-1 px-4 pb-28 pt-3 focus:outline-none sm:pt-4 lg:pb-12">
          <BackButton />
          <Outlet />
        </main>
      </div>

      {/* Bottom tab bar (mobile) */}
      <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface/95 backdrop-blur lg:hidden" aria-label={t('nav.main')}>
        <ul className="mx-auto flex max-w-lg">
          {mobileItems.map(({ to, key, icon: Icon, end }) => (
            <li key={to} className="flex-1">
              <NavLink to={to} end={end} className={({ isActive }) => cx('flex min-h-[58px] flex-col items-center justify-center gap-0.5 text-[11px] font-medium',
                isActive ? 'text-ink-900' : 'text-muted')}>
                {({ isActive }) => (<>
                  <Icon className={cx('h-5 w-5', isActive && 'text-muga-600')} aria-hidden="true" />
                  <span className="max-w-full truncate px-1">{t(key)}</span>
                </>)}
              </NavLink>
            </li>
          ))}
          {isStudent && (
            <li className="flex-1">
              <button type="button" onClick={() => setMore(true)} aria-haspopup="dialog"
                className="flex min-h-[58px] w-full flex-col items-center justify-center gap-0.5 text-[11px] font-medium text-muted">
                <MoreHorizontal className="h-5 w-5" aria-hidden="true" /><span>{t('nav.more')}</span>
              </button>
            </li>
          )}
        </ul>
      </nav>
      <Modal open={more} onClose={() => setMore(false)} title={t('nav.more')}>
        <ul className="grid grid-cols-2 gap-2">
          {items.filter((i) => !i.mobile).map(({ to, key, icon: Icon }) => (
            <li key={to}><NavLink to={to} className={({ isActive }) => cx('flex min-h-[52px] items-center gap-2 rounded-ctl border px-3 font-medium',
              isActive ? 'border-muga-500 bg-muga-100/50' : 'border-line hover:bg-ink-50')}>
              <Icon className="h-5 w-5 text-ink-700" aria-hidden="true" />{t(key)}</NavLink></li>
          ))}
          <li className="col-span-2"><button type="button" onClick={doLogout} className="flex min-h-[52px] w-full items-center gap-2 rounded-ctl border border-line px-3 font-medium text-gamosa-700">
            <LogOut className="h-5 w-5" aria-hidden="true" />{t('nav.logout')}</button></li>
        </ul>
      </Modal>
    </div>
  )
}
