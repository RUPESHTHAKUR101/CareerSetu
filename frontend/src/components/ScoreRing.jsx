import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { useTranslation } from 'react-i18next'
import { num } from '../format'
import { DURATION } from '../lib/motion'

const R = 54
const C = 2 * Math.PI * R

// Eases from 0 to the value once. The last frame is exactly the backend's number, so nothing drifts.
function useCountUp(value, reduce) {
  const [shown, setShown] = useState(reduce ? value : 0)
  const [settled, setSettled] = useState(!!reduce)
  useEffect(() => {
    if (reduce) { setShown(value); setSettled(true); return undefined }
    setSettled(false)
    let frame
    const start = performance.now()
    const step = (now) => {
      const t = Math.min(1, (now - start) / DURATION.score)
      setShown(value * (1 - (1 - t) ** 3))
      if (t < 1) frame = requestAnimationFrame(step)
      else { setShown(value); setSettled(true) }
    }
    frame = requestAnimationFrame(step)
    return () => cancelAnimationFrame(frame)
  }, [value, reduce])
  return [shown, settled]
}

export default function ScoreRing({ value }) {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  const [shown, settled] = useCountUp(value, reduce)
  const pct = Math.max(0, Math.min(100, shown)) / 100
  const angle = pct * Math.PI * 2
  return (
    <div className={`relative h-40 w-40 ${settled && !reduce ? 'score-settled' : ''}`} role="img" aria-label={`${num(value)} ${t('score.out_of')}`}>
      <svg viewBox="0 0 128 128" className="h-full w-full -rotate-90" aria-hidden="true">
        <circle cx="64" cy="64" r={R} className="stroke-tint" strokeWidth="12" fill="none" />
        <circle cx="64" cy="64" r={R} className="stroke-accent" strokeWidth="12" fill="none" strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - pct)} />
        {pct > 0 && <circle cx={64 + R * Math.cos(angle)} cy={64 + R * Math.sin(angle)} r="8" className="fill-surface stroke-accent" strokeWidth="3" data-testid="score-knob" />}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-3xl font-bold tabular-nums text-fg">{settled ? num(value) : Math.round(shown)}</span>
        <span className="text-sm text-muted">{t('score.out_of')}</span>
      </div>
      <span className="sr-only" aria-live="polite">{settled ? `${num(value)} ${t('score.out_of')}` : ''}</span>
    </div>
  )
}

// While the score is really being worked out. The stages are the steps of that request; it stops when the request ends.
export function ScoreCalculating() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  const [stage, setStage] = useState(0)
  useEffect(() => {
    if (reduce) return undefined
    const id = setInterval(() => setStage((s) => Math.min(s + 1, 3)), 1800)
    return () => clearInterval(id)
  }, [reduce])
  return (
    <div className="flex items-center gap-3" role="status">
      <svg viewBox="0 0 48 48" className={`size-10 shrink-0 ${reduce ? '' : 'animate-spin'}`} aria-hidden="true">
        <circle cx="24" cy="24" r="19" className="stroke-tint" strokeWidth="5" fill="none" />
        <circle cx="24" cy="24" r="19" className="stroke-accent" strokeWidth="5" fill="none" strokeLinecap="round" strokeDasharray="36 120" />
      </svg>
      <span className="text-sm font-semibold text-fg">{t(`score.stage_${stage + 1}`)}</span>
    </div>
  )
}

export function Bar({ label, value, weight }) {
  const { t } = useTranslation()
  const [on, setOn] = useState(false)
  const box = useRef(null)
  useEffect(() => {
    const id = requestAnimationFrame(() => setOn(true))
    return () => cancelAnimationFrame(id)
  }, [])
  return (
    <div ref={box}>
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="font-semibold text-fg">{label}</span>
        <span className="shrink-0 tabular-nums text-muted">{num(value)} · {t('score.weight', { w: Math.round(weight * 100) })}</span>
      </div>
      <div className="mt-1 h-2 overflow-hidden rounded-full bg-tint" role="progressbar" aria-label={label} aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}>
        <div className="bar-fill h-2 origin-left rounded-full bg-accent" style={{ transform: `scaleX(${on ? Math.max(2, value) / 100 : 0})` }} />
      </div>
    </div>
  )
}
