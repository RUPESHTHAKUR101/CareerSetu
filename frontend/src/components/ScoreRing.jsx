import { useTranslation } from 'react-i18next'

export default function ScoreRing({ value }) {
  const { t } = useTranslation()
  const r = 54
  const c = 2 * Math.PI * r
  const pct = Math.max(0, Math.min(100, value)) / 100
  const tone = value >= 70 ? 'stroke-success' : value >= 45 ? 'stroke-warning' : 'stroke-danger'
  return (
    <div className="relative h-40 w-40" role="img" aria-label={`${value} ${t('score.out_of')}`}>
      <svg viewBox="0 0 128 128" className="h-full w-full -rotate-90" aria-hidden="true">
        <circle cx="64" cy="64" r={r} className="stroke-line" strokeWidth="12" fill="none" />
        <circle cx="64" cy="64" r={r} className={tone} strokeWidth="12" fill="none" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - pct)} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-3xl font-bold text-fg">{value}</span>
        <span className="text-sm text-muted">{t('score.out_of')}</span>
      </div>
    </div>
  )
}

export function Bar({ label, value, weight }) {
  const { t } = useTranslation()
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="font-semibold text-fg">{label}</span>
        <span className="shrink-0 text-muted">{value} · {t('score.weight', { w: Math.round(weight * 100) })}</span>
      </div>
      <div className="mt-1 h-2 rounded-full bg-line" role="progressbar" aria-label={label}
        aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-2 rounded-full bg-accent" style={{ width: `${Math.max(2, value)}%` }} />
      </div>
    </div>
  )
}
