import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Briefcase, Gauge, Map, UserRound } from 'lucide-react'

function useCountUp(to, delay = 1400, duration = 1400) {
  const [n, setN] = useState(0)
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { setN(to); return undefined }
    let frame
    const start = performance.now() + delay
    const tick = (now) => {
      const p = Math.min(Math.max((now - start) / duration, 0), 1)
      setN(Math.round(to * (1 - (1 - p) ** 3)))
      if (p < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [to, delay, duration])
  return n
}

const CYCLE = 8 // seconds for the light to travel the whole path, also how often each step lights up
const chip = 'rounded-full bg-tint px-2 py-1 text-xs font-semibold leading-4 text-on-tint'

function Step({ index, icon: Icon, title, children }) {
  return (
    <li className="scene-pop relative rounded-2xl border border-line bg-surface p-4 text-left shadow-card" style={{ '--d': `${900 + index * 120}ms` }}>
      {/* A second border that only fades in and out, so the highlight never makes the browser repaint the card. */}
      <span className="journey-glow pointer-events-none absolute inset-0 rounded-2xl border border-accent" style={{ '--d': `${1.8 + (index * CYCLE) / 4}s` }} />
      <div className="flex items-center gap-2">
        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-accent text-on-accent">
          <Icon className="size-4" aria-hidden="true" />
        </span>
        <p className="min-w-0 text-sm font-semibold text-fg">{title}</p>
      </div>
      <div className="mt-3 flex min-h-8 items-center">{children}</div>
    </li>
  )
}

// The opening page's graphic: what the app really does, in order, as a row along the bottom of the hero. Decorative, so
// hidden from screen readers, and the numbers are labelled as an example. Its loops only move or fade, which the graphics
// card handles alone.
export default function CareerJourney() {
  const { t } = useTranslation()
  const score = useCountUp(82)
  return (
    <div className="relative w-full" aria-hidden="true">
      {/* The path behind the cards, and a light travelling along it: seen in the gaps between them. */}
      <div className="absolute inset-x-0 top-1/2 hidden h-px overflow-hidden bg-line-strong lg:block">
        <div className="journey-light absolute inset-y-0 -left-16 w-16 bg-accent" />
      </div>
      <ol className="relative grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Step index={0} icon={UserRound} title={t('landing.j_skills')}>
          <div className="flex flex-wrap gap-1">
            <span className={chip}>Python</span><span className={chip}>SQL</span><span className={chip} lang="as">অসমীয়া</span>
          </div>
        </Step>
        <Step index={1} icon={Gauge} title={t('landing.f1_title')}>
          <div className="flex items-center gap-2">
            <svg viewBox="0 0 44 44" className="size-8 -rotate-90" fill="none">
              <circle cx="22" cy="22" r="18" strokeWidth="6" className="stroke-tint" />
              <circle cx="22" cy="22" r="18" strokeWidth="6" strokeLinecap="round" pathLength="100" className="scene-ring stroke-accent" />
            </svg>
            <p className="text-[13px] leading-5 text-muted"><span className="tabular-nums text-base font-semibold text-fg">{score}</span>/100 · {t('landing.scene_score')}</p>
          </div>
        </Step>
        <Step index={2} icon={Map} title={t('roadmap.title')}>
          <div className="grid w-full grid-cols-4 gap-1">
            {[1, 2, 3, 4].map((n) => (
              <span key={n} className={`rounded-lg py-1 text-center text-xs font-semibold leading-4 tabular-nums ${n === 1 ? 'bg-accent text-on-accent' : n === 2 ? 'bg-tint text-on-tint' : 'bg-subtle text-muted'}`}>
                {n}
              </span>
            ))}
          </div>
        </Step>
        <Step index={3} icon={Briefcase} title={t('landing.j_job')}>
          <div className="w-full">
            <div className="flex items-center justify-between gap-2 text-[13px] leading-5">
              <span className="truncate font-semibold text-fg">Data Analyst</span>
              <span className="shrink-0 font-semibold tabular-nums text-accent">{t('jobs.fit', { n: 86 })}</span>
            </div>
            <div className="mt-1 h-1 overflow-hidden rounded-full bg-tint">
              <div className="journey-bar h-full w-[86%] origin-left rounded-full bg-accent" />
            </div>
          </div>
        </Step>
      </ol>
    </div>
  )
}
