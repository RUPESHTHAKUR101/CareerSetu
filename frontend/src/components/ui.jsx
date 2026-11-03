// Career Setu design system. Small, accessible primitives built on the tokens in tailwind.config.js / index.css.
// Every interactive control: visible focus ring, >= 44px touch target, aria-* where it matters.
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from 'react'
import { AnimatePresence, animate, motion, useReducedMotion } from 'framer-motion'
import { AlertTriangle, Check, ChevronDown, CloudOff, Inbox, Loader2, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../auth'

export const cx = (...a) => a.filter(Boolean).join(' ')

// ── Buttons ─────────────────────────────────────────────────────────────────
const BTN = {
  primary: 'bg-ink-800 text-white hover:bg-ink-900 shadow-card disabled:bg-ink-800/50',
  gold: 'bg-muga-500 text-on-gold hover:bg-muga-300 shadow-card disabled:opacity-60',
  secondary: 'bg-surface text-ink-800 border border-line hover:border-ink-500/40 hover:bg-ink-50 disabled:opacity-50',
  ghost: 'text-ink-800 hover:bg-ink-50 disabled:opacity-50',
  danger: 'bg-gamosa-500 text-white hover:bg-gamosa-700 disabled:opacity-60',
  onDark: 'bg-white/10 text-white ring-1 ring-white/30 hover:bg-white/20',
}
const SIZE = { sm: 'min-h-[36px] px-3 text-sm', md: 'min-h-[44px] px-4', lg: 'min-h-[52px] px-6 text-[1.05rem]' }

export function Button({ variant = 'primary', size = 'md', className = '', busy = false, disabled = false, icon: Icon, iconRight: IconR,
  children, as: Tag = 'button', ...props }) {
  const isButton = Tag === 'button'
  return (
    <Tag
      className={cx('inline-flex select-none items-center justify-center gap-2 rounded-ctl font-semibold transition-colors',
        'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-muga-500',
        'disabled:cursor-not-allowed', BTN[variant], SIZE[size], className)}
      disabled={isButton ? busy || disabled : undefined}
      aria-busy={busy || undefined}
      {...(isButton && !props.type ? { type: 'button' } : {})}
      {...props}
    >
      {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : Icon && <Icon className="h-[18px] w-[18px]" aria-hidden="true" />}
      {children}
      {IconR && !busy && <IconR className="h-[18px] w-[18px]" aria-hidden="true" />}
    </Tag>
  )
}

export function IconButton({ label, icon: Icon, className = '', tone = 'ghost', ...props }) {
  return (
    <button type="button" aria-label={label} title={label}
      className={cx('inline-flex h-11 w-11 items-center justify-center rounded-ctl transition-colors',
        'focus-visible:outline focus-visible:outline-2 focus-visible:outline-muga-500',
        tone === 'ghost' ? 'text-ink-800 hover:bg-ink-50' : tone === 'onDark' ? 'text-white hover:bg-white/10' : 'border border-line bg-surface hover:bg-ink-50',
        className)} {...props}>
      <Icon className="h-5 w-5" aria-hidden="true" />
    </button>
  )
}

// ── Form controls ───────────────────────────────────────────────────────────
export const inputClass = cx('w-full rounded-ctl border border-line bg-surface px-3.5 py-2.5 text-body placeholder:text-muted/70',
  'transition-shadow focus:border-ink-500 focus:outline-none focus:ring-4 focus:ring-ink-500/15 aria-[invalid=true]:border-gamosa-500')

export function Field({ id, label, hint, error, children, required, className = '' }) {
  return (
    <div className={cx('space-y-1.5', className)}>
      <label htmlFor={id} className="block text-sm font-semibold text-body">
        {label} {required && <span className="text-gamosa-500" aria-hidden="true">*</span>}
      </label>
      {children}
      {hint && !error && <p id={`${id}-hint`} className="text-sm text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} className="text-sm font-medium text-gamosa-700" role="alert">{error}</p>}
    </div>
  )
}

export const Input = (p) => <input {...p} className={cx(inputClass, p.className)} />
export const Textarea = (p) => <textarea {...p} className={cx(inputClass, 'leading-relaxed', p.className)} />
export function Select({ className = '', children, ...p }) {
  return (
    <div className="relative">
      <select {...p} className={cx(inputClass, 'appearance-none pr-10', className)}>{children}</select>
      <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden="true" />
    </div>
  )
}

export function Toggle({ id, checked, onChange, label, description }) {
  return (
    <label htmlFor={id} className="flex cursor-pointer items-start gap-3 rounded-ctl p-1">
      <span className="relative mt-0.5 inline-flex shrink-0">
        <input id={id} type="checkbox" className="peer sr-only" checked={checked} onChange={onChange} />
        <span className="h-6 w-11 rounded-full bg-line transition-colors peer-checked:bg-tea-500 peer-focus-visible:ring-2 peer-focus-visible:ring-muga-500 peer-focus-visible:ring-offset-2" />
        <span className="absolute left-0.5 top-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform peer-checked:translate-x-5" />
      </span>
      <span>
        <span className="block font-medium text-body">{label}</span>
        {description && <span className="mt-0.5 block text-sm text-muted">{description}</span>}
      </span>
    </label>
  )
}

// ── Surfaces ────────────────────────────────────────────────────────────────
export function Card({ className = '', children, as: Tag = 'section', title, action, footer, pad = true, ...props }) {
  return (
    <Tag className={cx('rounded-card border border-line bg-surface shadow-card', className)} {...props}>
      {(title || action) && (
        <header className="flex items-center justify-between gap-3 border-b border-line/70 px-4 py-3 sm:px-5">
          {typeof title === 'string' ? <h2 className="font-semibold text-body">{title}</h2> : title}
          {action}
        </header>
      )}
      <div className={pad ? 'p-4 sm:p-5' : ''}>{children}</div>
      {footer && <footer className="border-t border-line/70 px-4 py-3 sm:px-5">{footer}</footer>}
    </Tag>
  )
}

export function Stat({ label, value, hint, icon: Icon, tone = 'ink' }) {
  const tones = { ink: 'bg-ink-100 text-ink-800', muga: 'bg-muga-100 text-muga-700', tea: 'bg-tea-100 text-tea-700', gamosa: 'bg-gamosa-100 text-gamosa-700' }
  return (
    <div className="rounded-card border border-line bg-surface p-4 shadow-card">
      <div className="flex items-center gap-2 text-sm text-muted">
        {Icon && <span className={cx('inline-flex h-7 w-7 items-center justify-center rounded-lg', tones[tone])}><Icon className="h-4 w-4" aria-hidden="true" /></span>}
        <span>{label}</span>
      </div>
      <p className="tnum mt-2 font-display text-3xl font-semibold text-body">{value}</p>
      {hint && <p className="mt-1 text-sm text-muted">{hint}</p>}
    </div>
  )
}

const TONES = {
  slate: 'bg-ink-50 text-ink-800 ring-line', ink: 'bg-ink-100 text-ink-800 ring-ink-500/20',
  green: 'bg-tea-100 text-tea-700 ring-tea-500/20', tea: 'bg-tea-100 text-tea-700 ring-tea-500/20',
  amber: 'bg-muga-100 text-muga-700 ring-muga-500/30', muga: 'bg-muga-100 text-muga-700 ring-muga-500/30',
  red: 'bg-gamosa-100 text-gamosa-700 ring-gamosa-500/20', gamosa: 'bg-gamosa-100 text-gamosa-700 ring-gamosa-500/20',
  blue: 'bg-ink-100 text-ink-700 ring-ink-500/20',
}
export function Badge({ tone = 'slate', children, icon: Icon, className = '' }) {
  return (
    <span className={cx('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-sm font-medium ring-1 ring-inset', TONES[tone], className)}>
      {Icon && <Icon className="h-3.5 w-3.5" aria-hidden="true" />}{children}
    </span>
  )
}
export const Chip = Badge

// "Offline summary": shown whenever an AI-looking text came from a template fallback (never silently).
export function SourceTag({ source, className = '' }) {
  const { t } = useTranslation()
  if (source !== 'fallback') return null
  return (
    <span className={cx('inline-flex items-center gap-1 rounded-full bg-ink-50 px-2 py-0.5 text-xs font-medium text-muted ring-1 ring-inset ring-line', className)}
      title={t('common.offline_ai')}>
      <CloudOff className="h-3 w-3" aria-hidden="true" />{t('common.offline_tag')}
    </span>
  )
}

// ── Navigation primitives ───────────────────────────────────────────────────
// Arrow keys move between the options of a tablist or radiogroup, as those roles promise.
function arrowKeys(e, options, value, onChange) {
  const delta = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]
  if (!delta) return
  e.preventDefault()
  const next = (options.indexOf(value) + delta + options.length) % options.length
  onChange(options[next])
  e.currentTarget.querySelectorAll('button')[next]?.focus()
}

export function Tabs({ tabs, value, onChange, label, className = '' }) {
  return (
    <div role="tablist" aria-label={label} className={cx('flex gap-1 rounded-ctl border border-line bg-ink-50 p-1', className)}
      onKeyDown={(e) => arrowKeys(e, tabs.map((x) => x.id), value, onChange)}>
      {tabs.map(({ id, label: l, icon: Icon }) => (
        <button key={id} type="button" role="tab" aria-selected={value === id} tabIndex={value === id ? 0 : -1} onClick={() => onChange(id)}
          className={cx('flex min-h-[40px] flex-1 items-center justify-center gap-2 rounded-lg px-3 text-sm font-semibold transition-colors',
            value === id ? 'bg-surface text-ink-900 shadow-card' : 'text-muted hover:text-ink-800')}>
          {Icon && <Icon className="h-4 w-4" aria-hidden="true" />}{l}
        </button>
      ))}
    </div>
  )
}

export function Segmented({ options, value, onChange, label, size = 'md' }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-ctl border border-line bg-ink-50 p-0.5"
      onKeyDown={(e) => arrowKeys(e, options.map((x) => x.value), value, onChange)}>
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={value === o.value} tabIndex={value === o.value ? 0 : -1} onClick={() => onChange(o.value)}
          lang={o.lang}
          className={cx('rounded-lg px-3 font-semibold transition-colors', size === 'sm' ? 'min-h-[32px] text-xs' : 'min-h-[38px] text-sm',
            value === o.value ? 'bg-surface text-ink-900 shadow-card' : 'text-muted hover:text-ink-800')}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Stepper({ steps, current }) {
  return (
    <ol className="flex items-center gap-2" aria-label="Progress">
      {steps.map((s, i) => {
        const state = i < current ? 'done' : i === current ? 'current' : 'todo'
        return (
          <li key={s} className="flex min-w-0 flex-1 items-center gap-2" aria-current={state === 'current' ? 'step' : undefined}>
            <span className={cx('flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold tnum',
              state === 'done' ? 'bg-tea-500 text-white' : state === 'current' ? 'bg-ink-800 text-white ring-4 ring-ink-100' : 'bg-ink-50 text-muted ring-1 ring-line')}>
              {state === 'done' ? <Check className="h-4 w-4" aria-hidden="true" /> : i + 1}
            </span>
            <span className={cx('hidden truncate text-sm sm:block', state === 'current' ? 'font-semibold text-body' : 'text-muted')}>{s}</span>
            {i < steps.length - 1 && <span className={cx('h-px flex-1', i < current ? 'bg-tea-500' : 'bg-line')} aria-hidden="true" />}
          </li>
        )
      })}
    </ol>
  )
}

// ── Progress and numbers ────────────────────────────────────────────────────
export function Progress({ value, label, tone = 'ink', className = '', showValue = false }) {
  const tones = { ink: 'bg-ink-700', tea: 'bg-tea-500', muga: 'bg-muga-500', gamosa: 'bg-gamosa-500' }
  const v = Math.max(0, Math.min(100, value || 0))
  return (
    <div className={className}>
      {(label || showValue) && (
        <div className="mb-1 flex items-baseline justify-between gap-2 text-sm">
          <span className="text-body">{label}</span>{showValue && <span className="tnum text-muted">{Math.round(v)}%</span>}
        </div>
      )}
      <div className="h-2 overflow-hidden rounded-full bg-ink-50 ring-1 ring-inset ring-line" role="progressbar"
        aria-label={label} aria-valuenow={Math.round(v)} aria-valuemin={0} aria-valuemax={100}>
        <motion.div className={cx('h-full rounded-full', tones[tone])} initial={{ width: 0 }} animate={{ width: `${v}%` }}
          transition={{ duration: 0.6, ease: 'easeOut' }} />
      </div>
    </div>
  )
}

export function CountUp({ value, decimals = 0, className = '' }) {
  const reduce = useReducedMotion()
  const [shown, setShown] = useState(reduce ? value : 0)
  useEffect(() => {
    if (reduce) { setShown(value); return undefined }
    const c = animate(0, value, { duration: 0.9, ease: 'easeOut', onUpdate: setShown })
    return () => c.stop()
  }, [value, reduce])
  return <span className={cx('tnum', className)} aria-hidden="true">{Number(shown).toFixed(decimals)}</span>
}

export const scoreTone = (v) => (v >= 70 ? 'tea' : v >= 45 ? 'muga' : 'gamosa')
const TONE_HEX = { tea: 'rgb(var(--tea-500))', muga: 'rgb(var(--muga-500))', gamosa: 'rgb(var(--gamosa-500))', ink: 'rgb(var(--ink-700))' }

// Radial gauge. role=img with the final value in aria-label and data-value (the visible number counts up).
export function RadialGauge({ value, size = 168, stroke = 14, label, sub, tone, decimals = 0 }) {
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const pct = Math.max(0, Math.min(100, value)) / 100
  const color = TONE_HEX[tone || scoreTone(value)]
  return (
    <div className="relative inline-flex" style={{ width: size, height: size }} role="img" data-value={value}
      aria-label={`${value} ${label || ''}`.trim()}>
      <svg viewBox={`0 0 ${size} ${size}`} className="h-full w-full -rotate-90" aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="rgb(var(--ink-50))" strokeWidth={stroke} fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke="rgb(var(--line))" strokeWidth="1" fill="none" />
        <motion.circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth={stroke} fill="none" strokeLinecap="round"
          strokeDasharray={c} initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - pct) }}
          transition={{ duration: 0.9, ease: 'easeOut' }} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display font-semibold leading-none text-body" style={{ fontSize: Math.round(size * 0.26) }}>
          <CountUp value={value} decimals={decimals} />
        </span>
        {sub && <span className="mt-1 text-xs text-muted">{sub}</span>}
      </div>
    </div>
  )
}

