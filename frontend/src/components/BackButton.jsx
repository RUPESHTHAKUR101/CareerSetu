import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'

const TRAIL = 'cs_trail'
const AUTH_PAGES = ['/language', '/signup', '/login']

const readTrail = () => {
  try {
    return JSON.parse(sessionStorage.getItem(TRAIL)) || {}
  } catch {
    return {}
  }
}

// A logged-in student has no reason to land on the sign-up form, and a logged-out visitor would be bounced from
// a student page straight back to the login form. An unknown entry (null) is assumed to be fine.
const canReturnTo = (path, user) => {
  if (!path) return true
  return user ? !AUTH_PAGES.includes(path) : path === '/' || AUTH_PAGES.includes(path)
}

// Returns to the previous page. React Router numbers each history entry (history.state.idx), so remembering the path
// of each one lets Back step over the pages above. With nothing to return to, it goes to the opening page.
export default function BackButton() {
  const { t } = useTranslation()
  const { user } = useAuth()
  const nav = useNavigate()
  const { pathname } = useLocation()
  useEffect(() => {
    const idx = window.history.state?.idx ?? 0
    try { sessionStorage.setItem(TRAIL, JSON.stringify({ ...readTrail(), [idx]: pathname })) } catch { /* ignore */ }
  }, [pathname])
  if (pathname === '/') return null
  const back = () => {
    const trail = readTrail()
    const idx = window.history.state?.idx ?? 0
    let to = idx - 1
    while (to >= 0 && !canReturnTo(trail[to], user)) to -= 1
    if (to >= 0) nav(to - idx)
    else nav('/')
  }
  return (
    <button type="button" onClick={back}
      className="-ml-2 mb-3 inline-flex min-h-[44px] items-center gap-2 rounded-lg px-2 font-semibold text-muted transition-colors hover:bg-subtle hover:text-fg">
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M19 12H5m6-6-6 6 6 6" />
      </svg>
      {t('common.back')}
    </button>
  )
}
