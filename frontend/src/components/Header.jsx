import { useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { AnimatePresence, motion, useMotionValueEvent, useScroll, useTransform } from 'framer-motion'
import { Bot, Briefcase, ChevronDown, Command, Gauge, History, ListChecks, LogOut, Map, Menu, Moon, Sparkles, Sun, User, UserCog, X } from 'lucide-react'
import { useAuth } from '../auth'
import { useMedia } from '../hooks'
import { lockScroll } from '../smoothScroll'
import { useTheme } from '../theme'
import CommandPalette from './CommandPalette'

const spring = { type: 'spring', damping: 22, stiffness: 180 }
// filter returns to none at the end, so the pill does not stay on an extra layer for no reason.
const navVariants = {
  hidden: { opacity: 0, y: -20, filter: 'blur(8px)' },
  show: { opacity: 1, y: 0, filter: 'blur(0px)', transitionEnd: { filter: 'none' }, transition: { ...spring, staggerChildren: 0.05 } },
}
const groupVariants = { hidden: { opacity: 0, y: -6 }, show: { opacity: 1, y: 0, transition: spring } }
const panelVariants = {
  hidden: { opacity: 0, y: 8, filter: 'blur(6px)' },
  show: { opacity: 1, y: 0, filter: 'blur(0px)', transition: { ...spring, staggerChildren: 0.05 } },
}
const rowVariants = { hidden: { opacity: 0, y: 8 }, show: { opacity: 1, y: 0, transition: spring } }

const iconBtn = 'relative grid size-10 shrink-0 place-items-center rounded-full text-on-pill-icon transition-colors hover:bg-on-pill/5 hover:text-on-pill'
const linkCls = 'whitespace-nowrap py-3 text-[15px] font-semibold transition-colors duration-200'
const navLinkCls = ({ isActive }) => `${linkCls} ${isActive ? 'text-on-pill' : 'text-on-pill-muted hover:text-on-pill'}`
const glass = 'border border-pill-line bg-pill shadow-nav'
const cta = 'inline-flex items-center justify-center whitespace-nowrap rounded-full bg-nav-accent font-semibold text-on-nav-accent transition-[transform,background-color,height] duration-150 ease-out hover:bg-accent-hover active:scale-[0.96]'

const TOOLS = {
  score: { to: '/score', label: 'nav.score', hint: 'nav.d_score', icon: Gauge },
  roadmap: { to: '/roadmap', label: 'nav.roadmap', hint: 'nav.d_roadmap', icon: Map },
  chat: { to: '/chat', label: 'nav.chat', hint: 'nav.d_chat', icon: Bot },
  jobs: { to: '/jobs', label: 'nav.jobs', hint: 'nav.d_jobs', icon: Briefcase },
  explore: { to: '/explore', label: 'nav.recommendations', hint: 'nav.d_recommendations', icon: Sparkles },
  gap: { to: '/gap', label: 'nav.gap', hint: 'nav.d_gap', icon: ListChecks },
  profile: { to: '/profile', label: 'nav.profile', hint: 'nav.d_profile', icon: UserCog },
}

function AiTag() {
  const { t } = useTranslation()
  return <span className="ml-2 rounded-full border border-nav-accent/20 bg-tint px-2 py-0.5 text-[11px] font-bold text-on-tint">{t('nav.ai_tag')}</span>
}

export function LanguageToggle({ className = '' }) {
  const { t, i18n } = useTranslation()
  const { setLang } = useAuth()
  return (
    <div role="group" aria-label={t('lang.switch_to')} className={`rounded-full bg-on-pill/10 p-0.5 ${className}`}>
      {['as', 'en'].map((l) => (
        <button key={l} type="button" lang={l} aria-pressed={i18n.language === l} onClick={() => setLang(l)}
          className={`min-h-[36px] whitespace-nowrap rounded-full px-3 text-sm font-semibold transition-colors ${i18n.language === l ? 'bg-pill text-on-pill shadow-card' : 'text-on-pill-muted hover:text-on-pill'}`}>
          {l === 'as' ? 'অসমীয়া' : 'English'}
        </button>
      ))}
    </div>
  )
}

export function ThemeToggle({ className = '' }) {
  const { t } = useTranslation()
  const { theme, toggle } = useTheme()
  const label = t(theme === 'dark' ? 'theme.to_light' : 'theme.to_dark')
  const Icon = theme === 'dark' ? Sun : Moon
  return (
    <button type="button" onClick={toggle} aria-label={label} title={label} className={`${iconBtn} ${className}`}>
      <Icon className="size-5" aria-hidden="true" />
    </button>
  )
}

// Open state for a panel: closes on Escape (focus back on the trigger) and on a click outside. With hover, a mouse
// opens it and a click keeps it open; touch and keyboard toggle it with click.
function usePopover(pathname) {
  const [open, setOpen] = useState(false)
  const root = useRef(null)
  const trigger = useRef(null)
  const timer = useRef(null)
  const hovering = useRef(false)
  useEffect(() => { setOpen(false) }, [pathname])
  useEffect(() => {
    if (!open) { hovering.current = false; return undefined }
    const down = (e) => { if (!root.current?.contains(e.target)) setOpen(false) }
    const key = (e) => { if (e.key === 'Escape') { setOpen(false); trigger.current?.focus() } }
    document.addEventListener('pointerdown', down)
    document.addEventListener('keydown', key)
    return () => { document.removeEventListener('pointerdown', down); document.removeEventListener('keydown', key) }
  }, [open])
  useEffect(() => () => clearTimeout(timer.current), [])
  const hover = {
    onPointerEnter: (e) => { if (e.pointerType === 'mouse') { clearTimeout(timer.current); hovering.current = true; setOpen(true) } },
    onPointerLeave: (e) => { if (e.pointerType === 'mouse') timer.current = setTimeout(() => setOpen(false), 120) },
  }
  const toggle = () => { if (!hovering.current) setOpen((o) => !o) }
  return { open, setOpen, root, trigger, hover, toggle }
}

function ToolLinks({ items, onPick }) {
  const { t } = useTranslation()
  return items.map(({ to, label, hint, icon: Icon }) => (
    <Link key={to} to={to} onClick={onPick} className="flex items-start gap-3 rounded-xl p-3 transition-colors hover:bg-on-pill/5">
      <Icon className="mt-0.5 size-5 shrink-0 text-nav-accent" aria-hidden="true" />
      <span>
        <span className="block text-sm font-semibold text-on-pill">{t(label)}</span>
        <span className="block text-xs text-on-pill-muted">{t(hint)}</span>
      </span>
    </Link>
  ))
}

function ToolsMenu({ label, items, pathname }) {
  const p = usePopover(pathname)
  return (
    <div ref={p.root} className="relative" {...p.hover}>
      <button ref={p.trigger} type="button" aria-expanded={p.open} aria-controls="tools-menu" onClick={p.toggle}
        className={`inline-flex items-center ${linkCls} ${p.open ? 'text-on-pill' : 'text-on-pill-muted hover:text-on-pill'}`}>
        {label}
        <ChevronDown className={`ml-1 size-4 transition-transform duration-200 ${p.open ? 'rotate-180' : ''}`} aria-hidden="true" />
      </button>
      <AnimatePresence>
        {p.open && (
          // The padding bridges the gap to the trigger, so a mouse crossing it does not close the panel.
          <div id="tools-menu" className="absolute left-1/2 top-full z-10 w-[260px] -translate-x-1/2 pt-4">
            <motion.div variants={panelVariants} initial="hidden" animate="show" exit="hidden" className={`rounded-2xl p-2 ${glass}`}>
              <ToolLinks items={items} onPick={() => p.setOpen(false)} />
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  )
}

function AccountMenu({ user, onLogout, pathname }) {
  const { t, i18n } = useTranslation()
  const p = usePopover(pathname)
  return (
    <div ref={p.root} className="relative">
      <button ref={p.trigger} type="button" aria-label={t('nav.account')} aria-expanded={p.open} aria-controls="account-menu" onClick={p.toggle} className={iconBtn}>
        <User className="size-5" aria-hidden="true" />
      </button>
      <AnimatePresence>
        {p.open && (
          <div id="account-menu" className="absolute right-0 top-full z-10 w-[260px] pt-5">
            <motion.div variants={panelVariants} initial="hidden" animate="show" exit="hidden" className={`rounded-2xl p-2 ${glass}`}>
              <div className="px-3 py-2">
                <p className="truncate text-sm font-semibold text-on-pill" lang={i18n.language}>{user.full_name}</p>
                <p className="truncate text-xs text-on-pill-muted">{user.email}</p>
              </div>
              {user.role === 'student' && (
                <Link to="/history" className="flex items-center gap-3 rounded-xl p-3 text-sm font-semibold text-on-pill transition-colors hover:bg-on-pill/5">
                  <History className="size-5 text-nav-accent" aria-hidden="true" />{t('nav.data')}
                </Link>
              )}
              <button type="button" onClick={onLogout} className="flex w-full items-center gap-3 rounded-xl p-3 text-left text-sm font-semibold text-on-pill transition-colors hover:bg-on-pill/5">
                <LogOut className="size-5 text-nav-accent" aria-hidden="true" />{t('nav.logout')}
              </button>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default function Header() {
  const { t, i18n } = useTranslation()
  const { user, logout, setLang } = useAuth()
  const { theme, toggle: toggleTheme } = useTheme()
  const nav = useNavigate()
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const [toolsOpen, setToolsOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  const [palette, setPalette] = useState(false)
  const { scrollY, scrollYProgress } = useScroll()
  // Unseen until the page has moved: on a page too short to scroll, the progress would read as a full, meaningless line.
  const lineOpacity = useTransform(scrollY, [0, 16], [0, 0.8])
  const sm = useMedia('(min-width: 640px)')
  const isStudent = user?.role === 'student'

  useEffect(() => { setOpen(false); setToolsOpen(false) }, [pathname])
  // Condenses past 40px.
  useMotionValueEvent(scrollY, 'change', (y) => setScrolled(y > 40))
  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key?.toLowerCase() === 'k') { e.preventDefault(); setOpen(false); setPalette((v) => !v) }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
  // The page behind stays still while the phone menu is open.
  useEffect(() => {
    if (!open) return undefined
    const before = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    lockScroll(true)
    const onKey = (e) => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', onKey)
    return () => { document.body.style.overflow = before; lockScroll(false); window.removeEventListener('keydown', onKey) }
  }, [open])

  const doLogout = () => { setOpen(false); logout(); nav('/') }
  const cmdKey = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘K' : 'Ctrl K'

  // What the bar links to depends on who is looking.
  const tools = !user ? [TOOLS.score, TOOLS.roadmap, TOOLS.chat, TOOLS.jobs] : isStudent ? [TOOLS.explore, TOOLS.gap, TOOLS.score, TOOLS.roadmap, TOOLS.profile] : null
  const toolsLabel = t(user ? 'nav.my_plan' : 'nav.what_you_get')
  const before = !user ? [['/#features', 'nav.features'], ['/#how', 'nav.how']] : []
  const after = !user ? [] : isStudent ? [['/dashboard', 'nav.dashboard'], ['/chat', 'nav.chat', true], ['/jobs', 'nav.jobs']] : [['/officer', 'nav.dashboard']]
  // On a computer these sit in the account menu, which the phone menu does not have.
  const phoneAccount = isStudent ? [['/profile', 'nav.profile'], ['/history', 'nav.data']] : []
  const ctaTo = !user ? '/language' : '/start'
  const ctaLabel = t(!user ? 'landing.cta' : 'nav.continue')
  // An officer's only page is already in the bar, so a button to it would just repeat it.
  const showCta = !user || isStudent

  const commands = useMemo(() => {
    const go = (to) => () => nav(to)
    const pages = !user
      ? [['landing.cta', '/language'], ['nav.login', '/login'], ['nav.how', '/#how'], ['nav.features', '/#features']]
      : isStudent
        ? [['nav.continue', '/start'], ['nav.dashboard', '/dashboard'], ['nav.profile', '/profile'], ['nav.recommendations', '/explore'], ['nav.gap', '/gap'],
          ['nav.score', '/score'], ['nav.roadmap', '/roadmap'], ['nav.chat', '/chat'], ['nav.jobs', '/jobs'], ['nav.history', '/history']]
        : [['nav.dashboard', '/officer']]
    const other = i18n.language === 'as' ? 'en' : 'as'
    return [
      ...pages.map(([key, to]) => ({ label: t(key), run: go(to) })),
      { label: t(theme === 'dark' ? 'theme.to_light' : 'theme.to_dark'), run: toggleTheme },
      { label: `${t('lang.switch_to')}: ${t(`lang.${other}`)}`, run: () => setLang(other) },
      ...(user ? [{ label: t('nav.logout'), run: doLogout }] : []),
    ]
  }, [user, isStudent, theme, i18n.language]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    // A fixed height, so the pill can shrink inside it without moving the page.
    <header className="pointer-events-none sticky top-0 z-50 mx-auto h-[68px] w-full max-w-7xl px-6 pt-3 sm:h-20 sm:pt-4 md:px-8 lg:px-12">
      <a href="#main" className="pointer-events-auto sr-only focus:not-sr-only focus:absolute focus:left-6 focus:top-6 focus:z-[60] focus:rounded-full focus:bg-surface focus:px-4 focus:py-2 focus:text-fg">
        {t('app.skip')}
      </a>
      {/* Two layers, so nothing fights: condensing here, and the entrance on the pill itself. */}
      <motion.div initial={false} animate={sm ? { maxWidth: scrolled ? '64rem' : '100%', height: scrolled ? 60 : 64 } : { maxWidth: '100%', height: 56 }}
        transition={{ type: 'spring', stiffness: 300, damping: 30 }} className="mx-auto w-full">
      <motion.div variants={navVariants} initial="hidden" animate="show"
        className={`nav-pill pointer-events-auto relative flex h-full items-center justify-between gap-3 rounded-full border border-pill-line px-3 shadow-nav transition-colors duration-300 sm:px-5 ${scrolled ? 'bg-pill' : 'bg-pill/95'}`}>
        <motion.div variants={groupVariants} className="shrink-0">
          <Link to="/" className="flex shrink-0 items-center gap-2 rounded-full" aria-label={t('app.name')}>
            {/* The full logo where there is room, the icon alone where there is not. Each is coloured for its theme. */}
            <img src={theme === 'dark' ? '/logo-mark-dark.png' : '/logo-mark.png'} alt="" className="size-7 min-[420px]:hidden lg:block xl:hidden" />
            <img src={theme === 'dark' ? '/logo-dark.png' : '/logo-light.png'} alt="" width="440" height="96" className="hidden h-7 w-auto min-[420px]:block lg:hidden xl:block" />
          </Link>
        </motion.div>

        <motion.nav variants={groupVariants} className="hidden shrink-0 items-center gap-6 lg:flex xl:gap-8" aria-label={t('nav.menu')}>
          {before.map(([to, key]) => <Link key={to} to={to} className={`${linkCls} text-on-pill-muted hover:text-on-pill`}>{t(key)}</Link>)}
          {tools && <ToolsMenu label={toolsLabel} items={tools} pathname={pathname} />}
          {after.map(([to, key, ai]) => (
            <NavLink key={to} to={to} className={navLinkCls}>{t(key)}{ai && <AiTag />}</NavLink>
          ))}
        </motion.nav>

        <motion.div variants={groupVariants} className="flex shrink-0 items-center gap-2 sm:gap-3">
          <LanguageToggle className="hidden lg:flex" />
          <ThemeToggle className="hidden lg:grid" />
          <button type="button" aria-label={t('nav.search')} onClick={() => setPalette(true)} className={`group hidden lg:grid ${iconBtn}`}>
            <Command className="size-5" aria-hidden="true" />
            <span role="tooltip" className="pointer-events-none absolute left-1/2 top-full mt-3 -translate-x-1/2 whitespace-nowrap rounded-lg bg-pill px-2.5 py-1 text-xs text-on-pill opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
              {t('nav.search')} {cmdKey}
            </span>
          </button>
          <div className="hidden lg:block">
            {user
              ? <AccountMenu user={user} onLogout={doLogout} pathname={pathname} />
              : <Link to="/login" aria-label={t('nav.login')} className={iconBtn}><User className="size-5" aria-hidden="true" /></Link>}
          </div>
          {showCta && <Link to={ctaTo} className={`${cta} h-10 px-5 text-sm lg:px-6 lg:text-[15px] ${scrolled ? '' : 'sm:h-11'}`}>{ctaLabel}</Link>}
          <button type="button" className={`${iconBtn} lg:hidden`} aria-expanded={open} aria-controls="mobile-nav" aria-label={t('nav.menu')} onClick={() => setOpen((o) => !o)}>
            {open ? <X className="size-5" aria-hidden="true" /> : <Menu className="size-5" aria-hidden="true" />}
          </button>
        </motion.div>
        {/* How far down the page you are. */}
        <motion.span style={{ scaleX: scrollYProgress, opacity: lineOpacity }} className="pointer-events-none absolute inset-x-8 bottom-0 h-0.5 origin-left bg-nav-accent will-change-transform" aria-hidden="true" />
      </motion.div>
      </motion.div>

      <AnimatePresence>
        {open && (
          <motion.nav id="mobile-nav" aria-label={t('nav.menu')} variants={panelVariants} initial="hidden" animate="show" exit="hidden"
            data-lenis-prevent className={`pointer-events-auto absolute inset-x-6 top-full mt-2 max-h-[calc(100dvh-5.5rem)] overflow-y-auto rounded-3xl p-3 md:inset-x-8 lg:hidden ${glass}`}>
            {[
              ...before.map(([to, key]) => (
                <motion.div key={to} variants={rowVariants}>
                  <Link to={to} onClick={() => setOpen(false)} className="flex min-h-[48px] items-center rounded-2xl px-3 font-semibold text-on-pill-muted transition-colors hover:bg-on-pill/5 hover:text-on-pill">{t(key)}</Link>
                </motion.div>
              )),
              ...(tools ? [(
                <motion.div key="tools" variants={rowVariants}>
                  <button type="button" aria-expanded={toolsOpen} aria-controls="mobile-tools" onClick={() => setToolsOpen((v) => !v)}
                    className="flex min-h-[48px] w-full items-center justify-between rounded-2xl px-3 text-left font-semibold text-on-pill-muted transition-colors hover:bg-on-pill/5 hover:text-on-pill">
                    {toolsLabel}
                    <ChevronDown className={`size-4 transition-transform duration-200 ${toolsOpen ? 'rotate-180' : ''}`} aria-hidden="true" />
                  </button>
                  <AnimatePresence initial={false}>
                    {toolsOpen && (
                      <motion.div id="mobile-tools" initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.2 }} className="overflow-hidden">
                        <ToolLinks items={tools} onPick={() => setOpen(false)} />
                      </motion.div>
                    )}
                  </AnimatePresence>
                </motion.div>
              )] : []),
              ...[...after, ...phoneAccount].map(([to, key, ai]) => (
                <motion.div key={to} variants={rowVariants}>
                  <NavLink to={to} onClick={() => setOpen(false)} className={({ isActive }) => `flex min-h-[48px] items-center rounded-2xl px-3 font-semibold transition-colors hover:bg-on-pill/5 ${isActive ? 'text-on-pill' : 'text-on-pill-muted hover:text-on-pill'}`}>
                    {t(key)}{ai && <AiTag />}
                  </NavLink>
                </motion.div>
              )),
            ]}
            <motion.div variants={rowVariants} className="mt-2 flex flex-wrap items-center gap-1 border-t border-on-pill/10 pt-3">
              <LanguageToggle className="flex" />
              <ThemeToggle />
              <button type="button" aria-label={t('nav.search')} onClick={() => { setOpen(false); setPalette(true) }} className={iconBtn}><Command className="size-5" aria-hidden="true" /></button>
              {user
                ? <button type="button" aria-label={t('nav.logout')} onClick={doLogout} className={iconBtn}><LogOut className="size-5" aria-hidden="true" /></button>
                : <Link to="/login" aria-label={t('nav.login')} onClick={() => setOpen(false)} className={iconBtn}><User className="size-5" aria-hidden="true" /></Link>}
            </motion.div>
            <motion.div variants={rowVariants} className="mt-3">
              {showCta && <Link to={ctaTo} onClick={() => setOpen(false)} className={`${cta} h-11 w-full`}>{ctaLabel}</Link>}
            </motion.div>
          </motion.nav>
        )}
      </AnimatePresence>
      <CommandPalette open={palette} onClose={() => setPalette(false)} items={commands} />
    </header>
  )
}