// ── Loading, empty, error ───────────────────────────────────────────────────
export function Skeleton({ className = '' }) {
  return <div className={cx('relative overflow-hidden rounded-lg bg-ink-50', className)} aria-hidden="true">
    <div className="absolute inset-0 -translate-x-full animate-shimmer bg-gradient-to-r from-transparent via-white/70 to-transparent" />
  </div>
}

export function PageSkeleton({ rows = 3 }) {
  const { t } = useTranslation()
  return (
    <div className="space-y-5" role="status" aria-live="polite">
      <span className="sr-only">{t('common.loading')}</span>
      <Skeleton className="h-8 w-64" />
      <Skeleton className="h-4 w-96 max-w-full" />
      <div className="grid gap-4 md:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-28" />)}</div>
      {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} className="h-24" />)}
    </div>
  )
}

export function Spinner({ small }) {
  return <Loader2 className={cx('animate-spin', small ? 'h-4 w-4' : 'h-6 w-6')} aria-hidden="true" />
}

export function Loading({ label }) {
  const { t } = useTranslation()
  return (
    <div className="flex items-center gap-3 py-8 text-ink-700" role="status" aria-live="polite">
      <Spinner /> <span>{label || t('common.loading')}</span>
    </div>
  )
}

// A long AI step: real status text that advances, instead of a bare spinner.
export function WorkingPanel({ steps, title }) {
  const [i, setI] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setI((x) => Math.min(x + 1, steps.length - 1)), 2200)
    return () => clearInterval(id)
  }, [steps.length])
  return (
    <div className="rounded-card border border-line bg-surface p-4" role="status" aria-live="polite">
      {title && <p className="mb-2 font-semibold text-body">{title}</p>}
      <ol className="space-y-1.5">
        {steps.map((s, k) => (
          <li key={s} className={cx('flex items-center gap-2 text-sm', k < i ? 'text-tea-700' : k === i ? 'text-body' : 'text-muted/70')}>
            {k < i ? <Check className="h-4 w-4" aria-hidden="true" /> : k === i ? <Spinner small /> : <span className="h-4 w-4 rounded-full border border-line" aria-hidden="true" />}
            {s}
          </li>
        ))}
      </ol>
    </div>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, body, action }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-card border border-dashed border-line bg-surface/60 px-6 py-10 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-full bg-ink-50 text-ink-700"><Icon className="h-6 w-6" aria-hidden="true" /></span>
      <p className="font-semibold text-body">{title}</p>
      {body && <p className="max-w-md text-sm text-muted">{body}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

export function ErrorBox({ error, onRetry }) {
  const { t, i18n } = useTranslation()
  if (!error) return null
  const msg = typeof error.text === 'function' ? error.text(i18n.language) : t('common.error')
  return (
    <div className="flex items-start gap-3 rounded-ctl border border-gamosa-500/25 bg-gamosa-100/60 p-3 text-gamosa-700" role="alert">
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
      <div className="flex-1">
        <p>{msg}</p>
        {onRetry && <button type="button" className="mt-1 font-semibold underline underline-offset-2" onClick={onRetry}>{t('common.retry')}</button>}
      </div>
    </div>
  )
}

export function Notice({ tone = 'muga', icon: Icon, children, className = '' }) {
  const tones = { muga: 'border-muga-500/30 bg-muga-100/70 text-muga-700', ink: 'border-ink-500/20 bg-ink-50 text-ink-800',
    tea: 'border-tea-500/25 bg-tea-100/70 text-tea-700', gamosa: 'border-gamosa-500/25 bg-gamosa-100/60 text-gamosa-700' }
  return (
    <div className={cx('flex items-start gap-2.5 rounded-ctl border p-3 text-sm', tones[tone], className)} role="status">
      {Icon && <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />}<div className="flex-1">{children}</div>
    </div>
  )
}

// ── Page header ─────────────────────────────────────────────────────────────
export function PageTitle({ title, subtitle, eyebrow, actions }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 space-y-1">
        {eyebrow && <p className="text-xs font-semibold uppercase tracking-[0.12em] text-muga-700">{eyebrow}</p>}
        <h1 className="font-display text-2xl font-semibold text-body sm:text-[2rem]">{title}</h1>
        {subtitle && <p className="max-w-2xl text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  )
}
export const PageHeader = PageTitle

// ── Overlays ────────────────────────────────────────────────────────────────
function useEscape(open, onClose) {
  useEffect(() => {
    if (!open) return undefined
    const h = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [open, onClose])
}

export function Modal({ open, onClose, title, children, footer, side = false }) {
  const { t } = useTranslation()
  const ref = useRef(null)
  useEscape(open, onClose)
  useEffect(() => { if (open) ref.current?.focus() }, [open])
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center" role="presentation">
          <motion.div className="absolute inset-0 bg-ink-900/40" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} />
          <motion.div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={title}
            className={cx('relative z-10 flex max-h-[90vh] w-full flex-col bg-surface shadow-pop focus:outline-none',
              side ? 'ml-auto h-full max-h-none max-w-md sm:rounded-l-card' : 'max-w-lg rounded-t-card sm:rounded-card')}
            initial={side ? { x: 40, opacity: 0 } : { y: 24, opacity: 0 }} animate={{ x: 0, y: 0, opacity: 1 }}
            exit={side ? { x: 40, opacity: 0 } : { y: 24, opacity: 0 }} transition={{ duration: 0.18 }}>
            <div className="flex items-center justify-between border-b border-line px-5 py-3">
              <h2 className="font-semibold">{title}</h2>
              <IconButton icon={X} label={t('common.close')} onClick={onClose} />
            </div>
            <div className="overflow-y-auto p-5">{children}</div>
            {footer && <div className="border-t border-line px-5 py-3">{footer}</div>}
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
export const Drawer = (p) => <Modal side {...p} />

export function Tooltip({ text, children }) {
  const id = useId()
  return (
    <span className="group relative inline-flex">
      <span aria-describedby={id}>{children}</span>
      <span id={id} role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 w-max max-w-[16rem] -translate-x-1/2 rounded-lg bg-ink-900 px-2.5 py-1.5 text-xs text-white opacity-0 shadow-pop transition-opacity group-focus-within:opacity-100 group-hover:opacity-100">
        {text}
      </span>
    </span>
  )
}

export function Avatar({ name = '', size = 36 }) {
  const initials = name.trim().split(/\s+/).slice(0, 2).map((w) => [...w][0] || '').join('').toUpperCase()
  return (
    <span className="inline-flex shrink-0 items-center justify-center rounded-full bg-muga-100 font-semibold text-muga-700 ring-1 ring-muga-500/30"
      style={{ width: size, height: size, fontSize: size * 0.38 }} aria-hidden="true">{initials || '•'}</span>
  )
}

export function Accordion({ title, children, defaultOpen = false, icon: Icon }) {
  const [open, setOpen] = useState(defaultOpen)
  const id = useId()
  return (
    <div className="rounded-card border border-line bg-surface">
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)}
        className="flex min-h-[48px] w-full items-center gap-2 px-4 py-3 text-left font-semibold text-body hover:bg-ink-50/60">
        {Icon && <Icon className="h-4 w-4 text-ink-700" aria-hidden="true" />}
        <span className="flex-1">{title}</span>
        <ChevronDown className={cx('h-4 w-4 text-muted transition-transform', open && 'rotate-180')} aria-hidden="true" />
      </button>
      <div id={id} hidden={!open} className="border-t border-line px-4 py-3 text-sm">{children}</div>
    </div>
  )
}

export function Timeline({ items }) {
  return (
    <ol className="relative space-y-6 border-l border-line pl-6">
      {items.map((it, i) => (
        <li key={it.key ?? i} className="relative">
          <span className={cx('absolute -left-[33px] top-0.5 flex h-4 w-4 items-center justify-center rounded-full ring-4 ring-page',
            it.done ? 'bg-tea-500' : it.active ? 'bg-muga-500' : 'bg-line')} aria-hidden="true" />
          {it.content}
        </li>
      ))}
    </ol>
  )
}

export function DataTable({ columns, rows, empty, caption }) {
  return (
    <div className="overflow-x-auto scrollbar-thin">
      <table className="w-full text-left text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead><tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
          {columns.map((c) => <th key={c.key} scope="col" className={cx('px-3 py-2 font-semibold', c.className)}>{c.label}</th>)}
        </tr></thead>
        <tbody>
          {rows.length ? rows.map((r, i) => (
            <tr key={r.id ?? i} className="border-b border-line/60 last:border-0 hover:bg-ink-50/50">
              {columns.map((c) => <td key={c.key} className={cx('px-3 py-2.5', c.className)}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          )) : <tr><td colSpan={columns.length} className="px-3 py-6 text-center text-muted">{empty}</td></tr>}
        </tbody>
      </table>
    </div>
  )
}

// ── Toasts ──────────────────────────────────────────────────────────────────
const ToastCtx = createContext(() => {})
export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const push = useCallback((text, tone = 'tea') => {
    const id = Math.random().toString(36).slice(2)
    setItems((xs) => [...xs, { id, text, tone }])
    setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 3200)
  }, [])
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 bottom-20 z-[60] flex flex-col items-center gap-2 px-4 lg:bottom-6" aria-live="polite">
        <AnimatePresence>
          {items.map((x) => (
            <motion.div key={x.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 8 }}
              className="pointer-events-auto flex items-center gap-2 rounded-ctl bg-ink-900 px-4 py-2.5 text-sm text-white shadow-pop" role="status">
              {x.tone === 'tea' ? <Check className="h-4 w-4 text-muga-300" aria-hidden="true" /> : <AlertTriangle className="h-4 w-4 text-muga-300" aria-hidden="true" />}
              {x.text}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </ToastCtx.Provider>
  )
}
export const useToast = () => useContext(ToastCtx)

// ── Page transition ─────────────────────────────────────────────────────────
export function Page({ children, className = '' }) {
  return (
    <motion.div className={className} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18, ease: 'easeOut' }}>
      {children}
    </motion.div>
  )
}

export const listItem = {
  hidden: { opacity: 0, y: 8 },
  show: (i = 0) => ({ opacity: 1, y: 0, transition: { delay: Math.min(i, 10) * 0.04, duration: 0.2 } }),
}

// ── Auth guard ──────────────────────────────────────────────────────────────
export function RequireAuth({ children, role }) {
  const { user, ready } = useAuth()
  const loc = useLocation()
  if (!ready) return <div className="mx-auto max-w-content px-4 py-8"><PageSkeleton /></div>
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />
  if (role && !role.includes(user.role)) return <Navigate to="/" replace />
  return children
}
