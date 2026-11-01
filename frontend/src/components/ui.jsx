import { useTranslation } from 'react-i18next'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../auth'

export function Button({ variant = 'primary', className = '', busy = false, children, ...props }) {
  const styles = {
    primary: 'bg-brand-700 text-white hover:bg-brand-800 disabled:bg-brand-700/50',
    secondary: 'bg-white text-brand-800 border border-brand-700 hover:bg-brand-50 disabled:opacity-50',
    ghost: 'text-brand-800 hover:bg-brand-50 disabled:opacity-50',
    danger: 'bg-red-700 text-white hover:bg-red-800',
  }
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 font-semibold transition focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-accent-500 min-h-[44px] ${styles[variant]} ${className}`}
      disabled={busy || props.disabled}
      aria-busy={busy || undefined}
      {...props}
    >
      {busy && <Spinner small />}
      {children}
    </button>
  )
}

export function Card({ className = '', children, as: Tag = 'section', ...props }) {
  return <Tag className={`rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-6 ${className}`} {...props}>{children}</Tag>
}

export function Field({ id, label, hint, children, required }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block font-medium text-slate-800">
        {label} {required && <span className="text-red-700" aria-hidden="true">*</span>}
      </label>
      {children}
      {hint && <p id={`${id}-hint`} className="text-sm text-slate-600">{hint}</p>}
    </div>
  )
}

export const inputClass =
  'w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-slate-900 placeholder:text-slate-400 focus:border-brand-700 focus:outline-none focus:ring-2 focus:ring-brand-500/40'

export function Spinner({ small }) {
  return (
    <span
      className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${small ? 'h-4 w-4' : 'h-6 w-6'}`}
      aria-hidden="true"
    />
  )
}

export function Loading({ label }) {
  const { t } = useTranslation()
  return (
    <div className="flex items-center gap-3 py-8 text-brand-800" role="status" aria-live="polite">
      <Spinner /> <span>{label || t('common.loading')}</span>
    </div>
  )
}

export function ErrorBox({ error, onRetry }) {
  const { t, i18n } = useTranslation()
  if (!error) return null
  const msg = typeof error.text === 'function' ? error.text(i18n.language) : t('common.error')
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-red-800" role="alert">
      <p>{msg}</p>
      {onRetry && <button className="mt-2 font-semibold underline" onClick={onRetry}>{t('common.retry')}</button>}
    </div>
  )
}

export function Badge({ tone = 'slate', children }) {
  const tones = {
    slate: 'bg-slate-100 text-slate-700', green: 'bg-brand-100 text-brand-800', amber: 'bg-accent-100 text-accent-700',
    red: 'bg-red-100 text-red-800', blue: 'bg-sky-100 text-sky-800',
  }
  return <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-sm font-medium ${tones[tone]}`}>{children}</span>
}

export function PageTitle({ title, subtitle }) {
  return (
    <header className="mb-5 space-y-1">
      <h1 className="text-2xl font-bold text-slate-900 sm:text-3xl">{title}</h1>
      {subtitle && <p className="text-slate-600">{subtitle}</p>}
    </header>
  )
}

export function RequireAuth({ children, role }) {
  const { user, ready } = useAuth()
  const loc = useLocation()
  if (!ready) return <Loading />
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />
  if (role && !role.includes(user.role)) return <Navigate to="/" replace />
  return children
}
