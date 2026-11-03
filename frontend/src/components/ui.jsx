import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../auth'

const buttonStyles = {
  primary: 'bg-accent text-on-accent hover:bg-accent-hover disabled:bg-subtle disabled:text-muted',
  secondary: 'border border-line-strong bg-surface text-fg hover:bg-subtle disabled:border-line disabled:bg-subtle disabled:text-muted',
  ghost: 'text-accent hover:bg-accent-soft disabled:text-muted',
  danger: 'bg-danger text-on-danger hover:bg-danger-hover disabled:bg-subtle disabled:text-muted',
}

export const buttonClass = (variant = 'primary', className = '') =>
  `inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg px-4 py-2 text-center font-semibold transition-colors active:translate-y-px disabled:translate-y-0 disabled:cursor-not-allowed ${buttonStyles[variant]} ${className}`

export const linkClass = 'font-semibold text-accent underline underline-offset-2 hover:text-accent-hover'
export const chipClass = 'rounded-full border border-line-strong bg-tint px-3 py-1.5 text-on-tint transition-colors hover:border-accent'
export const checkboxClass = 'h-5 w-5 shrink-0 accent-accent'

export function Button({ variant = 'primary', className = '', busy = false, disabled = false, children, ...props }) {
  return (
    <button className={buttonClass(variant, className)} disabled={busy || disabled} aria-busy={busy || undefined} {...props}>
      {busy && <Spinner small />}
      {children}
    </button>
  )
}

export function ButtonLink({ variant = 'primary', className = '', ...props }) {
  return <Link className={buttonClass(variant, className)} {...props} />
}

export function Card({ className = '', children, as: Tag = 'section', ...props }) {
  return <Tag className={`rounded-xl border border-line bg-surface p-4 shadow-card [overflow-wrap:anywhere] sm:p-6 ${className}`} {...props}>{children}</Tag>
}

export function Field({ id, label, hint, error, children, required }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block font-semibold text-fg">
        {label} {required && <span className="text-danger" aria-hidden="true">*</span>}
      </label>
      {children}
      {hint && <p id={`${id}-hint`} className="text-sm text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} className="text-sm text-danger" role="alert">{error}</p>}
    </div>
  )
}

export const inputClass =
  'min-h-[44px] w-full rounded-lg border border-text-subtle bg-subtle px-3 py-2 text-fg transition-colors placeholder:text-muted hover:border-muted focus:border-accent aria-[invalid=true]:border-danger'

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
    <div className="flex items-center gap-3 py-8 text-muted" role="status" aria-live="polite">
      <span className="text-accent"><Spinner /></span> <span>{label || t('common.loading')}</span>
    </div>
  )
}

// Status line for a slow action: the same spinner and wording pattern on every screen.
export function BusyNote({ children }) {
  return <p role="status" className="flex items-center gap-2 text-muted"><span className="text-accent"><Spinner small /></span>{children}</p>
}

const noticeStyles = {
  success: 'border-success/40 bg-success-soft',
  warning: 'border-warning/40 bg-warning-soft',
  danger: 'border-danger/40 bg-danger-soft',
  info: 'border-info/40 bg-info-soft',
}

export function Notice({ tone = 'info', className = '', children, ...props }) {
  return <div className={`rounded-lg border p-3 text-fg ${noticeStyles[tone]} ${className}`} role={tone === 'danger' ? 'alert' : 'status'} {...props}>{children}</div>
}

export function ErrorBox({ error, onRetry }) {
  const { t, i18n } = useTranslation()
  if (!error) return null
  // A page that does not exist will not appear by trying again, so offer the way out instead.
  if (onRetry && (error.code === 'not_found' || error.code === 'validation_error')) {
    return (
      <Notice tone="danger">
        <p>{t('common.not_found')}</p>
        <Link to="/" className={`mt-1 inline-block ${linkClass}`}>{t('common.go_home')}</Link>
      </Notice>
    )
  }
  const msg = typeof error.text === 'function' ? error.text(i18n.language) : t('common.error')
  return (
    <Notice tone="danger">
      <p>{msg}</p>
      {onRetry && <button type="button" className={`mt-1 ${linkClass}`} onClick={onRetry}>{t('common.retry')}</button>}
    </Notice>
  )
}

// A place where a list would be, when there is nothing to list.
export function Empty({ children }) {
  return <div className="rounded-lg border border-dashed border-line-strong p-6 text-center text-muted">{children}</div>
}

export function Badge({ tone = 'slate', children }) {
  const tones = {
    slate: 'bg-tint text-on-tint', green: 'bg-tint text-on-tint', amber: 'bg-tint text-on-tint',
    red: 'bg-accent text-on-accent', blue: 'bg-tint text-on-tint',
  }
  return <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-sm font-semibold ${tones[tone]}`}>{children}</span>
}

export function PageTitle({ title, subtitle }) {
  return (
    <header className="mb-6 space-y-1">
      <h1 className="text-2xl font-bold text-fg [overflow-wrap:anywhere] sm:text-3xl">{title}</h1>
      {subtitle && <p className="text-muted [overflow-wrap:anywhere]">{subtitle}</p>}
    </header>
  )
}

// Moves focus between the options of a tablist or radiogroup with the arrow keys, as those roles promise.
export function arrowKeys(e, onMove) {
  const delta = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]
  if (!delta) return
  e.preventDefault()
  const items = [...e.currentTarget.querySelectorAll('[role=tab], [role=radio]')]
  const next = items[(items.indexOf(document.activeElement) + delta + items.length) % items.length]
  next?.focus()
  if (next) onMove(next)
}

export function ConfirmDialog({ open, title, message, confirmLabel, busy, onConfirm, onCancel }) {
  const { t } = useTranslation()
  const ref = useRef(null)
  useEffect(() => {
    const d = ref.current
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])
  return (
    <dialog ref={ref} aria-labelledby="confirm-title" onCancel={(e) => { e.preventDefault(); onCancel() }}
      className="!m-auto w-[calc(100%-2rem)] max-w-md rounded-xl border border-line bg-surface p-6 text-fg shadow-pop backdrop:bg-canvas/80">
      <h2 id="confirm-title" className="text-xl font-semibold">{title}</h2>
      <p className="mt-2 text-muted">{message}</p>
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onCancel}>{t('common.cancel')}</Button>
        <Button variant="danger" busy={busy} onClick={onConfirm}>{confirmLabel}</Button>
      </div>
    </dialog>
  )
}

export function RequireAuth({ children, role }) {
  const { user, ready, serverDown, retryMe } = useAuth()
  const { t } = useTranslation()
  const loc = useLocation()
  if (!ready) return <Loading />
  if (serverDown) {
    return (
      <Notice tone="danger">
        <p>{t('common.server_down')}</p>
        <button type="button" className={`mt-1 ${linkClass}`} onClick={retryMe}>{t('common.retry')}</button>
      </Notice>
    )
  }
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />
  if (role && !role.includes(user.role)) return <Navigate to="/" replace />
  return children
}
